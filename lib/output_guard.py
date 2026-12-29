"""Output size guard to prevent context-window flooding from large query results.

Spills oversized text to the OS temp directory (never into business Git repos) and
returns a compact summary containing byte/line counts, spill path, and head/tail previews.
"""

from __future__ import annotations

import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any

DEFAULT_MAX_BYTES = 20_000
DEFAULT_MAX_LINES = 200
SPILL_SUBDIR = "ai-os-outputs"


def _default_spill_dir() -> Path:
    return Path(tempfile.gettempdir()) / SPILL_SUBDIR


def guard_output(
    text: str,
    *,
    max_bytes: int = DEFAULT_MAX_BYTES,
    max_lines: int = DEFAULT_MAX_LINES,
    prefix: str = "output",
    preview_head: int = 25,
    preview_tail: int = 10,
    spill_dir: Path | None = None,
    force_full: bool = False,
) -> dict[str, Any]:
    """Return text unchanged if within budget, otherwise spill full content to temp file."""
    encoded_size = len(text.encode("utf-8"))
    lines = text.splitlines()
    line_count = len(lines)

    bypass_env = os.environ.get("AI_OS_FULL_OUTPUT", "").strip() == "1"
    if force_full or bypass_env or (encoded_size <= max_bytes and line_count <= max_lines):
        return {
            "spilled": False,
            "text": text,
            "spillPath": None,
            "bytes": encoded_size,
            "lines": line_count,
        }

    # 大输出落盘到系统临时目录，避免污染业务 Git 仓库或塞爆模型上下文窗口
    target_dir = spill_dir or _default_spill_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    safe_prefix = "".join(ch if ch.isalnum() or ch in ("_", "-") else "_" for ch in prefix) or "output"
    spill_path = target_dir / f"{safe_prefix}_{ts}_{os.getpid()}.txt"
    spill_path.write_text(text, encoding="utf-8")

    head = lines[: max(preview_head, 0)]
    tail = lines[-preview_tail:] if preview_tail > 0 and line_count > len(head) else []
    omitted = max(line_count - len(head) - len(tail), 0)

    parts = [
        f"[OUTPUT_GUARD] 输出过大已自动落盘（防上下文爆炸）：{encoded_size} bytes, {line_count} lines",
        f"完整文件：{spill_path}",
        "如需完整 stdout，可附加 --full-output 或设置环境变量 AI_OS_FULL_OUTPUT=1。",
        "--- 开头预览 ---",
        *head,
    ]
    if omitted > 0:
        parts.append(f"...（已省略中间 {omitted} 行，请按需检索落盘文件）...")
    if tail:
        parts.append("--- 末尾预览 ---")
        parts.extend(tail)

    return {
        "spilled": True,
        "text": "\n".join(parts) + "\n",
        "spillPath": str(spill_path),
        "bytes": encoded_size,
        "lines": line_count,
    }
