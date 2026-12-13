#!/usr/bin/env python3
# SPDX-License-Identifier: MPL-2.0
"""Catalog policy on top of spool-chain-check. Run after `catalog.py checker`; needs ffmpeg."""
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import catalog  # noqa: E402


class Catalog(unittest.TestCase):
    def test_names_that_read_the_same_collide(self):
        self.assertEqual(catalog.fold("Café  EQ!"), catalog.fold("cafe eq"))
        self.assertEqual(catalog.fold("Night mode · Strong"), catalog.fold("night-mode strong"))
        self.assertNotEqual(catalog.fold("Night mode 2"), catalog.fold("Night mode"))
        reports = [{"slug": "a-eq", "name": "Café EQ", "file": "a"}, {"slug": "b-eq", "name": "cafe-eq", "file": "b"}]
        problems = catalog.duplicate_names(reports)
        self.assertEqual(len(problems), 1)
        self.assertIn("a-eq", problems[0])

    def test_contributors_only_add_new_chains(self):
        self.assertEqual(catalog.scope_problems([("A", "chains/new-chain.json")]), [])
        refused = {
            "delete": [("D", "chains/night-mode-light.json")],
            "edit": [("M", "chains/night-mode-light.json")],
            "rename": [("D", "chains/night-mode-light.json"), ("A", "chains/renamed.json")],
            "tooling": [("M", "tools/catalog.py")],
            "workflow": [("A", ".github/workflows/x.yml")],
            "licence": [("M", "chains/LICENSE")],
            "nested": [("A", "chains/x/y.json")],
        }
        for label, entries in refused.items():
            self.assertTrue(catalog.scope_problems(entries), label)

    def test_renames_are_reported_as_delete_and_add(self):
        import subprocess
        import tempfile
        with tempfile.TemporaryDirectory() as directory:
            git = ["git", "-C", directory, "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
            subprocess.run(git + ["init", "-q", "-b", "main"], check=True)
            chains = pathlib.Path(directory) / "chains"
            chains.mkdir()
            (chains / "old.json").write_text("{}\n")
            (chains / "kept.json").write_text("{\"a\": 1}\n")
            subprocess.run(git + ["add", "-A"], check=True)
            subprocess.run(git + ["commit", "-qm", "base"], check=True)
            subprocess.run(git + ["switch", "-qc", "pr"], check=True)
            (chains / "old.json").rename(chains / "new.json")
            (chains / "kept.json").write_text("{\"a\": 2}\n")
            (chains / "added.json").write_text("{\"b\": 3}\n")
            subprocess.run(git + ["add", "-A"], check=True)
            subprocess.run(git + ["commit", "-qm", "pr"], check=True)
            root, catalog.ROOT = catalog.ROOT, pathlib.Path(directory)
            try:
                entries = sorted(catalog.changes("main"))
            finally:
                catalog.ROOT = root
        self.assertEqual(entries, [("A", "chains/added.json"), ("A", "chains/new.json"), ("D", "chains/old.json"),
                                   ("M", "chains/kept.json")])

    def test_rejected_fixtures_fail_the_checker(self):
        bad = sorted((ROOT / "tests/fixtures/bad").glob("*.json"))
        reports = catalog.run_checker(bad)
        self.assertEqual(len(reports), 3)
        self.assertFalse(any(report["ok"] for report in reports), reports)

    def test_smoke_render_catches_clipping_and_broken_graphs(self):
        self.assertGreater(catalog.true_peak("volume=volume=4", "stereo"), catalog.TRUE_PEAK_LIMIT)
        with self.assertRaises(ValueError):
            catalog.true_peak("nosuchfilter", "stereo")
        report = catalog.run_checker([ROOT / "chains/night-mode-maximum.json"])[0]
        self.assertEqual(catalog.smoke(report), [])

    def test_index_carries_hashes_and_requirements(self):
        entries = {entry["slug"]: entry for entry in catalog.index()["chains"]}
        g2 = entries["g2-speakers"]
        self.assertEqual(len(g2["sha256"]), 64)
        self.assertIn("aexciter", g2["requires"])
        self.assertEqual(g2["licence"], "CC0-1.0")
        self.assertEqual(json.loads((ROOT / "chains/g2-speakers.json").read_text())["chain"], g2["chain"])


if __name__ == "__main__":
    catalog.build_checker()
    unittest.main()
