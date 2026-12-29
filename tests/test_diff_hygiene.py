import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "check_diff_hygiene.py"


def load_module():
    spec = importlib.util.spec_from_file_location("check_diff_hygiene", SCRIPT_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class DiffHygieneTests(unittest.TestCase):
    def test_sensitive_logging_blocks_plaintext_and_allows_status(self):
        mod = load_module()
        added = {
            "src/main/java/com/demo/GrabOccupyService.java": [
                (10, '        log.info("sending request token=" + token);'),
                (11, '        log.info("[占座] serialNumber={} tokenConfigured={}", serialNumber, tokenConfigured);'),
                (12, '        // token 仅用于状态检查'),
            ]
        }
        findings = mod.check_sensitive_logging(added)
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["level"], "ERROR")
        self.assertEqual(findings[0]["line"], 10)

    def test_skill_script_requires_skill_md_sync(self):
        mod = load_module()
        warn_findings = mod.check_doc_sync(["skills/demo/scripts/run.py"])
        self.assertTrue(any(f["rule"] == "doc-sync" and f["file"] == "skills/demo/SKILL.md" for f in warn_findings))

        ok_findings = mod.check_doc_sync(["skills/demo/scripts/run.py", "skills/demo/SKILL.md"])
        self.assertEqual(ok_findings, [])

    def test_java_complex_code_flags_missing_doc_comment_and_log(self):
        mod = load_module()
        rel = "src/main/java/com/demo/GrabOccupyService.java"
        lines = [(1, "public class GrabOccupyService {"), (2, "    private final ReentrantLock lock = new ReentrantLock();")]
        for i in range(3, 33):
            lines.append((i, f"    int v{i} = {i};"))
        lines.append((33, "}"))

        report = mod.evaluate_diff([rel], {rel: lines})
        rules = {f["rule"] for f in report["findings"]}
        self.assertEqual(report["errors"], 0)
        self.assertIn("doc-sync", rules)
        self.assertIn("chinese-comment", rules)
        self.assertIn("business-logging", rules)

    def test_java_compliant_change_passes_cleanly(self):
        mod = load_module()
        rel = "src/main/java/com/demo/GrabOccupyService.java"
        lines = [
            (1, "public class GrabOccupyService {"),
            (2, "    // 仅针对当前内部单号加锁，防止重复占座"),
            (3, "    private final ReentrantLock lock = new ReentrantLock();"),
            (4, "    public void occupy(String serialNumber) {"),
            (5, "        log.info(\"[抢票占座-发起] serialNumber={}\", serialNumber);"),
            (6, "    }"),
            (7, "}"),
        ]
        report = mod.evaluate_diff([rel, "docs/ai/atlas/grab.md"], {rel: lines})
        self.assertEqual(report["errors"], 0)
        self.assertEqual(report["warnings"], 0)

    def test_end_to_end_staged_git_repo_cli(self):
        mod = load_module()
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
            svc = repo / "src" / "main" / "java" / "com" / "demo" / "OccupyService.java"
            svc.parent.mkdir(parents=True, exist_ok=True)
            svc.write_text('log.info("bad=" + secret);\n', encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repo, check=True, capture_output=True)

            proc = subprocess.run(
                ["python", str(SCRIPT_PATH), "--repo", str(repo), "--staged", "--json"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 1)
            payload = json.loads(proc.stdout)
            self.assertGreaterEqual(payload["errors"], 1)

            # Fix secret leak, add Chinese comment + structured log + doc update
            svc.write_text(
                "// 占座入口：按 serialNumber 记录排查锚点\n"
                'log.info("[抢票占座-发起] serialNumber={}", serialNumber);\n',
                encoding="utf-8",
            )
            doc = repo / "docs" / "ai" / "atlas" / "occupy.md"
            doc.parent.mkdir(parents=True, exist_ok=True)
            doc.write_text("# occupy\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repo, check=True, capture_output=True)

            proc_ok = subprocess.run(
                ["python", str(SCRIPT_PATH), "--repo", str(repo), "--staged", "--strict", "--json"],
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc_ok.returncode, 0, proc_ok.stdout + proc_ok.stderr)

    def test_temp_artifacts_block_crash_logs_and_warn_junk(self):
        mod = load_module()
        findings = mod.check_temp_artifacts([
            "hs_err_pid12345.log",
            "debug_trace.py",
            "analysis.xlsx",
            "workspace-outputs/ok.xlsx",
        ])
        by_file = {f["file"]: f["level"] for f in findings}
        self.assertEqual(by_file.get("hs_err_pid12345.log"), "ERROR")
        self.assertEqual(by_file.get("debug_trace.py"), "WARN")
        self.assertEqual(by_file.get("analysis.xlsx"), "WARN")
        self.assertNotIn("workspace-outputs/ok.xlsx", by_file)

    def test_test_weakening_flags_skip_and_deleted_asserts(self):
        mod = load_module()
        added = {"src/test/java/com/demo/GrabTest.java": [(5, "@Disabled")]}
        removed = {"src/test/java/com/demo/GrabTest.java": ["assertEquals(1, res);"]}
        findings = mod.check_test_weakening(added, removed)
        self.assertEqual(len(findings), 2)
        self.assertTrue(all(f["rule"] == "test-weakening" for f in findings))

        # Adding a new assertion without deleting must not trigger warnings.
        ok = mod.check_test_weakening(
            {"tests/test_ok.py": [(3, "self.assertEqual(1, 1)")]},
            {"tests/test_ok.py": []},
        )
        self.assertEqual(ok, [])

    def test_narrow_pr_flags_oversized_changes(self):
        mod = load_module()
        rel = "src/main/java/com/demo/BigService.java"
        big_lines = [(i, f"int v{i} = {i};") for i in range(1, 415)]
        findings = mod.check_narrow_pr([rel], {rel: big_lines})
        self.assertEqual(len(findings), 1)
        self.assertEqual(findings[0]["rule"], "narrow-pr")
        self.assertEqual(findings[0]["level"], "WARN")

        small_findings = mod.check_narrow_pr([rel], {rel: big_lines[:20]})
        self.assertEqual(small_findings, [])

    def test_string_literal_fixtures_do_not_false_positive(self):
        mod = load_module()
        # Fixture strings containing log.info or @Disabled must not trigger errors/warnings.
        log_fixture = {"scripts/sample.py": [(1, """bad = 'log.info("auth=" + authorization);'""")]}
        self.assertEqual(mod.check_sensitive_logging(log_fixture), [])

        skip_fixture = {"tests/test_sample.py": [(2, 'text = "@Disabled"')]}
        self.assertEqual(mod.check_test_weakening(skip_fixture, {}), [])

        # Real code calls and real annotations must still be caught.
        real_log = {"src/main/java/com/demo/Auth.java": [(3, 'log.info("auth=" + authorization);')]}
        self.assertEqual(len(mod.check_sensitive_logging(real_log)), 1)

        real_skip = {"src/test/java/com/demo/AuthTest.java": [(4, "    @Disabled")]}
        self.assertEqual(len(mod.check_test_weakening(real_skip, {})), 1)


if __name__ == "__main__":
    unittest.main()
