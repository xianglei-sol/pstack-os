import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from lib import registry, secrets


class LibSecretsAndRegistryTests(unittest.TestCase):
    def test_resolve_service_by_aliases(self):
        self.assertEqual(registry.resolve_service("orders-api")["appId"], "100001")
        self.assertEqual(registry.resolve_service("example-api")["uk"], "example.orders.api")
        self.assertEqual(registry.resolve_service("async-worker")["appId"], "100002")
        self.assertEqual(registry.resolve_service("100002")["id"], "example-worker")
        with self.assertRaises(ValueError):
            registry.resolve_service("nonexistent-service")

    def test_registry_contains_no_plaintext_tokens(self):
        raw = (Path(__file__).resolve().parents[1] / "registry" / "resources.json").read_text(encoding="utf-8")
        self.assertNotIn("gl" + "sa_", raw)
        self.assertNotIn("Bas" + "ic ", raw)

    def test_secret_resolution_priority_env_over_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp) / "secrets.json"
            vault.write_text(json.dumps({"TEST_KEY_X": "from-file"}), encoding="utf-8")
            with mock.patch.dict(os.environ, {"AI_OS_SECRETS_FILE": str(vault)}, clear=False):
                os.environ.pop("TEST_KEY_X", None)
                self.assertEqual(secrets.get_secret("TEST_KEY_X"), "from-file")
                with mock.patch.dict(os.environ, {"TEST_KEY_X": "from-env"}, clear=False):
                    self.assertEqual(secrets.get_secret("TEST_KEY_X"), "from-env")

    def test_check_secrets_never_returns_values(self):
        with tempfile.TemporaryDirectory() as tmp:
            vault = Path(tmp) / "secrets.json"
            vault.write_text(json.dumps({"K1": "super-secret-value"}), encoding="utf-8")
            with mock.patch.dict(os.environ, {"AI_OS_SECRETS_FILE": str(vault)}, clear=False):
                os.environ.pop("K1", None)
                os.environ.pop("K2", None)
                status = secrets.check_secrets(["K1", "K2"])
                self.assertEqual(status["K1"], {"configured": True, "source": "secrets_file"})
                self.assertEqual(status["K2"], {"configured": False, "source": "missing"})
                self.assertNotIn("super-secret-value", json.dumps(status))


if __name__ == "__main__":
    unittest.main()
