"""pstack-os 确定性评估运行器：执行 evals/scenarios.json 并输出 X/Y passed。"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

PSTACK_ROOT = Path(__file__).resolve().parents[1]
if str(PSTACK_ROOT) not in sys.path:
    sys.path.insert(0, str(PSTACK_ROOT))

from runtime import business_bridge, gatekeeper, noodle_engine, paths, rsi_engine  # noqa: E402


def _init_temp_workspace(root: Path, trust_mode: str = "supervised") -> None:
    (root / "brain" / "sessions").mkdir(parents=True, exist_ok=True)
    (root / "evals").mkdir(parents=True, exist_ok=True)
    (root / ".noodle").mkdir(parents=True, exist_ok=True)
    (root / "brain" / "index.md").write_text(
        "# Brain\n\n<!-- AUTO-SESSIONS:START -->\n<!-- AUTO-SESSIONS:END -->\n",
        encoding="utf-8",
    )
    (root / ".noodle" / "backlog.json").write_text(
        json.dumps({"schemaVersion": 1, "items": []}, ensure_ascii=False),
        encoding="utf-8",
    )
    (root / ".noodle" / "orders.json").write_text(
        json.dumps({"schemaVersion": 1, "orders": []}, ensure_ascii=False),
        encoding="utf-8",
    )
    (root / "pstack.config.json").write_text(
        json.dumps(
            {
                "schemaVersion": 1,
                "trustMode": trust_mode,
                "noodle": {"maxConcurrentOrders": 3},
                "rsi": {"staleDays": 30, "repeatThreshold": 2, "targetCodeEnforcedPct": 80},
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


def _run_route(scenario: dict) -> tuple[bool, str]:
    cli = PSTACK_ROOT / "runtime" / "pstack_cli.py"
    proc = subprocess.run(
        [sys.executable, str(cli), "route", "--task", scenario["task"], "--json"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        return False, f"cli exit={proc.returncode} stderr={proc.stderr.strip()}"
    data = json.loads(proc.stdout)
    actual = data.get("playbook")
    expected = scenario["expectPlaybook"]
    ok = actual == expected
    return ok, f"playbook={actual} expect={expected}"


def _run_rsi_loop() -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        _init_temp_workspace(root)
        rsi_engine.reflect(root, "重复错误1", "症状1", "教训1", "prose", pattern_key="dup-pat")
        rsi_engine.reflect(root, "重复错误2", "症状2", "教训2", "brain-pattern", pattern_key="dup-pat")
        rum = rsi_engine.ruminate(root, write_backlog=True)
        if len(rum["unpromoted_repeats"]) != 1 or len(rum["queued_backlog_ids"]) != 1:
            return False, f"ruminate unexpected={rum}"
        try:
            rsi_engine.promote(root, "dup-pat", "prose", "x.md")
            return False, "promote should reject non-code category"
        except ValueError:
            pass
        rsi_engine.promote(root, "dup-pat", "eval", "evals/scenarios.json")
        backlog = json.loads((root / ".noodle" / "backlog.json").read_text(encoding="utf-8"))
        done = all(item["status"] == "done" for item in backlog["items"])
        sc = rsi_engine.scorecard(root)
        ok = done and sc["code_enforced_rate_pct"] == 100.0
        return ok, f"done={done} rate={sc['code_enforced_rate_pct']}"


def _run_noodle_trust_gates() -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        _init_temp_workspace(root)
        py = sys.executable
        noodle_engine.add_backlog(
            root, "普通", "feature", risk_tier="fast", owner_paths=["a/"],
            verify_cmd=f'"{py}" -c "print(1)"',
        )
        noodle_engine.add_backlog(
            root, "严格", "shipping", risk_tier="strict", owner_paths=["b/"],
            verify_cmd=f'"{py}" -c "print(1)"',
        )
        sched = noodle_engine.schedule_orders(root, max_orders=2)
        fast_id, strict_id = sched["scheduled"][0]["id"], sched["scheduled"][1]["id"]
        for oid in (fast_id, strict_id):
            noodle_engine.dispatch_order(root, oid, dry_run=True)
            noodle_engine.verify_order(root, oid, cwd=root)
        c1 = not noodle_engine.merge_order(root, fast_id, approved_by="u", trust_mode="manual")["merged"]
        c2 = not noodle_engine.merge_order(root, fast_id, approved_by=None, trust_mode="supervised")["merged"]
        c3 = not noodle_engine.merge_order(root, strict_id, trust_mode="auto")["merged"]
        c4 = noodle_engine.merge_order(root, fast_id, trust_mode="auto")["merged"]
        c5 = noodle_engine.merge_order(root, strict_id, approved_by="u", trust_mode="supervised")["merged"]
        ok = all((c1, c2, c3, c4, c5))
        return ok, f"gates={(c1, c2, c3, c4, c5)}"


def _run_noodle_owner_overlap() -> tuple[bool, str]:
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        _init_temp_workspace(root)
        noodle_engine.add_backlog(root, "T1", "bug", owner_paths=["src/pay/"])
        noodle_engine.add_backlog(root, "T2", "bug", owner_paths=["src/pay/a.py"])
        noodle_engine.add_backlog(root, "T3", "bug", owner_paths=["src/order/"])
        res = noodle_engine.schedule_orders(root, max_orders=3)
        ok = len(res["scheduled"]) == 2 and len(res["deferred"]) == 1
        return ok, f"scheduled={len(res['scheduled'])} deferred={len(res['deferred'])}"


def _run_bridge_alias() -> tuple[bool, str]:
    checks = [
        ("orders-api", "100001"),
        ("example-api", "100001"),
        ("async-worker", "100002"),
    ]
    for alias, app_id in checks:
        svc = business_bridge.resolve_service(alias, PSTACK_ROOT)
        if not svc or svc.get("appId") != app_id:
            return False, f"alias={alias} got={svc}"
    return True, "3/3 aliases resolved"


def _run_bridge_tools_vault() -> tuple[bool, str]:
    required = {"freshness", "diff-hygiene", "audit"}
    missing_tools = sorted(required - set(business_bridge.TOOLS.keys()))
    if missing_tools:
        return False, f"missing tools={missing_tools}"
    for name in required:
        spec = business_bridge.TOOLS[name]
        raw = (spec.get("script") or spec.get("path")) if isinstance(spec, dict) else str(spec)
        p = Path(raw)
        if not p.is_absolute():
            p = paths.PSTACK_ROOT / p
        if not p.exists():
            return False, f"script not found for {name}: {p}"
    vs = business_bridge.vault_status(PSTACK_ROOT)
    serialized = json.dumps(vs, ensure_ascii=False)
    # 动态拼接敏感特征前缀，避免静态泄漏扫描误命中源码。
    if ("gl" + "sa_") in serialized or ("Bas" + "ic ") in serialized:
        return False, "secret token leaked in vault_status"
    return True, f"tools={len(required)} vault_ok={vs['ok']}/{vs['total']}"


def _run_gatekeeper_audit() -> tuple[bool, str]:
    report = gatekeeper.run_audit(PSTACK_ROOT)
    if report["passed"]:
        return True, f"checks={len(report['checks'])}"
    failed = [c["name"] for c in report["checks"] if not c["passed"]]
    return False, f"failed={failed}"


def run_scenario(scenario: dict) -> tuple[bool, str]:
    kind = scenario["kind"]
    if kind == "cli_route":
        return _run_route(scenario)
    if kind == "rsi_loop":
        return _run_rsi_loop()
    if kind == "noodle_trust_gates":
        return _run_noodle_trust_gates()
    if kind == "noodle_owner_overlap":
        return _run_noodle_owner_overlap()
    if kind == "bridge_alias":
        return _run_bridge_alias()
    if kind == "bridge_tools_vault":
        return _run_bridge_tools_vault()
    if kind == "gatekeeper_audit":
        return _run_gatekeeper_audit()
    return False, f"unknown kind={kind}"


def main() -> int:
    scenarios_path = PSTACK_ROOT / "evals" / "scenarios.json"
    data = json.loads(scenarios_path.read_text(encoding="utf-8"))
    scenarios = data.get("scenarios", [])
    passed = 0
    for sc in scenarios:
        try:
            ok, detail = run_scenario(sc)
        except Exception as exc:  # noqa: BLE001
            ok, detail = False, f"exception={exc}"
        tag = "PASS" if ok else "FAIL"
        print(f"[{tag}] {sc['id']}: {detail}")
        if ok:
            passed += 1
    total = len(scenarios)
    print(f"\n{passed}/{total} passed")
    return 0 if passed == total else 1


if __name__ == "__main__":
    raise SystemExit(main())
