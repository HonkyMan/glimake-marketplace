"""Offline negative checks for publication mistakes and mismatched Git payloads."""
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import catalog


class CatalogTests(unittest.TestCase):
    def setUp(self):
        self.item = {
            "name": "example",
            "source": {"source": "git-subdir", "url": "https://github.com/HonkyMan/example.git",
                       "path": "./packages/example", "sha": "a" * 40},
            "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
            "category": "Developer Tools",
        }
        self.doc = {"name": "glimake-marketplace", "interface": {"displayName": "Glimake Marketplace"},
                    "plugins": [self.item]}
        self.manifest = {"name": "example", "version": "0.1.0", "extensions": {
            "com.openai": {"interface": {"logo": "./logo.png"}}}}
        self.files = [("plugin.json", "100644", json.dumps(self.manifest).encode()),
                      ("logo.png", "100644", b"sample")]
        self.approved, _ = catalog.inventory("example", "0.1.0", self.files)

    def test_listing_uses_public_text_only(self):
        interface = self.manifest["extensions"]["com.openai"]["interface"]
        interface.update(displayName="Example", shortDescription="An example", developerName="Glimake",
                         defaultPrompt=["Try this plugin"], screenshots=["./logo.png"])
        self.manifest.update(keywords=["example"], description="Longer text")
        generated = catalog.listing(self.manifest)
        self.assertEqual(generated, {
            "keywords": ["example"],
            "interface": {"displayName": "Example", "shortDescription": "An example",
                          "longDescription": "Longer text", "developerName": "Glimake",
                          "defaultPrompt": ["Try this plugin"]},
        })
        self.files[0] = ("plugin.json", "100644", json.dumps(self.manifest).encode())
        approved, _ = catalog.inventory("example", "0.1.0", self.files)
        with patch("catalog.read_git", return_value=self.files):
            catalog.verify(self.item | generated, approved)
            for change in ({"keywords": ["unrelated"]}, {"interface": {"displayName": "Stale title"}}):
                with self.subTest(change=change), self.assertRaisesRegex(ValueError, "listing"):
                    catalog.verify(self.item | generated | change, approved)

    def test_unexpected_manifest_fields(self):
        for field in ("skills", "hooks", "mcpServers", "extensions"):
            doc = self.doc | {"plugins": [self.item | {field: "./unreviewed"}]}
            with self.subTest(field=field), self.assertRaises(ValueError):
                catalog.entries(doc)

    def test_identity_and_unique_names(self):
        self.assertIn("example", catalog.entries(self.doc))
        with self.assertRaises(ValueError):
            catalog.entries(self.doc | {"name": "renamed"})
        with self.assertRaises(ValueError):
            catalog.entries(self.doc | {"plugins": [self.item, self.item]})
        with self.assertRaises(ValueError):
            catalog.decode('{"name":"a","name":"b"}')

    def test_source_pins(self):
        for fields in ({"source": "url"}, {"path": "./packages/../example"}, {"path": "./other"},
                       {"url": "https://github.com/HonkyMan/example/releases/download/v1/archive.zip"},
                       {"url": "https://github.com/other/example.git"}, {"ref": "main"}, {"sha": "abc"}):
            doc = copy.deepcopy(self.doc)
            doc["plugins"][0]["source"].update(fields)
            with self.subTest(fields=fields), self.assertRaises(ValueError):
                catalog.entries(doc)

    def test_missing_or_incorrect_tag(self):
        with patch("catalog.subprocess.check_output", side_effect=[b"", b"", b"b" * 40]):
            with self.assertRaisesRegex(ValueError, "SHA"):
                catalog.verify(self.item, self.approved)
        with patch("catalog.subprocess.check_output", side_effect=[b"", b"", b"a" * 40, b""]):
            with self.assertRaisesRegex(ValueError, "Missing package"):
                catalog.verify(self.item, self.approved)

    def test_invalid_tree_objects(self):
        for record in (b"120000 blob abc 12\tpackages/example/link",
                       b"100644 blob abc 12\tpackages/example/.env",
                       b"100644 blob abc 12\tpackages/example/../link",
                       b"100644 blob abc 12\tREADME.md",
                       b"160000 commit abc -\tpackages/example/repo"):
            with patch("catalog.subprocess.check_output", side_effect=[b"", b"", b"a" * 40, record]):
                with self.assertRaises(ValueError):
                    catalog.verify(self.item, self.approved)

    def test_integrity(self):
        for rows in (self.files[:1], self.files + [("draft.md", "100644", b"draft")],
                     [self.files[0], ("logo.png", "100755", b"sample")],
                     [self.files[0], ("logo.png", "100644", b"modified")]):
            with patch("catalog.read_git", return_value=rows), self.assertRaises(ValueError):
                catalog.verify(self.item, self.approved)
        for name, version in (("other", "0.1.0"), ("example", "0.2.0")):
            with self.assertRaises(ValueError):
                catalog.inventory(name, version, self.files)

    def test_binary_digests(self):
        files = self.files + [("bin/linux-amd64/app", "100755", b"data")]
        with self.assertRaises(ValueError):
            catalog.inventory("example", "0.1.0", files)
        checksum = hashlib.sha256(b"data").hexdigest().encode() + b"  bin/linux-amd64/app\n"
        catalog.inventory("example", "0.1.0", files + [("SHA256SUMS", "100644", checksum)])
        with self.assertRaises(ValueError):
            catalog.inventory("example", "0.1.0", files + [("SHA256SUMS", "100644", checksum * 2)])

    def test_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache = Path(tmp)
            for name, mode, body in self.files:
                (cache / name).write_bytes(body)
                (cache / name).chmod(int(mode, 8))
            catalog.check_cache(cache, self.approved)
            (cache / "extra").write_bytes(b"draft")
            with self.assertRaises(ValueError):
                catalog.check_cache(cache, self.approved)


if __name__ == "__main__":
    unittest.main()
