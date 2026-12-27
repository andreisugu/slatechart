#!/usr/bin/env python3
"""Unit tests for the CurseForge-only SlateChart uploader."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPT_PATH = ROOT / "scripts" / "publish-curseforge.py"
SPEC = importlib.util.spec_from_file_location("publish_curseforge_slatechart", SCRIPT_PATH)
assert SPEC and SPEC.loader
MOD = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = MOD
SPEC.loader.exec_module(MOD)


class CurseForgePublishTests(unittest.TestCase):
    def test_version_and_release_type(self) -> None:
        self.assertEqual(MOD.DEFAULT_GAME_VERSION, "26.4.1")
        self.assertEqual(MOD.JAVA_VERSION, "25")
        self.assertEqual(MOD.normalize_version("v1.2.3"), "1.2.3")
        self.assertEqual(MOD.determine_release_type("1.2.3"), "release")
        self.assertEqual(MOD.determine_release_type("1.2.3-beta.1"), "beta")
        self.assertEqual(MOD.determine_release_type("1.2.3-alpha.1"), "alpha")

    def test_metadata_is_curseforge_shaped(self) -> None:
        metadata = MOD.build_metadata("1.2.3", "Changes", [20, 10, 20])
        self.assertEqual(metadata["displayName"], "SlateChart 1.2.3 (Fabric)")
        self.assertEqual(metadata["changelogType"], "markdown")
        self.assertEqual(metadata["releaseType"], "release")
        self.assertEqual(metadata["gameVersions"], [10, 20])
        self.assertEqual(
            metadata["relations"]["projects"],
            [{"slug": "fabric-api", "type": "requiredDependency"}],
        )

    def test_multipart_contains_metadata_and_jar(self) -> None:
        body, content_type = MOD.encode_multipart(
            {"displayName": "SlateChart"}, "slatechart-1.2.3.jar", b"jar-bytes"
        )
        self.assertIn("multipart/form-data; boundary=", content_type)
        self.assertIn(b'name="metadata"', body)
        self.assertIn(b'name="file"; filename="slatechart-1.2.3.jar"', body)
        self.assertIn(b"jar-bytes", body)

    def test_resolves_mod_game_version_ids(self) -> None:
        version_types = [
            {"id": 2, "name": "Java", "slug": "java"},
            {"id": 68441, "name": "Modloader", "slug": "modloader"},
            {"id": 75208, "name": "Environment", "slug": "environment"},
            {"id": 100, "name": "26.3", "slug": "minecraft-26.3"},
        ]
        versions = [
            {"id": 201, "gameVersionTypeID": 2, "name": "Java 25"},
            {"id": 202, "gameVersionTypeID": 68441, "name": "Fabric"},
            {"id": 203, "gameVersionTypeID": 75208, "name": "Server"},
            {"id": 204, "gameVersionTypeID": 100, "name": "26.3"},
        ]
        self.assertEqual(
            MOD.resolve_game_version_ids(version_types, versions, ["26.3"]),
            [201, 202, 203, 204],
        )

    def test_missing_minecraft_version_is_an_error(self) -> None:
        with self.assertRaises(MOD.PublishError):
            MOD.resolve_mc_mod_version_id([], [], "26.3")


if __name__ == "__main__":
    unittest.main()
