#!/usr/bin/env python3
"""Unified CLI entrypoint for pstack-os."""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

# 支持从任意工作目录直接执行 `python "$PSTACK_OS_HOME/runtime/pstack_cli.py"`
_PSTACK_ROOT = Path(__file__).resolve().parents[1]
if str(_PSTACK_ROOT) not in sys.path:
    sys.path.insert(0, str(_PSTACK_ROOT))

from runtime import business_bridge, gatekeeper, noodle_engine, rsi_engine
from runtime.paths import PSTACK_ROOT

# 确定性路由表（顺序即优先级）：incident 优先止血，orchestrate 先于 bug 避免多阶段修复被单点吞并。
ROUTE_RULES: list[dict[str, Any]] = [
    {
        "playbook": "incident",
        "pattern": re.compile(
            r"线上|成功率下降|回调突刺|波动|突刺|告警|故障|雪崩|止血|回滚|incident",
            re.IGNORECASE,
        ),
        "principles": ["evidence-before-claims", "stop-bleeding-first", "freshness-check"],
        "skills": ["domain-ops-bridge", "domain-ops-bridge", "domain-ops-bridge", "domain-ops-bridge"],
        "risk_tier": "strict",
        "reason": "命中线上事故/指标异常信号，走 incident 止血与根因取证剧本",
    },
    {
        "playbook": "orchestrate",
        "pattern": re.compile(
            r"多阶段|编排|orchestrate|swarm|并行|workflow|分片",
            re.IGNORECASE,
        ),
        "principles": ["isolate-owner-paths", "verify-before-merge"],
        "skills": ["noodle-orchestrate", "principle-encode-in-structure"],
        "risk_tier": "standard",
        "reason": "命中多阶段并行编排信号，走 orchestrate 分片协作剧本",
    },
    {
        "playbook": "bug",
        "pattern": re.compile(
            r"\bbug\b|报错|异常|exception|error|crash|失败|修复|空指针|\bnpe\b",
            re.IGNORECASE,
        ),
        "principles": ["reproduce-first", "root-cause-before-fix", "encode-in-structure"],
        "skills": ["systematic-debugging", "rsi-reflect"],
        "risk_tier": "standard",
        "reason": "命中缺陷/报错修复信号，走 bug 复现与根因修复剧本",
    },
    {
        "playbook": "perf",
        "pattern": re.compile(
            r"慢|耗时|\bperf\b|性能|超时|timeout|\bgc\b|\brt\b|吞吐|卡顿|latency|内存泄漏",
            re.IGNORECASE,
        ),
        "principles": ["measure-before-optimize", "baseline-and-delta"],
        "skills": ["systematic-debugging", "domain-ops-bridge"],
        "risk_tier": "standard",
        "reason": "命中性能/耗时信号，走 perf 基准测量与瓶颈定位剧本",
    },
    {
        "playbook": "refactor",
        "pattern": re.compile(
            r"重构|refactor|拆分|解耦|清理|迁移",
            re.IGNORECASE,
        ),
        "principles": ["preserve-behavior", "small-reversible-steps"],
        "skills": ["principle-encode-in-structure"],
        "risk_tier": "standard",
        "reason": "命中重构信号，走 refactor 行为等价与小步验证剧本",
    },
    {
        "playbook": "feature",
        "pattern": re.compile(
            r"新功能|实现|新增|开发|feature|添加|支持",
            re.IGNORECASE,
        ),
        "principles": ["contract-first", "test-with-change"],
        "skills": ["poteto-mode"],
        "risk_tier": "standard",
        "reason": "命中新功能开发信号，走 feature 契约设计与测试闭环剧本",
    },
    {
        "playbook": "investigation",
        "pattern": re.compile(
            r"为什么|排查逻辑|调研|怎么|原理|链路|分析|查证|investigate|understand",
            re.IGNORECASE,
        ),
        "principles": ["evidence-before-claims", "read-only-until-confirmed"],
        "skills": ["project-analysis", "domain-ops-bridge"],
        "risk_tier": "fast",
        "reason": "命中只读调查/原理分析信号，走 investigation 取证剧本",
    },
    {
        "playbook": "shipping",
        "pattern": re.compile(
            r"交付|合并|\bpr\b|发布|上线|shipping|release|merge",
            re.IGNORECASE,
        ),
        "principles": ["proof-of-work", "rollback-ready"],
        "skills": ["gatekeeper-audit"],
        "risk_tier": "strict",
        "reason": "命中交付/合并发布信号，走 shipping 门禁校验与回滚预案剧本",
    },
]


def _configure_stdio_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        except Exception:
            pass


def route_task(task: str) -> dict[str, Any]:
    text = task.strip()
    for rule in ROUTE_RULES:
        if rule["pattern"].search(text):
            return {
                "task": text,
                "playbook": rule["playbook"],
                "principles": list(rule["principles"]),
                "skills": list(rule["skills"]),
                "risk_tier": rule["risk_tier"],
                "reason": rule["reason"],
            }
    return {
        "task": text,
        "playbook": "figure-it-out",
        "principles": ["clarify-before-acting", "evidence-before-claims"],
        "skills": ["poteto-mode"],
        "risk_tier": "fast",
        "reason": "未命中明确领域关键词，兜底走 figure-it-out 通用澄清剧本",
    }


def _emit(data: Any, as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(data, ensure_ascii=False, indent=2))
        return
    if isinstance(data, str):
        print(data)
    else:
        print(json.dumps(data, ensure_ascii=False, indent=2))


def _print_audit_text(result: dict[str, Any]) -> None:
    for idx, chk in enumerate(result["checks"], start=1):
        status = "PASS" if chk["passed"] else "FAIL"
        print(f"[{idx}/{len(result['checks'])}] {chk['name']}: {status} ({chk['details']})")
        for issue in chk["issues"]:
            print(f"      - {issue}")
    sb = result["scoreboard"]
    print(
        f"SCOREBOARD: AGENTS={sb['agentsBytes']}/{sb['agentsMaxBytes']}B | "
        f"SkillFM={sb['skillFrontmatterBytes']}/{sb['skillFrontmatterMaxBytes']}B | "
        f"Vault={sb['vaultOk']}/{sb['vaultTotal']} OK | "
        f"RSI={sb['rsiHealth']} ({sb['codeEnforcedRatePct']}%) | "
        f"Checks={sb['checksPassed']}/{sb['checksTotal']}"
    )


def _run_hook(script_name: str, extra_args: list[str]) -> int:
    script = PSTACK_ROOT / "hooks" / script_name
    if not script.is_file():
        print(f"[cli.hook] missing hook script: {script}", file=sys.stderr)
        return 1
    proc = subprocess.run([sys.executable, str(script), *extra_args], cwd=str(PSTACK_ROOT))
    return proc.returncode


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="pstack_cli", description="pstack-os unified runtime CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    # audit
    p_audit = sub.add_parser("audit", help="Run structural gatekeeper audit")
    p_audit.add_argument("--root", default=str(PSTACK_ROOT))
    p_audit.add_argument("--json", action="store_true", dest="as_json")

    # route
    p_route = sub.add_parser("route", help="Deterministic /poteto-mode task router")
    p_route.add_argument("--task", required=True)
    p_route.add_argument("--json", action="store_true", dest="as_json")

    # rsi
    p_rsi = sub.add_parser("rsi", help="RSI reflect/ruminate/meditate/promote/scorecard")
    rsi_sub = p_rsi.add_subparsers(dest="rsi_cmd", required=True)

    pr_ref = rsi_sub.add_parser("reflect")
    pr_ref.add_argument("--root", default=str(PSTACK_ROOT))
    pr_ref.add_argument("--title", required=True)
    pr_ref.add_argument("--symptom", required=True)
    pr_ref.add_argument("--lesson", required=True)
    pr_ref.add_argument("--category", required=True, choices=sorted(rsi_engine.VALID_CATEGORIES))
    pr_ref.add_argument("--pattern-key", default="")
    pr_ref.add_argument("--evidence", default="")
    pr_ref.add_argument("--verified-commit", default="")

    pr_rum = rsi_sub.add_parser("ruminate")
    pr_rum.add_argument("--root", default=str(PSTACK_ROOT))
    pr_rum.add_argument("--transcript", action="append", default=[])
    pr_rum.add_argument("--repo", default="")
    pr_rum.add_argument("--days", type=int, default=14)
    pr_rum.add_argument("--write-backlog", action="store_true")

    pr_med = rsi_sub.add_parser("meditate")
    pr_med.add_argument("--root", default=str(PSTACK_ROOT))
    pr_med.add_argument("--stale-days", type=int, default=30)
    pr_med.add_argument("--apply-prune", action="store_true")

    pr_pro = rsi_sub.add_parser("promote")
    pr_pro.add_argument("--root", default=str(PSTACK_ROOT))
    pr_pro.add_argument("--pattern-key", required=True)
    pr_pro.add_argument("--target-category", required=True, choices=sorted(rsi_engine.CODE_CATEGORIES))
    pr_pro.add_argument("--artifact", required=True)

    pr_sc = rsi_sub.add_parser("scorecard")
    pr_sc.add_argument("--root", default=str(PSTACK_ROOT))

    # noodle
    p_noodle = sub.add_parser("noodle", help="Autonomous scheduling & order lifecycle")
    nd_sub = p_noodle.add_subparsers(dest="noodle_cmd", required=True)

    pn_mise = nd_sub.add_parser("mise")
    pn_mise.add_argument("--root", default=str(PSTACK_ROOT))
    pn_mise.add_argument("--no-write", action="store_true")

    pn_add = nd_sub.add_parser("backlog-add")
    pn_add.add_argument("--root", default=str(PSTACK_ROOT))
    pn_add.add_argument("--title", required=True)
    pn_add.add_argument("--skill", required=True)
    pn_add.add_argument("--priority", default="normal", choices=["critical", "high", "normal", "low"])
    pn_add.add_argument("--risk-tier", default="fast", choices=["fast", "standard", "strict"])
    pn_add.add_argument("--owner-path", action="append", default=[])
    pn_add.add_argument("--verify-cmd", default="")
    pn_add.add_argument("--source", default="human")
    pn_add.add_argument("--dedupe-key", default="")

    pn_sch = nd_sub.add_parser("schedule")
    pn_sch.add_argument("--root", default=str(PSTACK_ROOT))
    pn_sch.add_argument("--max-orders", type=int, default=3)

    pn_disp = nd_sub.add_parser("dispatch")
    pn_disp.add_argument("--root", default=str(PSTACK_ROOT))
    pn_disp.add_argument("--order-id", required=True)
    pn_disp.add_argument("--repo", default="")
    pn_disp.add_argument("--use-worktree", action="store_true")
    pn_disp.add_argument("--dry-run", action="store_true")

    pn_ver = nd_sub.add_parser("verify")
    pn_ver.add_argument("--root", default=str(PSTACK_ROOT))
    pn_ver.add_argument("--order-id", required=True)
    pn_ver.add_argument("--verify-cmd", default="")
    pn_ver.add_argument("--cwd", default="")

    pn_mrg = nd_sub.add_parser("merge")
    pn_mrg.add_argument("--root", default=str(PSTACK_ROOT))
    pn_mrg.add_argument("--order-id", required=True)
    pn_mrg.add_argument("--approved-by", default="")
    pn_mrg.add_argument("--trust-mode", default="")

    # bridge
    p_bridge = sub.add_parser("bridge", help="Bridge to repository business scripts")
    br_sub = p_bridge.add_subparsers(dest="bridge_cmd", required=True)

    br_sub.add_parser("list")
    pb_st = br_sub.add_parser("status")
    pb_st.add_argument("--root", default=str(PSTACK_ROOT))

    pb_run = br_sub.add_parser("run")
    pb_run.add_argument("tool")
    pb_run.add_argument("--dry-run", action="store_true")
    pb_run.add_argument("extra_args", nargs=argparse.REMAINDER)

    # hook
    p_hook = sub.add_parser("hook", help="Invoke lifecycle hook scripts")
    p_hook.add_argument("hook_name", choices=["pre-commit", "session-start", "post-task"])
    p_hook.add_argument("extra_args", nargs=argparse.REMAINDER)

    return parser


def main(argv: list[str] | None = None) -> int:
    _configure_stdio_utf8()
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "audit":
        res = gatekeeper.run_audit(Path(args.root))
        if args.as_json:
            _emit(res, as_json=True)
        else:
            _print_audit_text(res)
        return 0 if res["passed"] else 1

    if args.command == "route":
        res = route_task(args.task)
        if args.as_json:
            _emit(res, as_json=True)
        else:
            print(
                f"playbook={res['playbook']} | risk_tier={res['risk_tier']} | "
                f"skills={','.join(res['skills'])}\nreason={res['reason']}"
            )
        return 0

    if args.command == "rsi":
        root = Path(args.root)
        if args.rsi_cmd == "reflect":
            res = rsi_engine.reflect(
                root,
                title=args.title,
                symptom=args.symptom,
                lesson=args.lesson,
                category=args.category,
                pattern_key=args.pattern_key,
                evidence=args.evidence,
                verified_commit=args.verified_commit,
            )
            _emit(res, as_json=True)
            return 0
        if args.rsi_cmd == "ruminate":
            t_paths = [Path(p) for p in args.transcript] if args.transcript else None
            repo = Path(args.repo) if args.repo else None
            res = rsi_engine.ruminate(
                root,
                transcript_paths=t_paths,
                repo_path=repo,
                days=args.days,
                write_backlog=args.write_backlog,
            )
            _emit(res, as_json=True)
            return 0
        if args.rsi_cmd == "meditate":
            res = rsi_engine.meditate(root, stale_days=args.stale_days, apply_prune=args.apply_prune)
            _emit(res, as_json=True)
            return 0 if res["passed"] else 1
        if args.rsi_cmd == "promote":
            res = rsi_engine.promote(
                root,
                pattern_key=args.pattern_key,
                target_category=args.target_category,
                artifact_path=args.artifact,
            )
            _emit(res, as_json=True)
            return 0
        if args.rsi_cmd == "scorecard":
            _emit(rsi_engine.scorecard(root), as_json=True)
            return 0

    if args.command == "noodle":
        root = Path(args.root)
        if args.noodle_cmd == "mise":
            _emit(noodle_engine.build_mise(root, write=not args.no_write), as_json=True)
            return 0
        if args.noodle_cmd == "backlog-add":
            res = noodle_engine.add_backlog(
                root,
                title=args.title,
                skill=args.skill,
                priority=args.priority,
                risk_tier=args.risk_tier,
                owner_paths=args.owner_path,
                verify_cmd=args.verify_cmd,
                source=args.source,
                dedupe_key=args.dedupe_key,
            )
            _emit(res, as_json=True)
            return 0
        if args.noodle_cmd == "schedule":
            _emit(noodle_engine.schedule_orders(root, max_orders=args.max_orders), as_json=True)
            return 0
        if args.noodle_cmd == "dispatch":
            repo = Path(args.repo) if args.repo else None
            res = noodle_engine.dispatch_order(
                root,
                order_id=args.order_id,
                repo_path=repo,
                use_worktree=args.use_worktree,
                dry_run=args.dry_run,
            )
            _emit(res, as_json=True)
            return 0
        if args.noodle_cmd == "verify":
            cwd = Path(args.cwd) if args.cwd else None
            res = noodle_engine.verify_order(
                root,
                order_id=args.order_id,
                verify_cmd=args.verify_cmd or None,
                cwd=cwd,
            )
            _emit(res, as_json=True)
            return 0 if res["status"] == "verified" else 1
        if args.noodle_cmd == "merge":
            res = noodle_engine.merge_order(
                root,
                order_id=args.order_id,
                approved_by=args.approved_by or None,
                trust_mode=args.trust_mode or None,
            )
            _emit(res, as_json=True)
            return 0 if res["merged"] else 1

    if args.command == "bridge":
        if args.bridge_cmd == "list":
            _emit(business_bridge.list_tools(), as_json=True)
            return 0
        if args.bridge_cmd == "status":
            _emit(business_bridge.vault_status(Path(args.root)), as_json=True)
            return 0
        if args.bridge_cmd == "run":
            extra = list(args.extra_args)
            if extra and extra[0] == "--":
                extra = extra[1:]
            res = business_bridge.run_tool(args.tool, extra_args=extra, dry_run=args.dry_run)
            _emit(res, as_json=True)
            return res["returncode"]

    if args.command == "hook":
        mapping = {
            "pre-commit": "pre_commit_guard.py",
            "session-start": "session_start.py",
            "post-task": "post_task_reflect.py",
        }
        extra = list(args.extra_args)
        if extra and extra[0] == "--":
            extra = extra[1:]
        return _run_hook(mapping[args.hook_name], extra)

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
