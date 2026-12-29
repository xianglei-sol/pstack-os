"""Deterministic structural gatekeeper audit for pstack-os."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from runtime import rsi_engine
from runtime.paths import PSTACK_ROOT, ensure_legacy_on_path, get_registry, load_config

SKIP_DIRS = {".git", "__pycache__", ".pytest_cache", ".secrets", "worktrees", "cache"}
TEXT_SUFFIXES = {".py", ".md", ".json", ".yaml", ".yml", ".ps1", ".sh", ".txt", ".jsonl"}
SKIP_LINK_PREFIXES = ("http://", "https://", "mailto:", "file://", "#")

# 动态拼接敏感特征与旧路径正则，避免守卫脚本自身源码触发静态泄漏扫描。
LEAK_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("grafana_token", re.compile("gl" + "sa_" + r"[A-Za-z0-9_]{12,}")),
    ("basic_auth_token", re.compile("Bas" + "ic" + r"\s+[A-Za-z0-9+/=]{24,}")),
    ("private_key_block", re.compile("BEGIN " + r"(?:RSA |EC |OPENSSH )?PRIVATE KEY")),
]
OBSOLETE_PATH_RE = re.compile("le" + "i" + r"\." + "xi" + "ang", re.IGNORECASE)

FENCED_CODE_RE = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
MD_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)#\n]+)(?:#[^)\n]*)?\)")

REQUIRED_MISE_KEYS = (
    "schemaVersion",
    "generatedAt",
    "trustMode",
    "scheduledSkills",
    "backlogSummary",
    "activeOrders",
    "rsiScorecard",
)


def _iter_text_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file():
            continue
        rel_parts = set(path.relative_to(root).parts)
        if rel_parts & SKIP_DIRS:
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        files.append(path)
    return sorted(files)


def scan_secret_leaks(root: Path, files: list[Path] | None = None) -> dict[str, Any]:
    targets = files if files is not None else _iter_text_files(root)
    issues: list[str] = []
    for path in targets:
        rel = path.relative_to(root).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            for label, pat in LEAK_PATTERNS:
                if pat.search(line):
                    issues.append(f"{rel}:{lineno} [{label}]")
    return {
        "name": "secret_leaks",
        "passed": len(issues) == 0,
        "details": f"scanned {len(targets)} files, {len(issues)} hit(s)",
        "issues": issues,
    }


def scan_obsolete_paths(root: Path, files: list[Path] | None = None) -> dict[str, Any]:
    targets = files if files is not None else _iter_text_files(root)
    issues: list[str] = []
    for path in targets:
        rel = path.relative_to(root).as_posix()
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            if OBSOLETE_PATH_RE.search(line):
                issues.append(f"{rel}:{lineno} [obsolete_path]")
    return {
        "name": "obsolete_paths",
        "passed": len(issues) == 0,
        "details": f"scanned {len(targets)} files, {len(issues)} hit(s)",
        "issues": issues,
    }


def check_text_lines_for_guards(lines: list[tuple[str, str]]) -> list[str]:
    """复用于 pre-commit hook：只检查变更行是否引入凭据泄漏或过期用户路径。"""
    hits: list[str] = []
    for loc, line in lines:
        for label, pat in LEAK_PATTERNS:
            if pat.search(line):
                hits.append(f"{loc} [{label}]")
        if OBSOLETE_PATH_RE.search(line):
            hits.append(f"{loc} [obsolete_path]")
    return hits


def _check_agents_sync(root: Path, cfg: dict[str, Any]) -> tuple[dict[str, Any], int]:
    max_bytes = int(cfg.get("budgets", {}).get("agentsMaxBytes", 4096))
    agents_path = root / "AGENTS.md"
    claude_path = root / "CLAUDE.md"
    issues: list[str] = []
    size_bytes = 0

    if not agents_path.is_file():
        issues.append("missing AGENTS.md")
    else:
        agents_text = agents_path.read_text(encoding="utf-8")
        size_bytes = len(agents_text.encode("utf-8"))
        if size_bytes > max_bytes:
            issues.append(f"AGENTS.md size {size_bytes}B exceeds budget {max_bytes}B")
        if not claude_path.is_file():
            issues.append("missing CLAUDE.md")
        else:
            claude_text = claude_path.read_text(encoding="utf-8")
            if agents_text != claude_text:
                issues.append("CLAUDE.md is not in exact sync with AGENTS.md")

    return (
        {
            "name": "agents_md_sync",
            "passed": len(issues) == 0,
            "details": f"AGENTS.md={size_bytes}/{max_bytes}B",
            "issues": issues,
        },
        size_bytes,
    )


def _extract_raw_frontmatter(text: str) -> str | None:
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            return "\n".join(lines[1:idx])
    return None


def _check_skills_frontmatter(root: Path, cfg: dict[str, Any]) -> tuple[dict[str, Any], int, int]:
    budgets = cfg.get("budgets", {})
    max_total = int(budgets.get("skillFrontmatterMaxBytes", 12000))
    max_desc = int(budgets.get("skillDescriptionMaxBytes", 1000))
    skills_dir = root / "skills"
    issues: list[str] = []
    total_bytes = 0
    skill_files = sorted(skills_dir.glob("*/SKILL.md")) if skills_dir.is_dir() else []

    for skill_md in skill_files:
        rel = skill_md.relative_to(root).as_posix()
        text = skill_md.read_text(encoding="utf-8")
        raw_fm = _extract_raw_frontmatter(text)
        if raw_fm is None:
            issues.append(f"{rel}: missing YAML frontmatter")
            continue
        fm_bytes = len(raw_fm.encode("utf-8"))
        total_bytes += fm_bytes
        meta, _ = rsi_engine.parse_frontmatter(text)
        name = str(meta.get("name", "")).strip()
        desc = str(meta.get("description", "")).strip()
        if not name:
            issues.append(f"{rel}: missing frontmatter 'name'")
        if not desc:
            issues.append(f"{rel}: missing frontmatter 'description'")
        else:
            desc_bytes = len(desc.encode("utf-8"))
            if desc_bytes > max_desc:
                issues.append(f"{rel}: description size {desc_bytes}B exceeds {max_desc}B")

    if total_bytes > max_total:
        issues.append(f"total skills frontmatter {total_bytes}B exceeds {max_total}B")

    return (
        {
            "name": "skills_frontmatter",
            "passed": len(issues) == 0,
            "details": f"skills={len(skill_files)}, totalFrontmatter={total_bytes}/{max_total}B",
            "issues": issues,
        },
        total_bytes,
        len(skill_files),
    )


def _check_markdown_links(root: Path) -> dict[str, Any]:
    issues: list[str] = []
    checked = 0
    md_files: list[Path] = []
    for path in sorted(root.rglob("*.md")):
        rel_parts = path.relative_to(root).parts
        if set(rel_parts) & SKIP_DIRS:
            continue
        if ".archive" in rel_parts:
            continue
        if "templates" in rel_parts:
            continue
        md_files.append(path)

    for md_file in md_files:
        rel = md_file.relative_to(root).as_posix()
        clean = INLINE_CODE_RE.sub("", FENCED_CODE_RE.sub("", md_file.read_text(encoding="utf-8")))
        for match in MD_LINK_RE.finditer(clean):
            raw = match.group(1).strip()
            if not raw or raw.startswith(SKIP_LINK_PREFIXES):
                continue
            if any(tok in raw for tok in ("{", "}", "<", ">", "*")):
                continue
            target_str = raw.split("?", 1)[0].strip()
            if not target_str:
                continue
            checked += 1
            resolved = (md_file.parent / target_str).resolve()
            if not resolved.exists():
                issues.append(f"{rel}: broken link '{raw}'")

    return {
        "name": "markdown_links",
        "passed": len(issues) == 0,
        "details": f"checked {checked} relative link(s) across {len(md_files)} md file(s)",
        "issues": issues,
    }


def _check_brain_integrity(root: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    brain_dir = root / "brain"
    index_path = brain_dir / "index.md"
    issues: list[str] = []
    if not brain_dir.is_dir():
        issues.append("missing brain/ directory")
        return (
            {"name": "brain_integrity", "passed": False, "details": "brain/ missing", "issues": issues},
            rsi_engine.scorecard(root),
        )
    if not index_path.is_file():
        issues.append("missing brain/index.md")

    med = rsi_engine.meditate(root, apply_prune=False)
    for orphan in med["orphans"]:
        issues.append(f"orphan note: {orphan}")
    for broken in med["broken_wikilinks"]:
        issues.append(f"broken wikilink in {broken['source']}: [[{broken['target']}]]")

    return (
        {
            "name": "brain_integrity",
            "passed": len(issues) == 0,
            "details": (
                f"notes={med['brain_notes']}, orphans={len(med['orphans'])}, "
                f"broken_wikilinks={len(med['broken_wikilinks'])}"
            ),
            "issues": issues,
        },
        med["scorecard"],
    )


def _check_secret_vault(root: Path) -> tuple[dict[str, Any], int, int]:
    ensure_legacy_on_path()
    from lib.secrets import check_secrets

    reg = get_registry(root)
    keys = [str(k) for k in reg.get("secretKeys", []) if k]
    status = check_secrets(keys)
    issues: list[str] = []
    ok_count = 0
    for key in keys:
        if status.get(key, {}).get("configured"):
            ok_count += 1
        else:
            # 严禁输出任何凭据值，仅报告 OK / MISSING 状态。
            issues.append(f"{key}: MISSING")
    return (
        {
            "name": "secret_vault",
            "passed": len(issues) == 0,
            "details": f"{ok_count}/{len(keys)} OK",
            "issues": issues,
        },
        ok_count,
        len(keys),
    )


def _check_mise_schema(root: Path) -> dict[str, Any]:
    mise_path = root / ".noodle" / "mise.json"
    issues: list[str] = []
    if not mise_path.is_file():
        issues.append("missing .noodle/mise.json")
    else:
        try:
            data = json.loads(mise_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            issues.append(f"invalid JSON in .noodle/mise.json: {exc}")
            data = None
        if isinstance(data, dict):
            for key in REQUIRED_MISE_KEYS:
                if key not in data:
                    issues.append(f".noodle/mise.json missing key '{key}'")
        elif data is not None:
            issues.append(".noodle/mise.json must be a JSON object")
    return {
        "name": "mise_schema",
        "passed": len(issues) == 0,
        "details": "mise.json schema verified" if not issues else f"{len(issues)} issue(s)",
        "issues": issues,
    }


def run_audit(root: Path = PSTACK_ROOT) -> dict[str, Any]:
    """执行 pstack-os 全量结构守卫审计，返回检查明细与核心计分板。"""
    root_path = Path(root)
    cfg = load_config(root_path)
    files = _iter_text_files(root_path)

    leak_res = scan_secret_leaks(root_path, files)
    obs_res = scan_obsolete_paths(root_path, files)
    agents_res, agents_bytes = _check_agents_sync(root_path, cfg)
    skills_res, skill_fm_bytes, skill_count = _check_skills_frontmatter(root_path, cfg)
    links_res = _check_markdown_links(root_path)
    brain_res, rsi_card = _check_brain_integrity(root_path)
    vault_res, vault_ok, vault_total = _check_secret_vault(root_path)
    mise_res = _check_mise_schema(root_path)

    checks = [leak_res, obs_res, agents_res, skills_res, links_res, brain_res, vault_res, mise_res]
    passed = all(c["passed"] for c in checks)

    budgets = cfg.get("budgets", {})
    scoreboard: dict[str, Any] = {
        "agentsBytes": agents_bytes,
        "agentsMaxBytes": int(budgets.get("agentsMaxBytes", 4096)),
        "skillCount": skill_count,
        "skillFrontmatterBytes": skill_fm_bytes,
        "skillFrontmatterMaxBytes": int(budgets.get("skillFrontmatterMaxBytes", 12000)),
        "vaultOk": vault_ok,
        "vaultTotal": vault_total,
        "rsiHealth": rsi_card.get("rsi_health", "empty"),
        "codeEnforcedRatePct": rsi_card.get("code_enforced_rate_pct", 0.0),
        "checksPassed": sum(1 for c in checks if c["passed"]),
        "checksTotal": len(checks),
    }
    return {
        "passed": passed,
        "checks": checks,
        "scoreboard": scoreboard,
    }
