#!/usr/bin/env python3
"""Publish SlateChart releases to CurseForge only.

The uploader uses the CurseForge API directly and never sends anything to another
mod distribution platform. Credentials are read from the environment only:

  CURSEFORGE_TOKEN       CurseForge API token (X-Api-Token).
  CURSEFORGE_PROJECT_ID  Numeric CurseForge project ID for SlateChart.

A real upload requires both values. --dry-run can show the local request without
credentials; when a token is present it also resolves the CurseForge game-version
IDs without uploading the file.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path
from typing import Any

API_BASE = "https://minecraft.curseforge.com/api"
USER_AGENT = "github.com/andreisugu/slatechart (publish-curseforge.py)"
DEFAULT_GAME_VERSION = "26.4.1"
JAVA_VERSION = "25"
VERSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+_-]{0,31}$")
EXCLUDED_MC_TYPE_IDS = {1, 2, 615, 68441, 75208, 76994}


class PublishError(RuntimeError):
    """A user-facing publishing error."""


def redact(text: str, token: str = "") -> str:
    """Remove the API token from an error message."""
    return text.replace(token, "[REDACTED]") if token else text


def normalize_version(raw: str) -> str:
    """Remove a leading release-tag v, if present."""
    return re.sub(r"^v(?=\d)", "", raw.strip())


def determine_release_type(version: str) -> str:
    """Map a SlateChart version to a CurseForge release type."""
    lower = version.lower()
    if "-alpha" in lower:
        return "alpha"
    if "-beta" in lower or "-rc" in lower:
        return "beta"
    return "release"


def api_get_json(endpoint: str, token: str) -> Any:
    """GET a CurseForge API endpoint and unwrap its data envelope when present."""
    request = urllib.request.Request(
        f"{API_BASE}{endpoint}",
        headers={
            "X-Api-Token": token,
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = redact(exc.read().decode("utf-8", errors="replace"), token)
        raise PublishError(f"GET {endpoint} failed with HTTP {exc.code}: {body}") from None
    except (urllib.error.URLError, TimeoutError) as exc:
        raise PublishError(f"GET {endpoint} failed: {redact(str(exc), token)}") from None
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise PublishError(f"GET {endpoint} returned non-JSON response: {exc}") from None

    if isinstance(payload, dict) and "data" in payload:
        return payload["data"]
    return payload


def resolve_type_id(version_types: list[dict], slug: str, name: str, fallback: int) -> int:
    """Find a CurseForge game-version type ID by slug or name."""
    for entry in version_types:
        if (
            str(entry.get("slug", "")).lower() == slug.lower()
            or str(entry.get("name", "")).lower() == name.lower()
        ):
            return int(entry["id"])
    return fallback


def resolve_version_id(versions: list[dict], type_id: int, exact_name: str) -> int:
    """Find an exact game-version name within one version type."""
    for entry in versions:
        if (
            int(entry.get("gameVersionTypeID", -1)) == type_id
            and entry.get("name") == exact_name
        ):
            return int(entry["id"])
    raise PublishError(
        f"could not resolve CurseForge version {exact_name!r} under type {type_id}"
    )


def resolve_mc_mod_version_id(
    version_types: list[dict], versions: list[dict], mc_version: str
) -> int:
    """Resolve a Minecraft version for a mod upload, excluding non-MC types."""
    parts = mc_version.split(".")
    minor = ".".join(parts[:2]) if len(parts) >= 2 else mc_version
    desired_names = {minor.lower(), f"minecraft {minor}".lower()}
    type_by_id = {int(entry["id"]): entry for entry in version_types}
    preferred_type_ids = {
        int(entry["id"])
        for entry in version_types
        if int(entry["id"]) not in EXCLUDED_MC_TYPE_IDS
        and str(entry.get("name", "")).strip().lower() in desired_names
        and "bukkit" not in str(entry.get("slug", "")).lower()
        and "addon" not in str(entry.get("slug", "")).lower()
    }

    for entry in versions:
        if entry.get("name") == mc_version and int(entry.get("gameVersionTypeID", -1)) in preferred_type_ids:
            return int(entry["id"])

    for entry in versions:
        if entry.get("name") != mc_version:
            continue
        type_id = int(entry.get("gameVersionTypeID", -1))
        if type_id in EXCLUDED_MC_TYPE_IDS:
            continue
        slug = str(type_by_id.get(type_id, {}).get("slug", "")).lower()
        if slug.startswith("minecraft-") and "bukkit" not in slug and "addon" not in slug:
            return int(entry["id"])

    raise PublishError(f"could not resolve CurseForge Minecraft version {mc_version!r}")


def resolve_game_version_ids(
    version_types: list[dict], versions: list[dict], mc_versions: list[str]
) -> list[int]:
    """Resolve Minecraft, Fabric, server, and Java IDs for one mod jar."""
    if not mc_versions:
        raise PublishError("at least one Minecraft version is required")

    java_type = resolve_type_id(version_types, "java", "Java", 2)
    modloader_type = resolve_type_id(version_types, "modloader", "Modloader", 68441)
    environment_type = resolve_type_id(version_types, "environment", "Environment", 75208)
    ids = {
        resolve_version_id(versions, java_type, f"Java {JAVA_VERSION}"),
        resolve_version_id(versions, modloader_type, "Fabric"),
        resolve_version_id(versions, environment_type, "Server"),
    }
    ids.update(resolve_mc_mod_version_id(version_types, versions, version) for version in mc_versions)
    return sorted(ids)


def build_metadata(version: str, changelog: str, game_version_ids: list[int]) -> dict:
    """Build the CurseForge upload-file metadata object."""
    return {
        "changelog": changelog,
        "changelogType": "markdown",
        "displayName": f"SlateChart {version} (Fabric)",
        "gameVersions": sorted(set(game_version_ids)),
        "releaseType": determine_release_type(version),
        "relations": {
            "projects": [{"slug": "fabric-api", "type": "requiredDependency"}]
        },
    }


def encode_multipart(metadata: dict, file_name: str, file_bytes: bytes) -> tuple[bytes, str]:
    """Encode CurseForge's metadata and file multipart fields."""
    boundary = f"----slatechart-{uuid.uuid4().hex}"
    metadata_bytes = json.dumps(metadata, ensure_ascii=False).encode("utf-8")
    parts = [
        f"--{boundary}\r\n".encode("ascii"),
        b'Content-Disposition: form-data; name="metadata"\r\n',
        b"Content-Type: application/json; charset=utf-8\r\n\r\n",
        metadata_bytes,
        b"\r\n",
        f"--{boundary}\r\n".encode("ascii"),
        f'Content-Disposition: form-data; name="file"; filename="{file_name}"\r\n'.encode("utf-8"),
        b"Content-Type: application/java-archive\r\n\r\n",
        file_bytes,
        b"\r\n",
        f"--{boundary}--\r\n".encode("ascii"),
    ]
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"


def upload_file(project_id: str, metadata: dict, jar_path: Path, token: str) -> int:
    """Upload one jar and return the CurseForge file ID."""
    body, content_type = encode_multipart(metadata, jar_path.name, jar_path.read_bytes())
    endpoint = f"/projects/{urllib.parse.quote(project_id)}/upload-file"
    request = urllib.request.Request(
        f"{API_BASE}{endpoint}",
        data=body,
        headers={
            "X-Api-Token": token,
            "Content-Type": content_type,
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=120) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        error_body = redact(exc.read().decode("utf-8", errors="replace"), token)
        raise PublishError(
            f"POST {endpoint} failed with HTTP {exc.code}: {error_body}"
        ) from None
    except (urllib.error.URLError, TimeoutError) as exc:
        raise PublishError(f"POST {endpoint} failed: {redact(str(exc), token)}") from None
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise PublishError(f"CurseForge upload returned non-JSON response: {exc}") from None

    file_id = payload.get("id") if isinstance(payload, dict) else None
    if file_id is None and isinstance(payload, dict) and isinstance(payload.get("data"), dict):
        file_id = payload["data"].get("id")
    if file_id is None:
        raise PublishError(f"CurseForge upload response did not contain a file ID: {payload!r}")
    return int(file_id)


def read_changelog(repo_root: Path, explicit: str, version: str) -> str:
    """Read a changelog file or create a useful release-link fallback."""
    if explicit:
        path = Path(explicit)
        if not path.is_absolute():
            path = repo_root / path
        if not path.is_file():
            raise PublishError(f"changelog file not found: {path}")
        changelog = path.read_text(encoding="utf-8").strip()
        if not changelog:
            raise PublishError(f"changelog file is empty: {path}")
        return changelog
    return (
        f"SlateChart {version}. Full notes: "
        f"https://github.com/andreisugu/slatechart/releases/tag/v{version}"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Upload SlateChart to CurseForge only.")
    parser.add_argument("--project-id", default="", help="Numeric CurseForge project ID")
    parser.add_argument("--version", required=True, help="Release version, with or without leading v")
    parser.add_argument("--jar", default="", help="Release jar path (default: slatechart-<version>.jar)")
    parser.add_argument("--changelog", default="", help="Markdown changelog file")
    parser.add_argument(
        "--game-version",
        action="append",
        default=[],
        help=f"Minecraft version to declare; repeat as needed (default: {DEFAULT_GAME_VERSION})",
    )
    parser.add_argument("--dry-run", action="store_true", help="Preview without uploading")
    args = parser.parse_args(argv)

    repo_root = Path(__file__).resolve().parent.parent
    token = os.environ.get("CURSEFORGE_TOKEN", "").strip()
    project_id = (args.project_id or os.environ.get("CURSEFORGE_PROJECT_ID", "")).strip()

    try:
        version = normalize_version(args.version)
        if not VERSION_RE.fullmatch(version):
            raise PublishError(f"invalid version number: {version!r}")
        if project_id and not project_id.isdigit():
            raise PublishError("CURSEFORGE_PROJECT_ID must be numeric")

        jar = Path(args.jar) if args.jar else repo_root / f"slatechart-{version}.jar"
        if not jar.is_absolute():
            jar = repo_root / jar
        changelog = read_changelog(repo_root, args.changelog, version)
        mc_versions = args.game_version or [DEFAULT_GAME_VERSION]

        if args.dry_run and not token:
            print("[dry-run] CURSEFORGE_TOKEN is not set; game-version IDs will be resolved by the API during a real upload.")
            preview = build_metadata(version, changelog, [])
            preview["gameVersions"] = ["<resolved with CurseForge API credentials>"]
            print(json.dumps(preview, indent=2, ensure_ascii=False))
            return 0

        if not token:
            raise PublishError("CURSEFORGE_TOKEN is not set; refusing to upload")
        if not project_id:
            raise PublishError("CURSEFORGE_PROJECT_ID is not set; refusing to upload")
        if not args.dry_run and not jar.is_file():
            raise PublishError(f"release jar not found: {jar}")

        version_types = api_get_json("/game/version-types", token)
        versions = api_get_json("/game/versions", token)
        if not isinstance(version_types, list) or not isinstance(versions, list):
            raise PublishError("CurseForge returned an unexpected game-version response")
        game_version_ids = resolve_game_version_ids(version_types, versions, mc_versions)
        metadata = build_metadata(version, changelog, game_version_ids)

        if args.dry_run:
            preview = dict(metadata)
            preview["changelog"] = f"<{len(changelog)} chars>"
            print(f"[dry-run] project={project_id} jar={jar.name}")
            print(json.dumps(preview, indent=2, ensure_ascii=False))
            return 0

        file_id = upload_file(project_id, metadata, jar, token)
        print(f"Uploaded {jar.name} to CurseForge project {project_id} -> file id {file_id}")
        return 0
    except PublishError as exc:
        print(f"publish-curseforge: {redact(str(exc), token)}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
