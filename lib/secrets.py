"""Local secret resolution helper. Never prints or logs secret values."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Iterable, Mapping


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_WORKSPACE_SECRETS = REPO_ROOT / ".secrets" / "secrets.local.json"
DEFAULT_HOME_SECRETS = Path.home() / ".ai-secrets" / "secrets.json"


def get_secrets_file_candidates() -> list[Path]:
    """Return candidate secret JSON files ordered from highest to lowest priority."""
    candidates: list[Path] = []
    override = os.environ.get("AI_OS_SECRETS_FILE", "").strip()
    if override:
        candidates.append(Path(override).expanduser())
    candidates.append(DEFAULT_HOME_SECRETS)
    candidates.append(DEFAULT_WORKSPACE_SECRETS)
    # 跨目录通过 PSTACK_OS_HOME 复用时，补充读取该根目录下的私有凭据文件。
    pstack_home = os.environ.get("PSTACK_OS_HOME", "").strip()
    if pstack_home:
        home_secret = Path(pstack_home).expanduser().resolve() / ".secrets" / "secrets.local.json"
        if home_secret != DEFAULT_WORKSPACE_SECRETS.resolve():
            candidates.append(home_secret)
    return candidates


def _read_json_secrets(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    if not isinstance(raw, dict):
        return {}
    result: dict[str, str] = {}
    for k, v in raw.items():
        if isinstance(k, str) and v is not None:
            text = str(v).strip()
            if text:
                result[k.strip()] = text
    return result


def load_local_secrets() -> dict[str, str]:
    """Merge local secret files; earlier candidates in get_secrets_file_candidates() win."""
    merged: dict[str, str] = {}
    for path in reversed(get_secrets_file_candidates()):
        merged.update(_read_json_secrets(path))
    return merged


def _read_properties(path: Path) -> dict[str, str]:
    if not path.is_file():
        return {}
    result: dict[str, str] = {}
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return {}
    for raw in lines:
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip()
        if k and v:
            result[k] = v
    return result


def get_secret(
    key: str,
    *,
    env_names: Iterable[str] = (),
    fallback_properties: Path | None = None,
    default: str = "",
    required: bool = False,
) -> str:
    """Resolve a secret value from env -> local secrets JSON -> optional .properties -> default."""
    # 优先级：环境变量 > 自定义/全局私密库 > 工作区私密库 > 可选旧 .properties；错误信息绝不带值。
    lookup_keys = [key, *(name for name in env_names if name and name != key)]

    # 1. Environment variables (highest priority)
    for name in lookup_keys:
        val = os.environ.get(name, "").strip()
        if val:
            return val

    # 2. Local secrets JSON files
    local = load_local_secrets()
    for name in lookup_keys:
        val = local.get(name, "").strip()
        if val:
            return val

    # 3. Optional legacy .properties file fallback
    if fallback_properties is not None:
        props = _read_properties(fallback_properties)
        for name in lookup_keys:
            val = props.get(name, "").strip()
            if val:
                return val

    if default:
        return default
    if required:
        raise ValueError(f"Missing required secret: {key}")
    return ""


def check_secrets(
    keys: Iterable[str],
    *,
    aliases: Mapping[str, Iterable[str]] | None = None,
) -> dict[str, dict[str, Any]]:
    """Report configuration status for secret keys without ever returning values."""
    local = load_local_secrets()
    status: dict[str, dict[str, Any]] = {}
    for key in keys:
        lookup_keys = [key, *(aliases.get(key, ()) if aliases else ())]
        source = "missing"
        for name in lookup_keys:
            if os.environ.get(name, "").strip():
                source = "env"
                break
        if source == "missing":
            for name in lookup_keys:
                if local.get(name, "").strip():
                    source = "secrets_file"
                    break
        status[key] = {"configured": source != "missing", "source": source}
    return status


def resolve_output_dir(env_var: str, default_subdir: str) -> Path:
    """Resolve a user-agnostic output directory from env var or Path.home()."""
    configured = os.environ.get(env_var, "").strip()
    if configured:
        return Path(configured).expanduser()
    return Path.home() / default_subdir
