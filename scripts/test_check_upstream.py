#!/usr/bin/env python3
"""Unit tests for the SlateChart upstream version watcher."""

from __future__ import annotations

import importlib.util
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = ROOT / "scripts" / "check-upstream.py"
SPEC = importlib.util.spec_from_file_location("check_upstream_slatechart", SCRIPT_PATH)
assert SPEC and SPEC.loader
MOD = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MOD
SPEC.loader.exec_module(MOD)


class UpstreamWatchTests(unittest.TestCase):
    def test_repository_default_uses_the_slatechart_slug(self) -> None:
        self.assertEqual(MOD.DEFAULT_REPO, "andreisugu/slatechart")

    def test_reads_the_checked_in_dependency_pins(self) -> None:
        pins = MOD.read_pins(ROOT)
        self.assertEqual(pins.mc, "26.4.1")
        self.assertEqual(pins.loader, "0.20.1")
        self.assertEqual(pins.fabric_api, "0.170.1+26.4.1")
        self.assertEqual(pins.floors["fabricloader"], ">=0.16.0")

    def test_prerelease_and_stable_minecraft_classification(self) -> None:
        self.assertFalse(MOD.is_prerelease("26.4.1"))
        self.assertFalse(MOD.is_prerelease("0.170.1+26.4.1"))
        self.assertTrue(MOD.is_prerelease("26.4.1-beta"))
        self.assertTrue(MOD.is_prerelease("25w14a"))
        self.assertTrue(MOD.is_stable_mc_version("26.4.1"))
        self.assertFalse(MOD.is_stable_mc_version("26.4-rc-1"))

    def test_minecraft_finding_is_only_for_a_newer_full_release(self) -> None:
        finding, latest = MOD.evaluate_minecraft(
            "26.3", {"latest": {"release": "26.4.1", "snapshot": "26.5-snapshot-1"}}
        )
        self.assertIsNotNone(finding)
        self.assertEqual(latest, "26.4.1")
        assert finding is not None
        self.assertEqual(finding.dedup_key, "minecraft:26.4.1")

        finding, latest = MOD.evaluate_minecraft(
            "26.3", {"latest": {"release": "26.3", "snapshot": "26.4-snapshot-1"}}
        )
        self.assertIsNone(finding)
        self.assertEqual(latest, "26.3")

    def test_loader_and_fabric_api_ignore_prereleases(self) -> None:
        loaders = [
            {"version": "0.21.0-beta.1", "stable": False},
            {"version": "0.20.1", "stable": True},
        ]
        finding, latest = MOD.evaluate_fabric_loader("0.19.5", loaders)
        self.assertIsNotNone(finding)
        self.assertEqual(latest, "0.20.1")

        versions = [
            {
                "id": "new-beta",
                "version_number": "0.171.0+26.3",
                "version_type": "beta",
                "game_versions": ["26.3"],
            },
            {
                "id": "new-release",
                "version_number": "0.170.0+26.3",
                "version_type": "release",
                "game_versions": ["26.3"],
            },
        ]
        finding, latest = MOD.evaluate_fabric_api("26.3", "0.161.0+26.3", versions)
        self.assertIsNotNone(finding)
        self.assertEqual(latest, "0.170.0+26.3")
        assert finding is not None
        self.assertEqual(finding.labels, ("upstream-release",))

    def test_parses_fabric_maven_versions_for_only_the_pinned_mc_line(self) -> None:
        metadata = b"""<metadata><versioning><versions>
          <version>0.161.0+26.3</version>
          <version>0.170.0+26.3</version>
          <version>0.170.1+26.4.1</version>
        </versions></versioning></metadata>"""
        parsed = MOD.parse_fabric_api_versions(metadata, "26.3")
        self.assertEqual(
            [entry["version_number"] for entry in parsed],
            ["0.161.0+26.3", "0.170.0+26.3"],
        )

    def test_gh_cli_receives_the_actions_token(self) -> None:
        with mock.patch.dict(
            os.environ, {"GITHUB_TOKEN": "test-token", "GH_TOKEN": ""}, clear=False
        ):
            with mock.patch.object(MOD.subprocess, "run") as run:
                run.return_value.returncode = 0
                run.return_value.stdout = "[]"
                run.return_value.stderr = ""
                MOD.run_gh(["issue", "list", "--json", "number,title"])
        self.assertEqual(run.call_args.kwargs["env"]["GH_TOKEN"], "test-token")


if __name__ == "__main__":
    unittest.main()
