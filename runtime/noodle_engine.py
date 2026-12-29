"""Noodle-style autonomous scheduling, worktree dispatch, Proof-of-Work verify & trust-gated merge."""

from __future__ import annotations

import json
import subprocess
import sys
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from runtime import rsi_engine
from runtime.paths import PSTACK_ROOT, ensure_legacy_on_path, load_config

PRIORITY_RANK = {
    "critical": 0,
    "high": 1,
    "normal": 2,
    "low": 3,
}
ACTIVE_ORDER_STATUSES = {"pending", "dispatched"}
ACTIVE_BACKLOG_STATUSES = {"ready", "scheduled"}


def _log(node: str, **fields: Any) -> None:
    kv = " ".join(f"{k}={v}" for k, v in fields.items())
    print(f"[{node}] {kv}", file=sys.stderr)


def _now_iso() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _noodle_dir(root: Path) -> Path:
    d = Path(root) / ".noodle"
    d.mkdir(parents=True, exist_ok=True)
    return d


def load_backlog(root: Path) -> dict[str, Any]:
    path = _noodle_dir(root) / "backlog.json"
    if not path.is_file():
        return {"schemaVersion": 1, "items": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return {"schemaVersion": 1, "items": []}
    data.setdefault("schemaVersion", 1)
    data.setdefault("items", [])
    return data


def _save_backlog(root: Path, data: dict[str, Any]) -> None:
    path = _noodle_dir(root) / "backlog.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def load_orders(root: Path) -> dict[str, Any]:
    path = _noodle_dir(root) / "orders.json"
    if not path.is_file():
        return {"schemaVersion": 1, "orders": []}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return {"schemaVersion": 1, "orders": []}
    data.setdefault("schemaVersion", 1)
    data.setdefault("orders", [])
    return data


def _save_orders(root: Path, data: dict[str, Any]) -> None:
    path = _noodle_dir(root) / "orders.json"
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _normalize_owner_path(raw: str) -> str:
    norm = raw.replace("\\", "/").strip().strip("/")
    if norm.startswith("./"):
        norm = norm[2:]
    return norm.lower()


def _paths_overlap(paths_a: list[str], paths_b: list[str]) -> bool:
    """判断两组 owner_paths 是否重叠（含父子目录前缀包含），防止并发订单修改同一文件域。"""
    norm_a = [_normalize_owner_path(p) for p in paths_a if p and p.strip()]
    norm_b = [_normalize_owner_path(p) for p in paths_b if p and p.strip()]
    if not norm_a or not norm_b:
        return False
    for pa in norm_a:
        for pb in norm_b:
            if pa == pb or pa.startswith(pb + "/") or pb.startswith(pa + "/"):
                return True
    return False


def discover_scheduled_skills(root: Path = PSTACK_ROOT) -> list[dict[str, Any]]:
    """扫描 skills/*/SKILL.md 的 YAML frontmatter，提取声明了 schedule 的定时技能。"""
    root_path = Path(root)
    skills_dir = root_path / "skills"
    if not skills_dir.is_dir():
        return []
    found: list[dict[str, Any]] = []
    for skill_md in sorted(skills_dir.glob("*/SKILL.md")):
        meta, _ = rsi_engine.parse_frontmatter(skill_md.read_text(encoding="utf-8"))
        schedule = str(meta.get("schedule", "")).strip()
        if not schedule:
            continue
        found.append(
            {
                "skill": str(meta.get("name") or skill_md.parent.name),
                "schedule": schedule,
                "description": str(meta.get("description", "")),
                "path": skill_md.relative_to(root_path).as_posix(),
            }
        )
    return found


def build_mise(root: Path = PSTACK_ROOT, write: bool = True) -> dict[str, Any]:
    """构建并可选落盘 .noodle/mise.json 运行态快照（mise en place）。"""
    root_path = Path(root)
    cfg = load_config(root_path)
    backlog_items = load_backlog(root_path).get("items", [])
    orders = load_orders(root_path).get("orders", [])

    by_priority: dict[str, int] = {}
    ready = 0
    scheduled = 0
    done = 0
    for item in backlog_items:
        st = item.get("status", "ready")
        if st == "ready":
            ready += 1
        elif st == "scheduled":
            scheduled += 1
        elif st == "done":
            done += 1
        if st in ACTIVE_BACKLOG_STATUSES:
            pr = str(item.get("priority", "normal"))
            by_priority[pr] = by_priority.get(pr, 0) + 1

    active_orders = [
        {
            "id": o.get("id"),
            "title": o.get("title"),
            "skill": o.get("skill"),
            "status": o.get("status"),
            "risk_tier": o.get("risk_tier"),
            "owner_paths": o.get("owner_paths", []),
        }
        for o in orders
        if o.get("status") in ACTIVE_ORDER_STATUSES
    ]

    mise: dict[str, Any] = {
        "schemaVersion": 1,
        "generatedAt": _now_iso(),
        "trustMode": cfg.get("trustMode", "supervised"),
        "scheduledSkills": discover_scheduled_skills(root_path),
        "backlogSummary": {
            "total": len(backlog_items),
            "ready": ready,
            "scheduled": scheduled,
            "done": done,
            "byPriority": by_priority,
        },
        "activeOrders": active_orders,
        "rsiScorecard": rsi_engine.scorecard(root_path),
    }
    if write:
        path = _noodle_dir(root_path) / "mise.json"
        path.write_text(json.dumps(mise, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return mise


def add_backlog(
    root: Path,
    title: str,
    skill: str,
    priority: str = "normal",
    risk_tier: str = "fast",
    owner_paths: list[str] | None = None,
    verify_cmd: str = "",
    source: str = "human",
    dedupe_key: str = "",
) -> dict[str, Any]:
    """向 .noodle/backlog.json 添加任务；若存在活跃同 dedupe_key 任务则幂等返回原项。"""
    root_path = Path(root)
    data = load_backlog(root_path)
    items: list[dict[str, Any]] = data["items"]

    if dedupe_key:
        for existing in items:
            if (
                existing.get("dedupe_key") == dedupe_key
                and existing.get("status") in ACTIVE_BACKLOG_STATUSES
            ):
                _log("noodle.backlog", action="dedupe", id=existing.get("id"), dedupe_key=dedupe_key)
                return existing

    now_iso = _now_iso()
    item: dict[str, Any] = {
        "id": f"bl-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:4]}",
        "title": title,
        "skill": skill,
        "priority": priority,
        "risk_tier": risk_tier,
        "owner_paths": list(owner_paths) if owner_paths else [],
        "verify_cmd": verify_cmd,
        "source": source,
        "dedupe_key": dedupe_key,
        "status": "ready",
        "createdAt": now_iso,
        "updatedAt": now_iso,
    }
    items.append(item)
    _save_backlog(root_path, data)
    _log("noodle.backlog", action="add", id=item["id"], skill=skill, priority=priority)
    return item


def schedule_orders(root: Path, max_orders: int = 3) -> dict[str, Any]:
    """按优先级调度 ready backlog，拦截与活跃/同批订单 owner_paths 重叠的任务。"""
    root_path = Path(root)
    backlog_data = load_backlog(root_path)
    orders_data = load_orders(root_path)

    orders: list[dict[str, Any]] = orders_data["orders"]
    active_orders = [o for o in orders if o.get("status") in ACTIVE_ORDER_STATUSES]
    occupied_paths: list[str] = []
    for o in active_orders:
        occupied_paths.extend(o.get("owner_paths") or [])

    capacity = max(0, max_orders - len(active_orders))
    ready_items = [it for it in backlog_data["items"] if it.get("status") == "ready"]
    ready_items.sort(key=lambda it: (PRIORITY_RANK.get(str(it.get("priority", "normal")), 9), str(it.get("createdAt", ""))))

    scheduled: list[dict[str, Any]] = []
    deferred: list[dict[str, Any]] = []
    now_iso = _now_iso()

    for item in ready_items:
        item_paths = list(item.get("owner_paths") or [])
        if len(scheduled) >= capacity:
            deferred.append({"id": item["id"], "title": item["title"], "reason": "max_orders capacity reached"})
            continue
        if _paths_overlap(item_paths, occupied_paths):
            deferred.append({"id": item["id"], "title": item["title"], "reason": "owner_paths overlap"})
            continue

        order: dict[str, Any] = {
            "id": f"ord-{datetime.now().strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:4]}",
            "backlog_id": item["id"],
            "title": item["title"],
            "skill": item["skill"],
            "priority": item.get("priority", "normal"),
            "risk_tier": item.get("risk_tier", "fast"),
            "owner_paths": item_paths,
            "verify_cmd": item.get("verify_cmd", ""),
            "status": "pending",
            "dispatch_mode": None,
            "worktree": None,
            "branch": None,
            "proof": None,
            "createdAt": now_iso,
            "updatedAt": now_iso,
        }
        orders.append(order)
        scheduled.append(order)
        occupied_paths.extend(item_paths)
        item["status"] = "scheduled"
        item["updatedAt"] = now_iso

    if scheduled:
        _save_backlog(root_path, backlog_data)
        _save_orders(root_path, orders_data)

    active_count = len(active_orders) + len(scheduled)
    _log("noodle.schedule", scheduled=len(scheduled), deferred=len(deferred), active_count=active_count)
    return {
        "scheduled": scheduled,
        "deferred": deferred,
        "active_count": active_count,
    }


def _find_order(orders_data: dict[str, Any], order_id: str) -> dict[str, Any]:
    for order in orders_data["orders"]:
        if order.get("id") == order_id:
            return order
    raise KeyError(f"Order not found: {order_id}")


def _repo_has_commit(repo_path: Path) -> bool:
    """检查目标目录是否为至少有 1 个提交的 Git 仓库，避免 0-commit 仓库建 worktree 崩溃。"""
    try:
        proc = subprocess.run(
            ["git", "-C", str(repo_path), "rev-parse", "--verify", "HEAD"],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=15,
        )
        return proc.returncode == 0
    except (FileNotFoundError, OSError, subprocess.TimeoutExpired):
        return False


def dispatch_order(
    root: Path,
    order_id: str,
    repo_path: Path | None = None,
    use_worktree: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """派发订单；仅当显式要求 worktree、非 dry_run 且目标 Git 仓库有提交时创建隔离分支。"""
    root_path = Path(root)
    orders_data = load_orders(root_path)
    order = _find_order(orders_data, order_id)

    mode = "dry-run" if dry_run else "local"
    worktree_note = ""
    if use_worktree and not dry_run:
        if repo_path is None:
            worktree_note = "no repo_path provided; fell back to local mode"
        elif not _repo_has_commit(Path(repo_path)):
            worktree_note = "repo missing or has 0 commits; fell back to local mode"
        else:
            wt_dir = _noodle_dir(root_path) / "worktrees" / order_id
            branch = f"noodle/{order_id}"
            wt_dir.parent.mkdir(parents=True, exist_ok=True)
            proc = subprocess.run(
                ["git", "-C", str(repo_path), "worktree", "add", "-b", branch, str(wt_dir)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=30,
            )
            if proc.returncode == 0:
                mode = "worktree"
                order["worktree"] = str(wt_dir)
                order["branch"] = branch
            else:
                err = (proc.stderr or proc.stdout).strip()[:200]
                worktree_note = f"git worktree failed ({err}); fell back to local mode"

    order["status"] = "dispatched"
    order["dispatch_mode"] = mode
    if worktree_note:
        order["worktree_note"] = worktree_note
    order["updatedAt"] = _now_iso()
    _save_orders(root_path, orders_data)
    _log("noodle.dispatch", order_id=order_id, mode=mode)
    return order


def verify_order(
    root: Path,
    order_id: str,
    verify_cmd: str | None = None,
    cwd: Path | None = None,
) -> dict[str, Any]:
    """执行验证命令并落盘 Proof of Work；失败时自动拒绝并触发 rsi_engine.reflect。"""
    ensure_legacy_on_path()
    from lib.output_guard import guard_output

    root_path = Path(root)
    orders_data = load_orders(root_path)
    order = _find_order(orders_data, order_id)

    cmd = (verify_cmd or order.get("verify_cmd") or "").strip()
    if not cmd:
        raise ValueError(f"No verify_cmd configured for order {order_id}")

    run_cwd = Path(cwd) if cwd is not None else root_path
    proc = subprocess.run(
        cmd,
        shell=True,
        cwd=str(run_cwd),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=300,
    )
    combined = proc.stdout or ""
    if proc.stderr:
        combined = f"{combined}\n--- stderr ---\n{proc.stderr}" if combined else proc.stderr

    guarded = guard_output(combined, prefix=f"order_{order_id}")
    now_iso = _now_iso()
    proof: dict[str, Any] = {
        "command": cmd,
        "returncode": proc.returncode,
        "cwd": str(run_cwd),
        "verifiedAt": now_iso,
        "output_preview": guarded["text"],
        "spilled": guarded["spilled"],
        "spillPath": guarded["spillPath"],
    }

    if proc.returncode == 0:
        order["status"] = "verified"
    else:
        order["status"] = "rejected"
        # 验证失败自动沉淀纠错记录，形成执行->失败->反刍晋升闭环。
        refl = rsi_engine.reflect(
            root_path,
            title=f"Order verify failed: {order['title']}",
            symptom=f"命令退出码 {proc.returncode}: {cmd}",
            lesson="派发前核对依赖与输入契约，根据 Proof of Work 定位根因后再重跑。",
            category="brain-pattern",
            pattern_key=f"order-verify-{order['skill']}",
            evidence=f"order_id={order_id}, rc={proc.returncode}",
        )
        proof["reflection"] = refl

    order["proof"] = proof
    order["updatedAt"] = now_iso
    _save_orders(root_path, orders_data)
    _log("noodle.verify", order_id=order_id, status=order["status"], rc=proc.returncode)
    return order


def merge_order(
    root: Path,
    order_id: str,
    approved_by: str | None = None,
    trust_mode: str | None = None,
) -> dict[str, Any]:
    """按 trustMode 门禁合并订单；拦截时不抛未捕获异常，返回结构化原因。"""
    root_path = Path(root)
    orders_data = load_orders(root_path)
    order = _find_order(orders_data, order_id)

    cfg = load_config(root_path)
    mode = (trust_mode or cfg.get("trustMode", "supervised")).strip().lower()
    current_status = str(order.get("status", ""))

    # 信任门禁：manual 永不自动合入；supervised 必须有审批人；auto 禁止 strict 高风险自动合入。
    def _block(reason: str) -> dict[str, Any]:
        _log("noodle.merge", order_id=order_id, merged=False, trust_mode=mode, reason=reason)
        return {
            "order_id": order_id,
            "status": current_status,
            "merged": False,
            "trust_mode": mode,
            "reason": reason,
        }

    if mode == "manual":
        return _block("manual trustMode forbids automated merge")
    if mode not in {"supervised", "auto"}:
        return _block(f"unknown trustMode: {mode}")
    if current_status != "verified":
        return _block(f"order status is '{current_status}', expected 'verified'")
    if mode == "supervised" and (not approved_by or not approved_by.strip()):
        return _block("supervised trustMode requires non-empty approved_by")
    if mode == "auto" and str(order.get("risk_tier", "")).lower() == "strict":
        return _block("auto trustMode blocks strict risk_tier orders without manual sign-off")

    now_iso = _now_iso()
    approver = approved_by.strip() if approved_by and approved_by.strip() else "auto-policy"
    order["status"] = "merged"
    order["mergedAt"] = now_iso
    order["approved_by"] = approver
    order["updatedAt"] = now_iso
    _save_orders(root_path, orders_data)

    backlog_id = order.get("backlog_id")
    if backlog_id:
        backlog_data = load_backlog(root_path)
        for item in backlog_data["items"]:
            if item.get("id") == backlog_id:
                item["status"] = "done"
                item["updatedAt"] = now_iso
                _save_backlog(root_path, backlog_data)
                break

    _log("noodle.merge", order_id=order_id, merged=True, trust_mode=mode, approved_by=approver)
    return {
        "order_id": order_id,
        "status": "merged",
        "merged": True,
        "trust_mode": mode,
        "reason": "merged",
    }
