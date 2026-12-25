import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from auditor import audit

ROOT = Path(__file__).resolve().parent


class Bundles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = shutil.copytree(ROOT / "examples", Path(tmp.name) / "run")
        self.path = self.root / "valid.json"
        self.doc = json.loads(self.path.read_text())

    def check(self):
        self.path.write_text(json.dumps(self.doc))
        return audit(self.path)

    def test_metadata(self):
        for k, v in [
            ("seed", True),
            ("dataset", " "),
            ("revision", None),
            ("version", True),
            ("required_metrics", []),
            ("run_id", "../x"),
            ("required_metrics", ["mae", "mae"]),
        ]:
            with self.subTest(field=k):
                original = self.doc[k]
                self.doc[k] = v
                self.assertIn(k, " ".join(self.check()["errors"]))
                self.doc[k] = original

    def test_integrity(self):
        (self.root / "metrics.json").write_text("{}")
        (self.root / "config.json").unlink()
        errors = self.check()["errors"]
        self.assertEqual(len(errors), 2)
        self.assertIn("SHA-256", errors[1])

    def test_identity_and_policy(self):
        self.assertEqual(len(audit(self.path, "different", ["rmse"])["errors"]), 2)

    def test_bad_numbers_even_with_current_checksum(self):
        for value in ["true", "null", "1e999", "NaN", '"1"']:
            data = ('{"run_id":"demo-01","mae":' + value + "}").encode()
            (self.root / "metrics.json").write_bytes(data)
            self.doc["files"]["metrics.json"] = hashlib.sha256(data).hexdigest()
            self.assertFalse(self.check()["valid"])

    def test_missing_evidence(self):
        self.doc["files"] = {}
        self.assertEqual(len(self.check()["errors"]), 2)

    def test_path_policy(self):
        for key in ["../escape", "/etc/a", "x:y", "a\\b", "./config.json"]:
            self.doc["files"][key] = "0" * 64
            self.assertIn("unsafe", " ".join(self.check()["errors"]))
            del self.doc["files"][key]

    def test_symlink_escape(self):
        outside = self.root.parent / "private"
        outside.write_bytes(b"secret")
        try:
            (self.root / "alias").symlink_to(outside)
        except OSError as exc:
            self.skipTest(str(exc))
        self.doc["files"]["alias"] = hashlib.sha256(b"secret").hexdigest()
        self.assertIn("unsafe", " ".join(self.check()["errors"]))

    def test_duplicate_keys(self):
        self.path.write_text('{"version":1,"version":1}')
        self.assertIn("unique", audit(self.path)["errors"][0])

    def test_cli(self):
        for name, code in [("valid", 0), ("invalid", 1), ("missing", 1)]:
            for fmt in ["markdown", "json"]:
                result = subprocess.run(
                    [
                        sys.executable,
                        str(ROOT / "auditor.py"),
                        str(self.root / f"{name}.json"),
                        "--format",
                        fmt,
                    ],
                    check=False,
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(result.returncode, code, result.stderr)
                if fmt == "markdown":
                    self.assertIn("FAIL" if code else "PASS", result.stdout)
                else:
                    report = json.loads(result.stdout)
                    self.assertEqual(report["valid"], code == 0)
                    if name == "invalid":
                        self.assertEqual(len(report["errors"]), 3)
