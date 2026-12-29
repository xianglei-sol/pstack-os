import importlib.util
import subprocess
import tempfile
import unittest
from pathlib import Path

SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "check_repo_freshness.py"


def load_module():
    spec = importlib.util.spec_from_file_location("check_repo_freshness", SCRIPT_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class RepoFreshnessTests(unittest.TestCase):
    def test_missing_directory_reports_warning_gracefully(self):
        mod = load_module()
        info = mod.inspect_repo(Path(tempfile.gettempdir()) / "definitely-missing-ai-os-repo")
        self.assertFalse(info["exists"])
        self.assertFalse(info["isGitRepo"])
        self.assertTrue(any("NOT_FOUND" in w for w in info["warnings"]))

    def test_fresh_git_repo_and_dirty_detection(self):
        mod = load_module()
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp)
            subprocess.run(["git", "init"], cwd=repo, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=repo, check=True, capture_output=True)
            subprocess.run(["git", "config", "user.name", "Test"], cwd=repo, check=True, capture_output=True)
            f = repo / "demo.txt"
            f.write_text("hello\n", encoding="utf-8")
            subprocess.run(["git", "add", "."], cwd=repo, check=True, capture_output=True)
            subprocess.run(["git", "commit", "-m", "init"], cwd=repo, check=True, capture_output=True)

            clean = mod.inspect_repo(repo, stale_days=7)
            self.assertTrue(clean["isGitRepo"])
            self.assertFalse(clean["stale"])
            self.assertEqual(clean["dirtyFilesCount"], 0)
            self.assertIsNotNone(clean["head"])

            f.write_text("changed\n", encoding="utf-8")
            dirty = mod.inspect_repo(repo, stale_days=7)
            self.assertEqual(dirty["dirtyFilesCount"], 1)
            self.assertTrue(any("DIRTY_WORKTREE" in w for w in dirty["warnings"]))


if __name__ == "__main__":
    unittest.main()
