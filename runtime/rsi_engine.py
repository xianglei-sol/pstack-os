"""RSI (Reflect / Ruminate / Meditate / Promote) engine for pstack-os."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
import sys
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from runtime.paths import PSTACK_ROOT, load_config

CODE_CATEGORIES: set[str] = {"hook", "unit-test", "eval", "script-guard"}
VALID_CATEGORIES: set[str] = {"prose", "brain-pattern", "hook", "unit-test", "eval", "script-guard"}

ANCHOR_START = "<!-- AUTO-SESSIONS:START -->"
ANCHOR_END = "<!-- AUTO-SESSIONS:END -->"

FENCED_CODE_RE = re.compile(r"```.*?```", re.DOTALL)
INLINE_CODE_RE = re.compile(r"`[^`\n]+`")
WIKILINK_RE = re.compile(r"\[\[([^\]|#\n]+)(?:[|#][^\]\n]*)?\]\]")
MD_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)#\n]+)(?:#[^)\n]*)?\)")
GIT_FIX_RE = re.compile(r"\b(fix|revert|hotfix)\b", re.IGNORECASE)
TRANSCRIPT_MARKERS = ("[FAIL]", "ERROR", "/correct", "再次")
SKIP_LINK_PREFIXES = ("http://", "https://", "mailto:", "file://", "#")


def _log(node: str, **fields: Any) -> None:
    kv = " ".join(f"{k}={v}" for k, v in fields.items())
    print(f"[{node}] {kv}", file=sys.stderr)


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _slugify(text: str, max_len: int = 48) -> str:
    cleaned = re.sub(r"[^\w\u4e00-\u9fff-]+", "-", text.strip().lower(), flags=re.UNICODE)
    cleaned = re.sub(r"-{2,}", "-", cleaned).strip("-_")
    if not cleaned:
        return hashlib.sha1(text.encode("utf-8", errors="ignore")).hexdigest()[:8]
    return cleaned[:max_len].strip("-_") or hashlib.sha1(text.encode("utf-8")).hexdigest()[:8]


def _normalize_pattern_key(title: str, explicit_key: str) -> str:
    """模式指纹归一化：优先采用显式 pattern_key，否则从标题推导稳定的短标识。"""
    source = explicit_key.strip() if explicit_key and explicit_key.strip() else title
    return _slugify(source, max_len=64)


def parse_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    """解析 Markdown 顶部 YAML frontmatter 子集（零外部依赖）。"""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, text
    end_idx = -1
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    if end_idx < 0:
        return {}, text

    meta: dict[str, Any] = {}
    current_list_key: str | None = None
    for raw in lines[1:end_idx]:
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("- ") and current_list_key is not None:
            meta.setdefault(current_list_key, []).append(stripped[2:].strip().strip("\"'"))
            continue
        if ":" not in raw:
            current_list_key = None
            continue
        k, v = raw.split(":", 1)
        key = k.strip()
        val = v.strip()
        if not val:
            meta[key] = []
            current_list_key = key
            continue
        current_list_key = None
        if val.startswith("[") and val.endswith("]"):
            inner = val[1:-1].strip()
            meta[key] = [x.strip().strip("\"'") for x in inner.split(",") if x.strip()] if inner else []
        elif (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
            meta[key] = val[1:-1]
        else:
            meta[key] = val

    body = "\n".join(lines[end_idx + 1 :])
    return meta, body


def _strip_code(text: str) -> str:
    """剔除代码块与行内代码，避免文档示例中的 wikilink 误报为断链。"""
    no_fenced = FENCED_CODE_RE.sub("", text)
    return INLINE_CODE_RE.sub("", no_fenced)


def _read_corrections(root: Path) -> list[dict[str, Any]]:
    path = Path(root) / "evals" / "corrections.jsonl"
    if not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
            if isinstance(obj, dict):
                rows.append(obj)
        except json.JSONDecodeError:
            _log("rsi.corrections", action="skip_invalid_line")
    return rows


def _write_corrections(root: Path, rows: list[dict[str, Any]]) -> None:
    path = Path(root) / "evals" / "corrections.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    content = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows)
    path.write_text(content, encoding="utf-8")


def _extract_heading_title(body: str, fallback: str) -> str:
    for line in body.splitlines():
        stripped = line.strip()
        if stripped.startswith("# "):
            return stripped[2:].strip()
    return fallback


def refresh_auto_sessions_anchor(root: Path) -> Path:
    """幂等刷新 brain/index.md 的 AUTO-SESSIONS 锚点区，防止孤儿或已归档断链。"""
    root_path = Path(root)
    brain_dir = root_path / "brain"
    sessions_dir = brain_dir / "sessions"
    index_path = brain_dir / "index.md"
    brain_dir.mkdir(parents=True, exist_ok=True)

    bullets: list[str] = []
    if sessions_dir.is_dir():
        for note in sorted(sessions_dir.glob("*.md"), reverse=True):
            raw = note.read_text(encoding="utf-8")
            meta, body = parse_frontmatter(raw)
            title = _extract_heading_title(body, note.stem)
            note_date = str(meta.get("date", ""))
            category = str(meta.get("category", ""))
            suffix_parts = [p for p in (note_date, category) if p]
            suffix = f" ({', '.join(suffix_parts)})" if suffix_parts else ""
            bullets.append(f"- [[sessions/{note.stem}]] — {title}{suffix}")

    block_body = "\n".join(bullets) if bullets else "<!-- 暂无会话反思记录 -->"
    new_block = f"{ANCHOR_START}\n{block_body}\n{ANCHOR_END}"

    if not index_path.is_file():
        content = f"# Brain Index\n\n## Sessions\n\n{new_block}\n"
        index_path.write_text(content, encoding="utf-8")
        return index_path

    existing = index_path.read_text(encoding="utf-8")
    if ANCHOR_START in existing and ANCHOR_END in existing:
        start_idx = existing.index(ANCHOR_START)
        end_idx = existing.index(ANCHOR_END) + len(ANCHOR_END)
        updated = existing[:start_idx] + new_block + existing[end_idx:]
    else:
        sep = "\n\n" if existing.endswith("\n") else "\n\n"
        updated = f"{existing.rstrip()}{sep}## Sessions\n\n{new_block}\n"

    if updated != existing:
        index_path.write_text(updated, encoding="utf-8")
    return index_path


def reflect(
    root: Path,
    title: str,
    symptom: str,
    lesson: str,
    category: str,
    pattern_key: str = "",
    evidence: str = "",
    verified_commit: str = "",
) -> dict[str, Any]:
    """记录一次反思纠错：生成会话笔记、追加 corrections.jsonl 并刷新索引锚点。"""
    if category not in VALID_CATEGORIES:
        raise ValueError(f"Invalid category '{category}'. Expected one of {sorted(VALID_CATEGORIES)}")

    root_path = Path(root)
    now_iso = _now_iso()
    date_str = now_iso[:10]
    norm_key = _normalize_pattern_key(title, pattern_key)
    slug = _slugify(title)
    sessions_dir = root_path / "brain" / "sessions"
    sessions_dir.mkdir(parents=True, exist_ok=True)

    # 若同日同 slug 已存在，追加序号避免覆盖历史反思证据。
    note_path = sessions_dir / f"{date_str}-{slug}.md"
    counter = 2
    while note_path.exists():
        note_path = sessions_dir / f"{date_str}-{slug}-{counter}.md"
        counter += 1

    promoted = category in CODE_CATEGORIES
    corr_id = f"cor-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:6]}"
    rel_note = note_path.relative_to(root_path).as_posix()

    frontmatter = "\n".join(
        [
            "---",
            f"date: {date_str}",
            "type: session",
            f"pattern_key: {norm_key}",
            f"category: {category}",
            "status: active",
            "---",
        ]
    )
    body_lines = [
        frontmatter,
        "",
        f"# {title}",
        "",
        f"- **ID**: `{corr_id}`",
        f"- **Pattern Key**: `{norm_key}`",
        f"- **Category**: `{category}`",
        f"- **Code Enforced**: `{'true' if promoted else 'false'}`",
    ]
    if evidence:
        body_lines.append(f"- **Evidence**: {evidence}")
    if verified_commit:
        body_lines.append(f"- **Verified Commit**: `{verified_commit}`")
    body_lines.extend(
        [
            "",
            "## 现象（Symptom）",
            "",
            symptom.strip() or "（未填写）",
            "",
            "## 教训（Lesson）",
            "",
            lesson.strip() or "（未填写）",
            "",
        ]
    )
    note_path.write_text("\n".join(body_lines), encoding="utf-8")

    record: dict[str, Any] = {
        "id": corr_id,
        "timestamp": now_iso,
        "title": title,
        "pattern_key": norm_key,
        "category": category,
        "symptom": symptom,
        "lesson": lesson,
        "evidence": evidence,
        "verified_commit": verified_commit,
        "promoted": promoted,
        "artifact": rel_note,
    }
    if promoted:
        record["promoted_category"] = category
        record["promoted_at"] = now_iso

    corr_path = root_path / "evals" / "corrections.jsonl"
    corr_path.parent.mkdir(parents=True, exist_ok=True)
    with corr_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record, ensure_ascii=False) + "\n")

    refresh_auto_sessions_anchor(root_path)
    _log(
        "rsi.reflect",
        id=corr_id,
        pattern_key=norm_key,
        category=category,
        promoted=promoted,
    )
    return {
        "id": corr_id,
        "pattern_key": norm_key,
        "session_note": rel_note,
        "promoted": promoted,
    }


def _scan_transcripts(transcript_paths: list[Path] | None) -> list[dict[str, Any]]:
    if not transcript_paths:
        return []
    signals: list[dict[str, Any]] = []
    for raw_path in transcript_paths:
        tpath = Path(raw_path)
        if not tpath.is_file():
            continue
        text = tpath.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        for marker in TRANSCRIPT_MARKERS:
            hits = [ln.strip()[:120] for ln in lines if marker in ln]
            if hits:
                signals.append(
                    {
                        "path": str(tpath),
                        "marker": marker,
                        "count": len(hits),
                        "samples": hits[:3],
                    }
                )
    return signals


def _scan_git_signals(repo_path: Path | None, days: int) -> list[dict[str, Any]]:
    """扫描近期 git fix/revert/hotfix 聚类；对无 git 或 0-commit 仓库优雅降级为空列表。"""
    if repo_path is None:
        return []
    repo = Path(repo_path)
    if not repo.is_dir():
        return []
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo), "log", f"--since={days}.days", "--oneline", "--no-merges"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=30,
        )
    except (FileNotFoundError, OSError, subprocess.TimeoutExpired) as exc:
        _log("rsi.ruminate", action="git_skip", reason=type(exc).__name__)
        return []

    if proc.returncode != 0:
        # 0-commit 仓库或非 git 目录会返回非零退出码，此处按无信号处理而不中断反刍流程。
        return []

    buckets: dict[str, list[str]] = {}
    for line in proc.stdout.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        match = GIT_FIX_RE.search(stripped)
        if match:
            kw = match.group(1).lower()
            buckets.setdefault(kw, []).append(stripped[:120])

    return [
        {"keyword": kw, "count": len(commits), "commits": commits[:10]}
        for kw, commits in sorted(buckets.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    ]


def ruminate(
    root: Path,
    transcript_paths: list[Path] | None = None,
    repo_path: Path | None = None,
    days: int = 14,
    write_backlog: bool = False,
) -> dict[str, Any]:
    """聚合未晋升重复模式、对话信号与 Git 修复聚类，可选自动入队 backlog。"""
    root_path = Path(root)
    cfg = load_config(root_path)
    threshold = int(cfg.get("rsi", {}).get("repeatThreshold", 2))

    rows = _read_corrections(root_path)
    groups: dict[str, dict[str, Any]] = {}
    for row in rows:
        pk = str(row.get("pattern_key") or "").strip()
        if not pk:
            continue
        grp = groups.setdefault(
            pk,
            {
                "pattern_key": pk,
                "count": 0,
                "promoted_count": 0,
                "titles": [],
                "latest_timestamp": "",
            },
        )
        grp["count"] += 1
        if row.get("promoted") or row.get("category") in CODE_CATEGORIES:
            grp["promoted_count"] += 1
        title = str(row.get("title") or "")
        if title and title not in grp["titles"]:
            grp["titles"].append(title)
        ts = str(row.get("timestamp") or "")
        if ts > grp["latest_timestamp"]:
            grp["latest_timestamp"] = ts

    unpromoted_repeats: list[dict[str, Any]] = [
        {
            "pattern_key": grp["pattern_key"],
            "count": grp["count"],
            "titles": grp["titles"],
            "latest_timestamp": grp["latest_timestamp"],
        }
        for grp in groups.values()
        if grp["count"] >= threshold and grp["promoted_count"] == 0
    ]
    unpromoted_repeats.sort(key=lambda x: (-x["count"], x["pattern_key"]))

    transcript_signals = _scan_transcripts(transcript_paths)
    git_signals = _scan_git_signals(repo_path, days)

    queued_backlog_ids: list[str] = []
    if write_backlog and unpromoted_repeats:
        from runtime import noodle_engine

        for item in unpromoted_repeats:
            pk = item["pattern_key"]
            dedupe_key = f"rsi-promote:{pk}"
            existing_ids = {
                bi.get("id")
                for bi in noodle_engine.load_backlog(root_path).get("items", [])
                if bi.get("dedupe_key") == dedupe_key and bi.get("status") in {"ready", "scheduled"}
            }
            bl_item = noodle_engine.add_backlog(
                root_path,
                title=f"晋升重复纠错模式: {pk}",
                skill="principle-encode-in-structure",
                priority="high",
                risk_tier="standard",
                source="rsi-ruminate",
                dedupe_key=dedupe_key,
            )
            if bl_item["id"] not in existing_ids:
                queued_backlog_ids.append(bl_item["id"])

    _log(
        "rsi.ruminate",
        unpromoted=len(unpromoted_repeats),
        transcript_signals=len(transcript_signals),
        git_signals=len(git_signals),
        queued=len(queued_backlog_ids),
    )
    return {
        "unpromoted_repeats": unpromoted_repeats,
        "transcript_signals": transcript_signals,
        "git_signals": git_signals,
        "queued_backlog_ids": queued_backlog_ids,
    }


def _collect_brain_notes(brain_dir: Path) -> list[Path]:
    notes: list[Path] = []
    if not brain_dir.is_dir():
        return notes
    for path in sorted(brain_dir.rglob("*.md")):
        rel = path.relative_to(brain_dir)
        if ".archive" in rel.parts:
            continue
        if rel.as_posix() == "index.md":
            continue
        notes.append(path)
    return notes


def _build_note_targets(brain_dir: Path, notes: list[Path]) -> tuple[set[str], dict[str, str]]:
    """构建 wikilink 目标集合（stem、相对无后缀路径、相对完整路径），统一小写做匹配。"""
    targets: set[str] = {"index", "index.md"}
    stem_counts: dict[str, int] = {}
    for note in notes:
        rel = note.relative_to(brain_dir).as_posix()
        rel_no_ext = rel[:-3] if rel.endswith(".md") else rel
        stem = note.stem
        targets.add(rel.lower())
        targets.add(rel_no_ext.lower())
        targets.add(stem.lower())
        stem_counts[stem.lower()] = stem_counts.get(stem.lower(), 0) + 1
    return targets, {k: str(v) for k, v in stem_counts.items()}


def _is_note_linked_in_index(note: Path, brain_dir: Path, index_links: set[str]) -> bool:
    rel = note.relative_to(brain_dir).as_posix()
    rel_no_ext = rel[:-3] if rel.endswith(".md") else rel
    candidates = {
        note.stem.lower(),
        rel_no_ext.lower(),
        rel.lower(),
        f"./{rel}".lower(),
        f"brain/{rel}".lower(),
        f"brain/{rel_no_ext}".lower(),
    }
    return bool(candidates & index_links)


def _extract_index_links(index_text: str) -> set[str]:
    clean = _strip_code(index_text)
    links: set[str] = set()
    for match in WIKILINK_RE.finditer(clean):
        target = match.group(1).strip().replace("\\", "/").lstrip("./")
        if target:
            links.add(target.lower())
    for match in MD_LINK_RE.finditer(clean):
        raw = match.group(1).strip()
        if not raw or raw.startswith(SKIP_LINK_PREFIXES):
            continue
        if any(tok in raw for tok in ("{", "}", "<", ">")):
            continue
        norm = raw.replace("\\", "/").split("?", 1)[0].lstrip("./")
        if norm:
            links.add(norm.lower())
            if norm.endswith(".md"):
                links.add(norm[:-3].lower())
    return links


def _is_note_stale(note: Path, cutoff: date) -> bool:
    meta, _ = parse_frontmatter(note.read_text(encoding="utf-8"))
    status = str(meta.get("status", "")).strip().lower()
    if status == "stale":
        return True
    if status == "draft":
        raw_date = str(meta.get("date", "")).strip()
        if raw_date:
            try:
                note_date = date.fromisoformat(raw_date[:10])
                return note_date < cutoff
            except ValueError:
                return False
    return False


def _scan_brain_state(root_path: Path, stale_days: int) -> tuple[list[Path], list[str], list[str], list[dict[str, str]]]:
    brain_dir = root_path / "brain"
    index_path = brain_dir / "index.md"
    notes = _collect_brain_notes(brain_dir)
    valid_targets, _ = _build_note_targets(brain_dir, notes)

    index_text = index_path.read_text(encoding="utf-8") if index_path.is_file() else ""
    index_links = _extract_index_links(index_text)
    cutoff = date.today() - timedelta(days=stale_days)

    orphans: list[str] = []
    stale_notes: list[str] = []
    for note in notes:
        rel_from_root = note.relative_to(root_path).as_posix()
        if not _is_note_linked_in_index(note, brain_dir, index_links):
            orphans.append(rel_from_root)
        if _is_note_stale(note, cutoff):
            stale_notes.append(rel_from_root)

    broken_wikilinks: list[dict[str, str]] = []
    scan_files = ([index_path] if index_path.is_file() else []) + notes
    for md_file in scan_files:
        clean = _strip_code(md_file.read_text(encoding="utf-8"))
        src_rel = md_file.relative_to(root_path).as_posix()
        for match in WIKILINK_RE.finditer(clean):
            raw_target = match.group(1).strip().replace("\\", "/").lstrip("./")
            if not raw_target or any(tok in raw_target for tok in ("{", "}", "<", ">")):
                continue
            key = raw_target.lower()
            key_no_ext = key[:-3] if key.endswith(".md") else key
            if key not in valid_targets and key_no_ext not in valid_targets:
                broken_wikilinks.append({"source": src_rel, "target": raw_target})

    return notes, orphans, stale_notes, broken_wikilinks


def meditate(root: Path, stale_days: int = 30, apply_prune: bool = False) -> dict[str, Any]:
    """巡检 brain/ 孤儿笔记、过期草稿与断链；apply_prune=True 时归档过期笔记并刷新索引。"""
    root_path = Path(root)
    brain_dir = root_path / "brain"
    notes, orphans, stale_notes, broken_wikilinks = _scan_brain_state(root_path, stale_days)

    pruned: list[str] = []
    if apply_prune and stale_notes:
        archive_root = brain_dir / ".archive"
        session_pruned = False
        for rel_from_root in stale_notes:
            src = root_path / rel_from_root
            if not src.is_file():
                continue
            rel_in_brain = src.relative_to(brain_dir)
            if rel_in_brain.parts and rel_in_brain.parts[0] == "sessions":
                session_pruned = True
            dest = archive_root / rel_in_brain
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                stamp = datetime.now().strftime("%Y%m%d%H%M%S")
                dest = dest.with_name(f"{dest.stem}-{stamp}{dest.suffix}")
            shutil.move(str(src), str(dest))
            pruned.append(rel_from_root)

        if session_pruned:
            refresh_auto_sessions_anchor(root_path)
        # 归档并刷新自动索引后重新核验，确保返回的孤儿/断链/计数反映终态。
        notes, orphans, _, broken_wikilinks = _scan_brain_state(root_path, stale_days)

    card = scorecard(root_path)
    passed = len(orphans) == 0 and len(broken_wikilinks) == 0
    _log(
        "rsi.meditate",
        notes=len(notes),
        orphans=len(orphans),
        stale=len(stale_notes),
        broken=len(broken_wikilinks),
        pruned=len(pruned),
        passed=passed,
    )
    return {
        "brain_notes": len(notes),
        "orphans": orphans,
        "stale_notes": stale_notes,
        "broken_wikilinks": broken_wikilinks,
        "pruned": pruned,
        "scorecard": card,
        "passed": passed,
    }


def promote(root: Path, pattern_key: str, target_category: str, artifact_path: str) -> dict[str, Any]:
    """将重复纠错模式晋升为结构化代码防线（hook/unit-test/eval/script-guard）。"""
    if target_category not in CODE_CATEGORIES:
        raise ValueError(
            f"target_category must be one of {sorted(CODE_CATEGORIES)}, got '{target_category}'"
        )

    root_path = Path(root)
    now_iso = _now_iso()
    rows = _read_corrections(root_path)
    updated = 0
    for row in rows:
        if str(row.get("pattern_key") or "").strip() == pattern_key:
            row["promoted"] = True
            row["promoted_category"] = target_category
            row["artifact"] = artifact_path
            row["promoted_at"] = now_iso
            updated += 1
    if updated > 0:
        _write_corrections(root_path, rows)

    backlog_path = root_path / ".noodle" / "backlog.json"
    if backlog_path.is_file():
        data = json.loads(backlog_path.read_text(encoding="utf-8"))
        changed = False
        target_dedupe = f"rsi-promote:{pattern_key}"
        for item in data.get("items", []):
            if item.get("status") == "done":
                continue
            if item.get("dedupe_key") == target_dedupe or pattern_key in str(item.get("title", "")):
                item["status"] = "done"
                item["updatedAt"] = now_iso
                changed = True
        if changed:
            backlog_path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    _log(
        "rsi.promote",
        pattern_key=pattern_key,
        target=target_category,
        updated=updated,
        artifact=artifact_path,
    )
    return {
        "pattern_key": pattern_key,
        "updated_records": updated,
        "artifact": artifact_path,
    }


def scorecard(root: Path = PSTACK_ROOT) -> dict[str, Any]:
    """输出 RSI 核心健康计分卡。"""
    root_path = Path(root)
    cfg = load_config(root_path)
    threshold = int(cfg.get("rsi", {}).get("repeatThreshold", 2))

    rows = _read_corrections(root_path)
    total = len(rows)
    code_enforced = 0
    pattern_stats: dict[str, list[int]] = {}
    for row in rows:
        is_code = bool(row.get("promoted")) or (row.get("category") in CODE_CATEGORIES)
        if is_code:
            code_enforced += 1
        pk = str(row.get("pattern_key") or "").strip()
        if pk:
            stat = pattern_stats.setdefault(pk, [0, 0])
            stat[0] += 1
            if is_code:
                stat[1] += 1

    unpromoted_repeats = sum(1 for count, promoted_cnt in pattern_stats.values() if count >= threshold and promoted_cnt == 0)
    rate_pct = round(code_enforced * 100.0 / total, 1) if total > 0 else 0.0
    brain_note_count = len(_collect_brain_notes(root_path / "brain"))

    if total == 0:
        health = "empty"
    elif unpromoted_repeats > 0:
        health = "needs-promotion"
    else:
        health = "healthy"

    return {
        "total_corrections": total,
        "code_enforced": code_enforced,
        "code_enforced_rate_pct": rate_pct,
        "unique_patterns": len(pattern_stats),
        "unpromoted_repeats": unpromoted_repeats,
        "brain_note_count": brain_note_count,
        "rsi_health": health,
    }
