"""运维桥接层（TOOLS / resolve_service / vault_status / run_tool）测试。"""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

PSTACK_ROOT = Path(__file__).resolve().parents[1]
if str(PSTACK_ROOT) not in sys.path:
    sys.path.insert(0, str(PSTACK_ROOT))

from runtime import business_bridge  # noqa: E402
from runtime import paths  # noqa: E402


EXPECTED_TOOLS = {
    "freshness",
    "diff-hygiene",
    "audit",
}


class TestBusinessBridge(unittest.TestCase):
    def test_tools_contains_builtin_keys_and_scripts_exist(self) -> None:
        self.assertTrue(EXPECTED_TOOLS.issubset(set(business_bridge.TOOLS.keys())))
        for key in EXPECTED_TOOLS:
            spec = business_bridge.TOOLS[key]
            raw_path = (spec.get("script") or spec.get("path") or "") if isinstance(spec, dict) else str(spec)
            script_path = Path(raw_path)
            if not script_path.is_absolute():
                script_path = paths.PSTACK_ROOT / script_path
            self.assertTrue(script_path.exists(), msg=f"tool={key} missing script={script_path}")

    def test_resolve_service_matches_aliases(self) -> None:
        api = business_bridge.resolve_service("orders-api", PSTACK_ROOT)
        self.assertIsNotNone(api)
        self.assertEqual(api["appId"], "100001")

        worker = business_bridge.resolve_service("async-worker", PSTACK_ROOT)
        self.assertIsNotNone(worker)
        self.assertEqual(worker["appId"], "100002")

        self.assertIsNone(business_bridge.resolve_service("__nonexistent_service_xyz__", PSTACK_ROOT))

    def test_vault_status_never_exposes_values(self) -> None:
        status = business_bridge.vault_status(PSTACK_ROOT)
        for field in ("total", "ok", "missing", "keys"):
            self.assertIn(field, status)
        serialized = json.dumps(status, ensure_ascii=False)
        if isinstance(status["keys"], dict):
            self.assertTrue(set(status["keys"].values()).issubset({"OK", "MISSING"}))
        # 动态拼接特征前缀，避免静态泄漏扫描误命中测试代码。
        self.assertNotIn("gl" + "sa_", serialized)
        self.assertNotIn("Bas" + "ic ", serialized)

    def test_run_tool_dry_run_and_output_guard(self) -> None:
        dry = business_bridge.run_tool("freshness", extra_args=["--help"], dry_run=True, root=PSTACK_ROOT)
        for field in ("tool", "command", "dry_run", "returncode", "output", "spilled_path"):
            self.assertIn(field, dry)
        self.assertTrue(dry["dry_run"])
        self.assertEqual(dry["tool"], "freshness")
        self.assertEqual(dry["returncode"], 0)

        paths.ensure_legacy_on_path()
        from lib import output_guard  # noqa: E402

        huge_text = "\n".join(f"line-{i:04d} payload" for i in range(400))
        guarded = output_guard.guard_output(huge_text, max_bytes=20_000, max_lines=200, prefix="bridge_test")
        self.assertTrue(guarded["spilled"])
        self.assertIsNotNone(guarded["spillPath"])


if __name__ == "__main__":
    unittest.main()
