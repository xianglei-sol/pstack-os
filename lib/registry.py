"""Machine-readable, secret-free resource registry loader."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_REGISTRY_PATH = REPO_ROOT / "registry" / "resources.json"


def load_registry(path: Path | None = None) -> dict[str, Any]:
    """Load the secret-free service and infrastructure registry."""
    target = path or DEFAULT_REGISTRY_PATH
    data = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"Registry must be a JSON object: {target}")
    return data


def list_services(path: Path | None = None) -> list[dict[str, Any]]:
    """Return all registered services."""
    services = load_registry(path).get("services", [])
    if not isinstance(services, list):
        raise ValueError("Registry 'services' field must be a list")
    return services


def resolve_service(alias: str, path: Path | None = None) -> dict[str, Any]:
    """Resolve a service by id, name, appId, uk, or alias (case-insensitive exact match)."""
    normalized = alias.strip().lower()
    if not normalized:
        raise ValueError("Service alias must not be empty")

    matches: list[dict[str, Any]] = []
    for svc in list_services(path):
        candidates = {
            str(svc.get("id", "")).lower(),
            str(svc.get("name", "")).lower(),
            str(svc.get("appId", "")).lower(),
            str(svc.get("uk", "")).lower(),
            *(str(a).lower() for a in svc.get("aliases", [])),
        }
        if normalized in candidates:
            matches.append(svc)

    # 统一按大小写不敏感精确匹配；多重命中抛异常防误连错服务或发错凭据。
    if not matches:
        raise ValueError(f"Unknown service alias: {alias}")
    if len(matches) > 1:
        matched_ids = ", ".join(str(m.get("id", "?")) for m in matches)
        raise ValueError(f"Ambiguous service alias '{alias}' matches: {matched_ids}")
    return matches[0]
