"""Path resolution, config loading, and registry access for pstack-os."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

PSTACK_ROOT = Path(__file__).resolve().parents[1]
LEGACY_ROOT = PSTACK_ROOT


def get_pstack_home(default: Path = PSTACK_ROOT) -> Path:
    """优先从 PSTACK_OS_HOME 解析仓库根目录，未设置或无效时回退当前检出目录。"""
    configured = os.environ.get("PSTACK_OS_HOME", "").strip()
    if configured:
        candidate = Path(configured).expanduser()
        if candidate.is_dir() and (candidate / "pstack.config.json").is_file():
            return candidate.resolve()
    return Path(default).resolve()


def detect_python_command(platform_name: str | None = None) -> str:
    """按运行平台选择 Python 可执行名：Windows 用 python，macOS/Linux 用 python3。"""
    target = (platform_name or os.name).strip().lower()
    if target in {"nt", "win32", "windows"}:
        return "python"
    return "python3"

DEFAULT_CONFIG: dict[str, Any] = {
    "schemaVersion": 1,
    "trustMode": "supervised",
    "budgets": {
        "agentsMaxBytes": 4096,
        "skillFrontmatterMaxBytes": 12000,
        "skillDescriptionMaxBytes": 1000,
    },
    "rsi": {
        "staleDays": 30,
        "repeatThreshold": 2,
        "targetCodeEnforcedPct": 80,
    },
    "noodle": {
        "maxConcurrentOrders": 3,
    },
}


def ensure_legacy_on_path() -> None:
    """将仓库根目录注入 sys.path，以复用 lib.secrets 与 lib.output_guard。"""
    legacy_str = str(LEGACY_ROOT)
    if legacy_str not in sys.path:
        sys.path.insert(0, legacy_str)


def load_config(root: Path = PSTACK_ROOT) -> dict[str, Any]:
    """读取 pstack.config.json，缺失字段以默认值兜底，避免测试临时目录报错。"""
    cfg_path = Path(root) / "pstack.config.json"
    merged: dict[str, Any] = {
        "schemaVersion": DEFAULT_CONFIG["schemaVersion"],
        "trustMode": DEFAULT_CONFIG["trustMode"],
        "budgets": dict(DEFAULT_CONFIG["budgets"]),
        "rsi": dict(DEFAULT_CONFIG["rsi"]),
        "noodle": dict(DEFAULT_CONFIG["noodle"]),
    }
    if not cfg_path.is_file():
        return merged
    raw = json.loads(cfg_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return merged
    for key in ("schemaVersion", "trustMode"):
        if key in raw:
            merged[key] = raw[key]
    for section in ("budgets", "rsi", "noodle"):
        if isinstance(raw.get(section), dict):
            merged[section].update(raw[section])
    return merged


def get_registry(root: Path = PSTACK_ROOT) -> dict[str, Any]:
    """读取无密服务注册表 registry/resources.json。"""
    reg_path = Path(root) / "registry" / "resources.json"
    if not reg_path.is_file():
        return {
            "schemaVersion": 1,
            "services": [],
            "infrastructure": [],
            "secretKeys": [],
        }
    raw = json.loads(reg_path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        return {
            "schemaVersion": 1,
            "services": [],
            "infrastructure": [],
            "secretKeys": [],
        }
    return raw
