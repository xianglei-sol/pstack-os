#!/usr/bin/env python3
"""Cross-repository diff hygiene checker (secrets in logs, doc sync, Chinese comments, business logs).

Works against any Git repository (Java business services or Python/Skill repos) using only stdlib.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

CODE_SUFFIXES = {".java", ".py"}
CHINESE_RE = re.compile(r"[\u4e00-\u9fff]")

LOG_CALL_RE = re.compile(
    r"\b(?:log|logger|LOGGER|logging)\.(?:trace|debug|info|warn|warning|error|fatal|exception)\s*\("
    r"|\bSystem\.(?:out|err)\.print(?:ln|f)?\s*\("
    r"|\bprint\s*\("
)
SENSITIVE_NAME_RE = re.compile(
    r"\b(?:token|password|passwd|authorization|secret|cookie|apikey|api_key|idcard|id_card|private_key)\b",
    re.IGNORECASE,
)
SAFE_LOG_QUALIFIER_RE = re.compile(
    r"\b(?:masked|redacted|configured|missing|source|has_token|token_configured|tokenconfigured|"
    r"check_secrets|len\(|isEmpty|isBlank|getOrDefault)\b",
    re.IGNORECASE,
)
STRING_LITERAL_RE = re.compile(r'(["\'])(?:\\.|(?!\1).)*\1')

COMPLEXITY_RE = re.compile(
    r"\b(?:synchronized|ReentrantLock|Lock|CompletableFuture|retry|fallback|idempotent|"
    r"Transaction|Transactional|asyncio)\b"
)
CATCH_EXCEPT_RE = re.compile(r"\b(?:catch\s*\(|except(?:\s+|\s*:))")
LOGGING_OR_RAISE_RE = re.compile(
    r"\b(?:log|logger|LOGGER|logging)\.(?:trace|debug|info|warn|warning|error|fatal|exception)\s*\("
    r"|\b(?:throw|raise)\b|sys\.stderr"
)
JAVA_CORE_CLASS_RE = re.compile(
    r"(?:Controller|Service|Handler|Manager|Strategy|Engine|Task|Job|Processor|Consumer|Dispatcher|Client).*\.java$"
)
JAVA_LOG_CLASS_RE = re.compile(
    r"(?:Controller|Service|Handler|Manager|Strategy|Engine|Task|Job|Processor|Consumer|Dispatcher).*\.java$"
)
COMPLEX_LINE_THRESHOLD = 25

TEMP_ERROR_ARTIFACT_RE = re.compile(
    r"(?:^|/)(?:hs_err_pid\d+\.log|[^/]+\.(?:hprof|pem|key|p12|jks))$",
    re.IGNORECASE,
)
TEMP_WARN_ARTIFACT_RE = re.compile(
    r"(?:^|/)(?:(?:debug|tmp)_[^/]+\.(?:py|java|sh|ps1|txt)|[^/]+\.(?:xlsx|xls|log|tmp|bak))$",
    re.IGNORECASE,
)
TEMP_EXEMPT_PREFIXES = ("workspace-outputs/", "archive/", ".secrets/")

TEST_SKIP_ANNOTATION_RE = re.compile(
    r"^\s*@(?:Ignore|Disabled|unittest\.skip|pytest\.mark\.skip)\b"
)
TEST_SKIP_CALL_RE = re.compile(r"\bpytest\.skip\s*\(")
ASSERT_RE = re.compile(
    r"\b(?:assert(?:Equals|True|False|NotNull|Null|Throws|Same|ArrayEquals|That)?|self\.assert\w+)\b"
)


def is_test_file(rel_path: str) -> bool:
    norm = rel_path.replace("\\", "/")
    name = Path(norm).name
    if "/tests/" in norm or "/test/" in norm or norm.startswith("tests/") or norm.startswith("test/"):
        return True
    if name.startswith("test_") or name.endswith("_test.py"):
        return True
    if name.endswith("Test.java") or name.endswith("Tests.java"):
        return True
    return False


def _is_comment_line(line: str, suffix: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return False
    if suffix == ".java":
        return stripped.startswith("//") or stripped.startswith("/*") or stripped.startswith("*")
    if suffix == ".py":
        return stripped.startswith("#") or stripped.startswith('"""') or stripped.startswith("'''")
    return False


def _has_chinese_comment(line: str, suffix: str) -> bool:
    if not CHINESE_RE.search(line):
        return False
    if suffix == ".java":
        for marker in ("//", "/*"):
            idx = line.find(marker)
            if idx >= 0 and CHINESE_RE.search(line[idx:]):
                return True
        stripped = line.strip()
        return stripped.startswith("*") and bool(CHINESE_RE.search(stripped))
    if suffix == ".py":
        idx = line.find("#")
        if idx >= 0 and CHINESE_RE.search(line[idx:]):
            return True
        stripped = line.strip()
        return (stripped.startswith('"""') or stripped.startswith("'''")) and bool(CHINESE_RE.search(stripped))
    return False


def _is_effective_code_line(line: str, suffix: str) -> bool:
    stripped = line.strip()
    if not stripped or _is_comment_line(stripped, suffix):
        return False
    if stripped in {"{", "}", "};", ");", ")", "]"}:
        return False
    if stripped.startswith(("import ", "package ", "from ")):
        return False
    return True


def parse_unified_diff_detailed(
    diff_text: str,
) -> tuple[dict[str, list[tuple[int, str]]], dict[str, list[str]]]:
    """Parse unified git diff into (added_by_file, removed_by_file)."""
    added: dict[str, list[tuple[int, str]]] = {}
    removed: dict[str, list[str]] = {}
    current_file: str | None = None
    new_line = 0
    hunk_re = re.compile(r"^@@\s+-\d+(?:,\d+)?\s+\+(\d+)(?:,\d+)?\s+@@")

    for raw in diff_text.splitlines():
        if raw.startswith("+++ "):
            target = raw[4:].strip()
            if target == "/dev/null":
                current_file = None
                continue
            if target.startswith("b/"):
                target = target[2:]
            current_file = target.replace("\\", "/")
            added.setdefault(current_file, [])
            removed.setdefault(current_file, [])
            continue
        if raw.startswith("diff --git ") or raw.startswith("--- "):
            continue
        m = hunk_re.match(raw)
        if m:
            new_line = int(m.group(1))
            continue
        if current_file is None:
            continue
        if raw.startswith("+") and not raw.startswith("+++"):
            added[current_file].append((new_line, raw[1:]))
            new_line += 1
        elif raw.startswith("-") and not raw.startswith("---"):
            removed[current_file].append(raw[1:])
        elif raw.startswith(" "):
            new_line += 1
    return added, removed


def parse_unified_diff(diff_text: str) -> dict[str, list[tuple[int, str]]]:
    """Parse unified git diff into {rel_path: [(new_lineno, added_line_text), ...]}."""
    added, _ = parse_unified_diff_detailed(diff_text)
    return added


def _looks_like_sensitive_var_in_log(line: str) -> bool:
    # 先剥离字符串字面量，确认日志调用本身位于代码层而非测试样本字符串内，避免误报。
    without_plain_strings = STRING_LITERAL_RE.sub("", line)
    if not LOG_CALL_RE.search(without_plain_strings):
        return False
    if SAFE_LOG_QUALIFIER_RE.search(line):
        return False
    if not SENSITIVE_NAME_RE.search(line):
        return False
    if SENSITIVE_NAME_RE.search(without_plain_strings):
        return True
    # 兼容 Python f-string 插值（如 f"token={token}"）
    for interp in re.findall(r"\{([^}]+)\}", line):
        if SENSITIVE_NAME_RE.search(interp):
            return True
    return False


def check_sensitive_logging(added_by_file: dict[str, list[tuple[int, str]]]) -> list[dict[str, Any]]:
    """ERROR-level check preventing plaintext credentials/PII from leaking into logs."""
    findings: list[dict[str, Any]] = []
    for rel_path, lines in sorted(added_by_file.items()):
        suffix = Path(rel_path).suffix.lower()
        if suffix not in CODE_SUFFIXES or is_test_file(rel_path):
            continue
        for lineno, line in lines:
            if _is_comment_line(line, suffix):
                continue
            if _looks_like_sensitive_var_in_log(line):
                findings.append({
                    "level": "ERROR",
                    "rule": "sensitive-logging",
                    "file": rel_path,
                    "line": lineno,
                    "message": "新增日志/输出疑似包含敏感凭据或隐私字段明文，请改用脱敏值或布尔状态。",
                })
    return findings


def check_doc_sync(changed_files: list[str]) -> list[dict[str, Any]]:
    """WARN-level check reminding to update docs/tests when contract-bearing code changes."""
    norm_files = sorted({f.replace("\\", "/") for f in changed_files})
    md_files = [f for f in norm_files if f.lower().endswith(".md")]
    findings: list[dict[str, Any]] = []

    # Rule A: skills/<name>/scripts/*.py -> skills/<name>/SKILL.md
    touched_skill_scripts: set[str] = set()
    for f in norm_files:
        m = re.match(r"^skills/([^/]+)/scripts/[^/]+\.py$", f)
        if m and not is_test_file(f):
            touched_skill_scripts.add(m.group(1))
    for skill_name in sorted(touched_skill_scripts):
        expected_doc = f"skills/{skill_name}/SKILL.md"
        if expected_doc not in norm_files:
            findings.append({
                "level": "WARN",
                "rule": "doc-sync",
                "file": expected_doc,
                "line": 0,
                "message": f"改动了 skills/{skill_name}/scripts/ 下脚本但未更新 {expected_doc}，请核对参数/行为是否需要同步文档。",
            })

    # Rule B: registry/resources.json -> skills/resource-semantics/SKILL.md
    if "registry/resources.json" in norm_files and "skills/resource-semantics/SKILL.md" not in norm_files:
        findings.append({
            "level": "WARN",
            "rule": "doc-sync",
            "file": "skills/resource-semantics/SKILL.md",
            "line": 0,
            "message": "改动了 registry/resources.json 但未同步 skills/resource-semantics/SKILL.md。",
        })

    # Rule C: lib/*.py -> tests/
    if any(re.match(r"^lib/[^/]+\.py$", f) for f in norm_files):
        if not any(f.startswith("tests/") for f in norm_files):
            findings.append({
                "level": "WARN",
                "rule": "test-sync",
                "file": "tests/",
                "line": 0,
                "message": "改动了 lib/ 公共模块但未同步更新 tests/ 下的单元测试。",
            })

    # Rule D: Core Java / generic business Python files without any .md update
    if not md_files:
        core_files = [
            f for f in norm_files
            if not is_test_file(f)
            and not f.startswith("skills/")
            and not f.startswith("scripts/")
            and (
                ("src/main/java/" in f and JAVA_CORE_CLASS_RE.search(f))
                or (f.endswith(".py") and not f.startswith("lib/"))
            )
        ]
        if core_files:
            findings.append({
                "level": "WARN",
                "rule": "doc-sync",
                "file": core_files[0],
                "line": 0,
                "message": (
                    f"检测到核心业务代码变更（共 {len(core_files)} 个文件）但未同步任何 Markdown 文档"
                    "（如 docs/ai/atlas/*.md、README.md）；如确无契约/口径变化请在交付中注明「文档无需更新」。"
                ),
            })

    return findings


def check_complex_comments(added_by_file: dict[str, list[tuple[int, str]]]) -> list[dict[str, Any]]:
    """WARN-level check for Chinese business comments on complex or sizable code additions."""
    findings: list[dict[str, Any]] = []
    for rel_path, lines in sorted(added_by_file.items()):
        suffix = Path(rel_path).suffix.lower()
        if suffix not in CODE_SUFFIXES or is_test_file(rel_path):
            continue
        effective = [text for _, text in lines if _is_effective_code_line(text, suffix)]
        has_complexity = any(COMPLEXITY_RE.search(text) for text in effective)
        if len(effective) < COMPLEX_LINE_THRESHOLD and not has_complexity:
            continue
        if any(_has_chinese_comment(text, suffix) for _, text in lines):
            continue
        reason = "包含并发/重试/兜底/事务等复杂关键字" if has_complexity else f"新增有效代码 {len(effective)} 行"
        findings.append({
            "level": "WARN",
            "rule": "chinese-comment",
            "file": rel_path,
            "line": lines[0][0] if lines else 0,
            "message": f"{reason}，但未检测到中文业务注释（请说明 Why、口径边界或并发/幂等规则）。",
        })
    return findings


def check_business_logging(added_by_file: dict[str, list[tuple[int, str]]]) -> list[dict[str, Any]]:
    """WARN-level check for structured trace/error logging in core business logic and catch/except blocks."""
    findings: list[dict[str, Any]] = []
    for rel_path, lines in sorted(added_by_file.items()):
        suffix = Path(rel_path).suffix.lower()
        if suffix not in CODE_SUFFIXES or is_test_file(rel_path):
            continue
        is_target = (
            (suffix == ".java" and bool(JAVA_LOG_CLASS_RE.search(rel_path)))
            or (suffix == ".py" and bool(re.match(r"^skills/[^/]+/scripts/[^/]+\.py$", rel_path)))
        )
        if not is_target:
            continue

        effective = [text for _, text in lines if _is_effective_code_line(text, suffix)]
        has_catch = any(CATCH_EXCEPT_RE.search(text) for _, text in lines if not _is_comment_line(text, suffix))

        # Detect silent swallow (except ...: pass)
        for idx, (lineno, text) in enumerate(lines):
            if suffix == ".py" and re.search(r"^\s*except\b.*:\s*$", text):
                if idx + 1 < len(lines) and lines[idx + 1][1].strip() == "pass":
                    findings.append({
                        "level": "WARN",
                        "rule": "business-logging",
                        "file": rel_path,
                        "line": lineno,
                        "message": "检测到 except 后直接 pass，疑似静默吞异常；建议记录排查日志或显式说明忽略原因。",
                    })

        if len(effective) < COMPLEX_LINE_THRESHOLD and not has_catch:
            continue
        if any(LOGGING_OR_RAISE_RE.search(text) for _, text in lines if not _is_comment_line(text, suffix)):
            continue
        reason = "新增异常捕获分支" if has_catch else f"新增有效代码 {len(effective)} 行"
        findings.append({
            "level": "WARN",
            "rule": "business-logging",
            "file": rel_path,
            "line": lines[0][0] if lines else 0,
            "message": (
                f"{reason}，但未检测到链路排查日志（建议按 [节点名] serialNumber=... code=... reason=... 格式打印关键节点）。"
            ),
        })
    return findings


def check_temp_artifacts(changed_files: list[str]) -> list[dict[str, Any]]:
    """Flag temporary/binary/crash/key files accidentally placed in business Git repos."""
    findings: list[dict[str, Any]] = []
    for raw_path in sorted({f.replace("\\", "/") for f in changed_files}):
        if raw_path.startswith(TEMP_EXEMPT_PREFIXES) or raw_path.endswith(".example"):
            continue
        if TEMP_ERROR_ARTIFACT_RE.search(raw_path):
            findings.append({
                "level": "ERROR",
                "rule": "temp-artifact",
                "file": raw_path,
                "line": 0,
                "message": "检测到高危临时/崩溃/私钥文件，禁止提交到仓库（请移出或加入 .gitignore）。",
            })
        elif TEMP_WARN_ARTIFACT_RE.search(raw_path):
            findings.append({
                "level": "WARN",
                "rule": "temp-artifact",
                "file": raw_path,
                "line": 0,
                "message": "检测到临时产物或日志/Excel 文件，请确认是否误放入业务仓库。",
            })
    return findings


def check_test_weakening(
    added_by_file: dict[str, list[tuple[int, str]]],
    removed_by_file: dict[str, list[str]] | None = None,
) -> list[dict[str, Any]]:
    """WARN when tests are skipped or assertions are net-deleted (anti-cheat guard)."""
    findings: list[dict[str, Any]] = []
    removed_map = removed_by_file or {}
    all_files = sorted(set(added_by_file) | set(removed_map))
    for rel_path in all_files:
        if not is_test_file(rel_path):
            continue
        suffix = Path(rel_path).suffix.lower()
        if suffix not in CODE_SUFFIXES:
            continue
        added_lines = added_by_file.get(rel_path, [])
        removed_lines = removed_map.get(rel_path, [])

        for lineno, text in added_lines:
            if _is_comment_line(text, suffix):
                continue
            # 仅匹配行首真实注解/装饰器或引号外的 pytest.skip 调用，避免把测试数据字符串 "@Disabled" 误判为跳过测试。
            code_only = STRING_LITERAL_RE.sub("", text)
            if TEST_SKIP_ANNOTATION_RE.search(text) or TEST_SKIP_CALL_RE.search(code_only):
                findings.append({
                    "level": "WARN",
                    "rule": "test-weakening",
                    "file": rel_path,
                    "line": lineno,
                    "message": "检测到新增跳过测试注解/调用，请确认并非为了规避失败而跳过测试。",
                })

        added_asserts = sum(
            1 for _, text in added_lines if not _is_comment_line(text, suffix) and ASSERT_RE.search(text)
        )
        deleted_asserts = sum(
            1 for text in removed_lines if not _is_comment_line(text, suffix) and ASSERT_RE.search(text)
        )
        if deleted_asserts >= 1 and deleted_asserts > added_asserts:
            findings.append({
                "level": "WARN",
                "rule": "test-weakening",
                "file": rel_path,
                "line": 0,
                "message": (
                    f"检测到测试断言净减少（删除 {deleted_asserts} 条，新增 {added_asserts} 条），"
                    "请核对是否存在削弱测试覆盖的行为。"
                ),
            })
    return findings


NARROW_PR_MAX_CODE_FILES = 15
NARROW_PR_MAX_ADDED_LINES = 400


def check_narrow_pr(
    changed_files: list[str],
    added_by_file: dict[str, list[tuple[int, str]]],
    *,
    max_code_files: int = NARROW_PR_MAX_CODE_FILES,
    max_added_lines: int = NARROW_PR_MAX_ADDED_LINES,
) -> list[dict[str, Any]]:
    """WARN when a single change exceeds narrow-PR limits (code files or effective added lines)."""
    code_files = [
        f.replace("\\", "/")
        for f in sorted(set(changed_files))
        if Path(f).suffix.lower() in CODE_SUFFIXES and not is_test_file(f)
    ]
    added_lines = 0
    for f in code_files:
        suffix = Path(f).suffix.lower()
        added_lines += sum(1 for _, text in added_by_file.get(f, []) if _is_effective_code_line(text, suffix))

    findings: list[dict[str, Any]] = []
    if len(code_files) > max_code_files or added_lines > max_added_lines:
        findings.append({
            "level": "WARN",
            "rule": "narrow-pr",
            "file": code_files[0] if code_files else "",
            "line": 0,
            "message": (
                f"改动较宽（代码文件 {len(code_files)} 个 / 有效新增 {added_lines} 行，"
                f"建议 ≤ {max_code_files} 个文件且 ≤ {max_added_lines} 行），请考虑拆分为更窄的原子提交。"
            ),
        })
    return findings


def _run_git(repo: Path, args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )


def _has_head_commit(repo: Path) -> bool:
    return _run_git(repo, ["rev-parse", "--verify", "HEAD"]).returncode == 0


def collect_diff(
    repo: Path,
    *,
    staged: bool = False,
    base: str = "",
) -> tuple[list[str], dict[str, list[tuple[int, str]]], dict[str, list[str]]]:
    if staged:
        diff_args = ["diff", "--cached", "-U0"]
        names_args = ["diff", "--cached", "--name-only"]
    elif base:
        diff_args = ["diff", base, "-U0"]
        names_args = ["diff", base, "--name-only"]
    elif _has_head_commit(repo):
        diff_args = ["diff", "HEAD", "-U0"]
        names_args = ["diff", "HEAD", "--name-only"]
    else:
        diff_args = ["diff", "--cached", "-U0"]
        names_args = ["diff", "--cached", "--name-only"]

    diff_proc = _run_git(repo, diff_args)
    names_proc = _run_git(repo, names_args)
    if diff_proc.returncode != 0:
        raise RuntimeError(f"git diff failed: {diff_proc.stderr.strip()}")

    changed_files = [line.strip().replace("\\", "/") for line in names_proc.stdout.splitlines() if line.strip()]
    added_by_file, removed_by_file = parse_unified_diff_detailed(diff_proc.stdout)

    # In default workspace mode, also inspect untracked code/doc files so newly written files aren't missed.
    if not staged and not base:
        untracked = _run_git(repo, ["ls-files", "--others", "--exclude-standard"])
        if untracked.returncode == 0:
            for rel in untracked.stdout.splitlines():
                rel = rel.strip().replace("\\", "/")
                if not rel:
                    continue
                if rel not in changed_files:
                    changed_files.append(rel)
                suffix = Path(rel).suffix.lower()
                if suffix in CODE_SUFFIXES and rel not in added_by_file:
                    full_path = repo / rel
                    if full_path.is_file():
                        try:
                            text = full_path.read_text(encoding="utf-8")
                        except (OSError, UnicodeDecodeError):
                            continue
                        added_by_file[rel] = [(i, ln) for i, ln in enumerate(text.splitlines(), start=1)]

    return sorted(set(changed_files)), added_by_file, removed_by_file


def evaluate_diff(
    changed_files: list[str],
    added_by_file: dict[str, list[tuple[int, str]]],
    removed_by_file: dict[str, list[str]] | None = None,
) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    findings.extend(check_sensitive_logging(added_by_file))
    findings.extend(check_temp_artifacts(changed_files))
    findings.extend(check_doc_sync(changed_files))
    findings.extend(check_complex_comments(added_by_file))
    findings.extend(check_business_logging(added_by_file))
    findings.extend(check_test_weakening(added_by_file, removed_by_file))
    findings.extend(check_narrow_pr(changed_files, added_by_file))
    errors = sum(1 for f in findings if f["level"] == "ERROR")
    warns = sum(1 for f in findings if f["level"] == "WARN")
    return {
        "changedFiles": changed_files,
        "errors": errors,
        "warnings": warns,
        "findings": findings,
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".", help="Target Git repository path")
    parser.add_argument("--staged", action="store_true", help="Inspect staged diff (for pre-commit)")
    parser.add_argument("--base", default="", help="Compare against a git ref (e.g. HEAD~1 or origin/main)")
    parser.add_argument("--strict", action="store_true", help="Treat WARN findings as non-zero exit")
    parser.add_argument("--json", action="store_true", help="Print structured JSON output")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    repo = Path(args.repo).resolve()
    try:
        changed_files, added_by_file, removed_by_file = collect_diff(repo, staged=args.staged, base=args.base)
        report = evaluate_diff(changed_files, added_by_file, removed_by_file)
    except Exception as exc:
        if args.json:
            print(json.dumps({"status": "FAILED", "error": str(exc)}, ensure_ascii=False))
        else:
            print(f"[ERROR] {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(
            f"Diff hygiene check ({len(report['changedFiles'])} files): "
            f"{report['errors']} error(s), {report['warnings']} warning(s)"
        )
        for item in report["findings"]:
            loc = f"{item['file']}:{item['line']}" if item["line"] else item["file"]
            print(f"  [{item['level']}] ({item['rule']}) {loc} - {item['message']}")

    if report["errors"] > 0:
        return 1
    if args.strict and report["warnings"] > 0:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
