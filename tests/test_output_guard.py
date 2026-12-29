import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from lib.output_guard import guard_output


class OutputGuardTests(unittest.TestCase):
    def test_small_output_passes_through(self):
        res = guard_output("hello\nworld\n", max_bytes=1024, max_lines=50)
        self.assertFalse(res["spilled"])
        self.assertIsNone(res["spillPath"])
        self.assertEqual(res["text"], "hello\nworld\n")

    def test_large_output_spills_to_temp_file_with_summary(self):
        payload = "\n".join(f"line-{i}: " + ("x" * 80) for i in range(300))
        with tempfile.TemporaryDirectory() as tmp:
            res = guard_output(
                payload,
                max_bytes=5000,
                max_lines=100,
                prefix="es_test",
                preview_head=5,
                preview_tail=3,
                spill_dir=Path(tmp),
            )
            self.assertTrue(res["spilled"])
            spill_path = Path(res["spillPath"])
            self.assertTrue(spill_path.is_file())
            self.assertEqual(spill_path.read_text(encoding="utf-8"), payload)
            self.assertIn(str(spill_path), res["text"])
            self.assertIn("line-0:", res["text"])
            self.assertIn("line-299:", res["text"])
            self.assertLess(len(res["text"]), len(payload))

    def test_force_full_and_env_bypass_spilling(self):
        big = "\n".join(f"row-{i}" for i in range(500))
        res_force = guard_output(big, max_lines=10, force_full=True)
        self.assertFalse(res_force["spilled"])

        with mock.patch.dict(os.environ, {"AI_OS_FULL_OUTPUT": "1"}, clear=False):
            res_env = guard_output(big, max_lines=10)
            self.assertFalse(res_env["spilled"])


if __name__ == "__main__":
    unittest.main()
