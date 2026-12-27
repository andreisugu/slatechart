#!/usr/bin/env python3
"""Watch the upstream versions SlateChart pins against their official registries.

Run daily by .github/workflows/upstream-watch.yml. Compares the build pins that
``scripts/setup-deps.sh`` declares (this repo's single source of truth for the
Minecraft server jar, Fabric Loader and Fabric API versions) and the compat
floors in ``src/main/resources/fabric.mod.json`` against:

  * Minecraft      - Mojang version manifest ``latest.release``
                     https://piston-meta.mojang.com/mc/game/version_manifest_v2.json
  * Fabric Loader  - Fabric Meta entries with ``stable == true``
                     https://meta.fabricmc.net/v2/versions/loader
  * Fabric API     - Fabric Maven release versions on the pinned
                     Minecraft line
                     https://maven.fabricmc.net/net/fabricmc/fabric-api/fabric-api/maven-metadata.xml

Prereleases (alpha, beta, rc, pre, snapshot, dev, nightly, canary) are ignored.
Issue mode opens one GitHub issue per outdated component labeled
``upstream-release``, de-duplicated by exact open-issue title, and never
comments on existing issues (non-spam rule - see docs/updater-playbook.md).

Usage:
  python3 scripts/check-upstream.py [--dry-run] [--repo OWNER/REPO]

Exit codes:
  0  every check ran successfully (findings may or may not exist)
  1  at least one upstream fetch or pin read failed
  2  issue mode requested but the gh CLI is unavailable or unauthenticated

TLS verification is never disabled; only official registries are contacted.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
SETUP_DEPS_REL = "scripts/setup-deps.sh"
MOD_JSON_REL = "src/main/resources/fabric.mod.json"

# Matches the git remote (andreisugu/slatechart). In GitHub Actions the
# GITHUB_REPOSITORY env var is always set and overrides this default.
DEFAULT_REPO = "andreisugu/slatechart"

UA = "slatechart-upstream-watch/1.0"
LABEL = "upstream-release"
LABEL_COLOR = "0e8a16"
LABEL_DESC = "Upstream release available"
MARKER_PREFIX = "slatechart-upstream-watch:"

MOJANG_MANIFEST_URL = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
FABRIC_META_LOADERS_URL = "https://meta.fabricmc.net/v2/versions/loader"
FABRIC_API_MAVEN_URL = "https://maven.fabricmc.net/net/fabricmc/fabric-api/fabric-api/maven-metadata.xml"

PRERELEASE_RE = re.compile(
    r"(?:^|[._-])(alpha|beta|rc|pre|dev|snapshot|nightly|canary)(?:$|[._\d-])",
    re.IGNORECASE,
)
STABLE_MC_RE = re.compile(r"^\d+\.\d+(?:\.\d+)?$")


@dataclass(frozen=True)
class Pins:
    """The versions SlateChart currently pins, as discovered on disk."""

    mc: str  # default MC_VERSION built by scripts/setup-deps.sh
    loader: str  # Fabric Loader pin for that MC version
    fabric_api: str  # Fabric API pin for that MC version
    mod_version: str  # fabric.mod.json version (the mod's own release number)
    floors: dict[str, str]  # fabric.mod.json "depends" floors (informational)


@dataclass(frozen=True)
class Finding:
    dedup_key: str
    title: str
    body: str
    labels: tuple[str, ...]


# --- Version helpers (pure, unit-tested directly) ---


def is_prerelease(ver: str) -> bool:
    """Return True if a version denotes a prerelease (ignores +build metadata)."""
    core = ver.strip().split("+", 1)[0]
    if not core:
        return True
    if core.lower() in {"nightly", "canary", "latest", "edge"}:
        return True
    if re.search(r"\d{2}w\d{2}[a-z]", core, re.IGNORECASE):
        return True
    return bool(PRERELEASE_RE.search(core))


def is_stable_mc_version(ver: str) -> bool:
    """Return True only for Mojang full release versions like 26.3 or 26.4.1."""
    return bool(STABLE_MC_RE.fullmatch(ver.strip()))


def semver_key(ver: str) -> tuple[int, ...]:
    """Extract the numeric version tuple from the core (before -pre / +build)."""
    core = ver.strip().lstrip("vV").split("+", 1)[0].split("-", 1)[0]
    return tuple(int(p) for p in re.findall(r"\d+", core))


def mc_tuple3(mc_ver: str) -> tuple[int, int, int]:
    """Normalize a Minecraft version to (major, minor, patch)."""
    parts = semver_key(mc_ver)
    if len(parts) == 2:
        return (parts[0], parts[1], 0)
    if len(parts) >= 3:
        return (parts[0], parts[1], parts[2])
    return (0, 0, 0)


def marker_comment(dedup_key: str) -> str:
    return f"<!-- {MARKER_PREFIX} {dedup_key} -->"


# --- Pin discovery (reads this repo; parsing is pure/unit-tested) ---


def parse_setup_deps(text: str) -> dict[str, Any]:
    """Parse the MC_VERSION default and per-preset pins out of setup-deps.sh.

    Returns ``{"default": <mc or None>, "presets": {mc: {"loader": ...,
    "fabric_api": ..., "server_url": ...}}}``. Pure string parsing so the unit
    tests can exercise it without touching the repository files.
    """
    default_match = re.search(r'MC_VERSION="\$\{1:?-([^}"]+)\}"', text)
    default = default_match.group(1).strip() if default_match else None

    presets: dict[str, dict[str, str]] = {}
    current: str | None = None
    for line in text.splitlines():
        branch = re.match(r'\s*(?:if|elif)\s+\[\s*"\$MC_VERSION"\s*=\s*"([^"]+)"\s*\]\s*;\s*then', line)
        if branch:
            current = branch.group(1)
            presets.setdefault(current, {})
            continue
        if re.match(r"\s*(?:else|fi)\b", line):
            current = None
            continue
        if current is None:
            continue
        for key, pattern in (
            ("loader", r'\s*LOADER_VER="([^"]+)"'),
            ("fabric_api", r'\s*FAPI_VER="([^"]+)"'),
            ("server_url", r'\s*SERVER_URL="([^"]+)"'),
        ):
            m = re.match(pattern, line)
            if m:
                presets[current][key] = m.group(1)
    return {"default": default, "presets": presets}


def read_pins(repo_root: Path = REPO_ROOT) -> Pins:
    """Read the current pins from scripts/setup-deps.sh + fabric.mod.json."""
    setup_path = repo_root / SETUP_DEPS_REL
    if not setup_path.is_file():
        raise RuntimeError(f"pin source not found: {setup_path}")
    parsed = parse_setup_deps(setup_path.read_text(encoding="utf-8"))
    default = parsed["default"]
    if not default:
        raise RuntimeError(f"could not find the MC_VERSION default in {SETUP_DEPS_REL}")
    preset = parsed["presets"].get(default)
    if not preset or not preset.get("loader") or not preset.get("fabric_api"):
        raise RuntimeError(
            f"{SETUP_DEPS_REL} has no complete preset for the default MC_VERSION {default!r} "
            f"(need LOADER_VER and FAPI_VER)"
        )

    mod_path = repo_root / MOD_JSON_REL
    mod = json.loads(mod_path.read_text(encoding="utf-8"))
    depends = mod.get("depends") or {}
    return Pins(
        mc=default,
        loader=str(preset["loader"]),
        fabric_api=str(preset["fabric_api"]),
        mod_version=str(mod.get("version", "?")),
        floors={str(k): str(v) for k, v in depends.items()},
    )


# --- HTTP (stdlib urllib, TLS verification always on) ---


def fetch_bytes(url: str, retries: int = 3) -> bytes:
    last_err: Exception | None = None
    for attempt in range(retries):
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return resp.read()
        except urllib.error.HTTPError as err:
            if err.code in {429, 500, 502, 503, 504} and attempt + 1 < retries:
                time.sleep(1.5 * (attempt + 1))
                last_err = err
                continue
            raise
        except (urllib.error.URLError, TimeoutError) as err:
            last_err = err
            if attempt + 1 < retries:
                time.sleep(1.5 * (attempt + 1))
                continue
            raise
    raise RuntimeError(f"GET {url} failed after retries: {last_err}")


def fetch_json(url: str) -> Any:
    return json.loads(fetch_bytes(url).decode("utf-8", errors="replace"))


def parse_fabric_api_versions(data: bytes, mc: str) -> list[dict[str, Any]]:
    """Parse Fabric Maven metadata and retain releases for one MC line."""
    root = ET.fromstring(data)
    versions: list[dict[str, Any]] = []
    for node in root.iter():
        if node.tag.rsplit("}", 1)[-1] != "version":
            continue
        version = (node.text or "").strip()
        if not version or not version.endswith(f"+{mc}"):
            continue
        versions.append(
            {
                "id": version,
                "version_number": version,
                "version_type": "release",
                "game_versions": [mc],
            }
        )
    return versions


def fetch_fabric_api_versions(mc: str) -> list[dict[str, Any]]:
    return parse_fabric_api_versions(fetch_bytes(FABRIC_API_MAVEN_URL), mc)


# --- Evaluation (pure, unit-tested directly) ---


def evaluate_minecraft(pinned_mc: str, manifest: dict[str, Any]) -> tuple[Finding | None, str]:
    latest_mc = str(manifest.get("latest", {}).get("release", "")).strip()
    if not latest_mc or not is_stable_mc_version(latest_mc):
        return None, latest_mc or "(none)"
    if mc_tuple3(latest_mc) <= mc_tuple3(pinned_mc):
        return None, latest_mc

    dedup_key = f"minecraft:{latest_mc}"
    title = f"Upstream Minecraft release available: {latest_mc}"
    body = (
        f"Mojang published full release **Minecraft `{latest_mc}`**; SlateChart currently builds "
        f"against **`{pinned_mc}`**.\n\n"
        f"- **Pin map:** `{SETUP_DEPS_REL}` (default `MC_VERSION` preset: `SERVER_URL`, "
        f"`LOADER_VER`, `FAPI_VER`) - see docs/updater-playbook.md.\n"
        f"- **Latest Mojang release:** `{latest_mc}`\n\n"
        f"### Update checklist\n"
        f"1. Follow [docs/updater-playbook.md](docs/updater-playbook.md) end-to-end; confirm a "
        f"Fabric API release exists for `{latest_mc}` before moving the MC line.\n"
        f"2. Add/refresh the `{latest_mc}` preset in `{SETUP_DEPS_REL}` (official Mojang "
        f"piston-data server jar, Fabric Meta loader, Fabric Maven API).\n"
        f"3. `./scripts/setup-deps.sh {latest_mc} && ./build.sh`, then the headless boot smoke "
        f"from the playbook.\n"
        f"4. Update `docs/STOREFRONT.md` + `README.md` supported-version claims in the same "
        f"change.\n\n"
        f"{marker_comment(dedup_key)}\n"
    )
    return Finding(dedup_key, title, body, (LABEL,)), latest_mc


def evaluate_fabric_loader(
    pinned_loader: str,
    meta_loaders: list[dict[str, Any]],
) -> tuple[Finding | None, str]:
    stable_vers = [
        str(entry.get("version", "")).strip()
        for entry in meta_loaders
        if entry.get("stable") is True
        and entry.get("version")
        and not is_prerelease(str(entry["version"]))
        and semver_key(str(entry["version"]))
    ]
    if not stable_vers:
        return None, "(no stable loader)"
    latest = max(stable_vers, key=semver_key)
    if semver_key(latest) <= semver_key(pinned_loader):
        return None, latest

    dedup_key = f"fabric-loader:{latest}"
    title = f"Upstream Fabric Loader release available: {latest}"
    body = (
        f"Fabric published a newer stable **Fabric Loader** release.\n\n"
        f"- **Pinned in `{SETUP_DEPS_REL}`:** `{pinned_loader}`\n"
        f"- **Latest stable Fabric Loader:** `{latest}`\n\n"
        f"### Update checklist\n"
        f"1. Follow [docs/updater-playbook.md](docs/updater-playbook.md); bump `LOADER_VER` in "
        f"the `{SETUP_DEPS_REL}` preset (download from maven.fabricmc.net only).\n"
        f"2. Keep the `{MOD_JSON_REL}` `depends.fabricloader` floor conservative unless the code "
        f"needs a newer Loader API.\n"
        f"3. `./scripts/setup-deps.sh && ./build.sh`, then verify (playbook Section 4).\n\n"
        f"{marker_comment(dedup_key)}\n"
    )
    return Finding(dedup_key, title, body, (LABEL,)), latest


def evaluate_fabric_api(
    pinned_mc: str,
    pinned_fapi: str,
    api_versions: list[dict[str, Any]],
) -> tuple[Finding | None, str]:
    """Pick the newest release-type Fabric API built for the pinned MC line."""
    releases = [
        v
        for v in api_versions
        if str(v.get("version_type", "")).lower() == "release"
        and pinned_mc in (v.get("game_versions") or [])
        and not is_prerelease(str(v.get("version_number", "")))
        and semver_key(str(v.get("version_number", "")))
    ]
    if not releases:
        return None, "(no release on this MC line)"
    best = max(releases, key=lambda v: semver_key(str(v["version_number"])))
    ver = str(best["version_number"])
    if semver_key(ver) <= semver_key(pinned_fapi):
        return None, ver

    url = f"https://maven.fabricmc.net/net/fabricmc/fabric-api/fabric-api/{ver}/fabric-api-{ver}.jar"
    dedup_key = f"fabric-api:{ver}"
    title = f"Upstream Fabric API release available for Minecraft {pinned_mc}: {ver}"
    body = (
        f"A newer full release of **Fabric API** is available for Minecraft `{pinned_mc}`.\n\n"
        f"- **Pinned in `{SETUP_DEPS_REL}`:** `{pinned_fapi}`\n"
        f"- **Latest full release:** [{ver}]({url})\n\n"
        f"### Update checklist\n"
        f"1. Follow [docs/updater-playbook.md](docs/updater-playbook.md); bump `FAPI_VER` in the "
        f"`{SETUP_DEPS_REL}` preset (Fabric Maven release only).\n"
        f"2. `./scripts/setup-deps.sh && ./build.sh`, then verify (playbook Section 4).\n\n"
        f"{marker_comment(dedup_key)}\n"
    )
    return Finding(dedup_key, title, body, (LABEL,)), ver


# --- GitHub via the gh CLI (issue mode only) ---


def gh_environment() -> dict[str, str]:
    """Pass GitHub Actions' GITHUB_TOKEN to gh using its GH_TOKEN variable."""
    env = os.environ.copy()
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        env["GH_TOKEN"] = token
    return env


def gh_available() -> tuple[bool, str]:
    """Return (available, reason). Issue mode needs the gh CLI plus a token."""
    gh = shutil.which("gh")
    if not gh:
        return False, "gh CLI not found on PATH"
    if os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN"):
        return True, ""
    try:
        proc = subprocess.run(
            [gh, "auth", "status"], capture_output=True, text=True, timeout=15, env=gh_environment()
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return False, f"'gh auth status' could not run: {exc}"
    if proc.returncode == 0:
        return True, ""
    return False, "gh is not authenticated (export GITHUB_TOKEN or run: gh auth login)"


def run_gh(args: list[str]) -> str:
    """Run the gh CLI and return stdout. Raises RuntimeError with gh's stderr."""
    try:
        proc = subprocess.run(
            ["gh", *args], capture_output=True, text=True, timeout=120, env=gh_environment()
        )
    except (OSError, subprocess.SubprocessError) as exc:
        raise RuntimeError(f"gh {' '.join(args)} could not run: {exc}") from exc
    if proc.returncode != 0:
        raise RuntimeError(f"gh {' '.join(args)} failed ({proc.returncode}): {proc.stderr.strip()}")
    return proc.stdout


def gh_issue_titles(repo: str) -> set[str]:
    """Titles of all open issues in repo - the exact-match dedup source."""
    out = run_gh([
        "issue", "list", "--repo", repo, "--state", "open",
        "--limit", "300", "--json", "number,title",
    ])
    rows = json.loads(out or "[]")
    if len(rows) >= 300:
        print("WARN: open issues hit the 300-item list cap; dedup may be incomplete",
              file=sys.stderr)
    return {str(row.get("title", "")) for row in rows}


def gh_ensure_label(repo: str) -> None:
    """Idempotent label creation; a failure just means it already exists."""
    try:
        run_gh([
            "label", "create", LABEL, "--repo", repo,
            "--color", LABEL_COLOR, "--description", LABEL_DESC,
        ])
        print(f"Created label '{LABEL}' on {repo}")
    except RuntimeError as exc:
        print(f"Note: label '{LABEL}' not created ({exc}); assuming it already exists")


def gh_create_issue(repo: str, finding: Finding) -> None:
    run_gh([
        "issue", "create", "--repo", repo,
        "--title", finding.title,
        "--body", finding.body,
        "--label", LABEL,
    ])


def report_finding(
    repo: str,
    finding: Finding,
    existing_titles: set[str] | None,
    dry_run: bool,
) -> None:
    if dry_run:
        print(f"[dry-run] Would open issue [{LABEL}]: {finding.title}")
        return
    assert existing_titles is not None
    if finding.title in existing_titles:
        # Non-spam rule: an open issue with this exact title already carries
        # this finding; never re-comment on it.
        print(f"Issue already open, skipping (no duplicate, no comment): {finding.title}")
        return
    gh_create_issue(repo, finding)
    print(f"Opened issue [{LABEL}]: {finding.title}")


# --- Entry point ---


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Watch SlateChart upstream pins (Minecraft, Fabric Loader, Fabric API)."
    )
    parser.add_argument(
        "--dry-run", action="store_true",
        help="print the pin-vs-latest table without touching GitHub",
    )
    parser.add_argument(
        "--repo", default=None,
        help=f"owner/repo for issue mode (default: $GITHUB_REPOSITORY or {DEFAULT_REPO})",
    )
    args = parser.parse_args(argv)

    try:
        pins = read_pins()
    except (RuntimeError, OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read version pins: {exc}", file=sys.stderr)
        return 1

    print(f"SlateChart upstream watch - build pins from {SETUP_DEPS_REL}:")
    print(f"  Minecraft {pins.mc} | Fabric Loader {pins.loader} | Fabric API {pins.fabric_api}")
    floors = ", ".join(f"{k} {v}" for k, v in sorted(pins.floors.items())) or "(none)"
    print(f"  {MOD_JSON_REL}: version {pins.mod_version}, depends floors: {floors}")
    print()

    findings: list[Finding] = []
    errors: list[str] = []
    rows: list[tuple[str, str, str, str]] = []  # (component, pinned, latest, status)
    latest_mc = pins.mc

    # 1. Minecraft (Mojang manifest, latest.release)
    try:
        manifest = fetch_json(MOJANG_MANIFEST_URL)
        finding, latest_mc = evaluate_minecraft(pins.mc, manifest)
        rows.append(("Minecraft", pins.mc, latest_mc,
                     "Update available" if finding else "Up to date"))
        if finding:
            findings.append(finding)
    except Exception as exc:  # logged + counted; drives the exit code
        errors.append(f"Minecraft: {exc}")
        rows.append(("Minecraft", pins.mc, "?", "ERROR"))
        print(f"ERROR: Minecraft check failed: {exc}", file=sys.stderr)

    # 2. Fabric Loader (Fabric Meta, stable == true)
    try:
        meta_loaders = fetch_json(FABRIC_META_LOADERS_URL)
        finding, latest_loader = evaluate_fabric_loader(pins.loader, meta_loaders)
        rows.append(("Fabric Loader", pins.loader, latest_loader,
                     "Update available" if finding else "Up to date"))
        if finding:
            findings.append(finding)
    except Exception as exc:
        errors.append(f"Fabric Loader: {exc}")
        rows.append(("Fabric Loader", pins.loader, "?", "ERROR"))
        print(f"ERROR: Fabric Loader check failed: {exc}", file=sys.stderr)

    # 3. Fabric API (Fabric Maven releases on the pinned MC line)
    try:
        versions = fetch_fabric_api_versions(pins.mc)
        finding, latest_fapi = evaluate_fabric_api(pins.mc, pins.fabric_api, versions)
        rows.append((f"Fabric API (MC {pins.mc})", pins.fabric_api, latest_fapi,
                     "Update available" if finding else "Up to date"))
        if finding:
            findings.append(finding)
    except Exception as exc:
        errors.append(f"Fabric API: {exc}")
        rows.append((f"Fabric API (MC {pins.mc})", pins.fabric_api, "?", "ERROR"))
        print(f"ERROR: Fabric API check failed: {exc}", file=sys.stderr)

    # Informational: Fabric API releases on a newer MC line (no issue is opened -
    # moving the MC line is a coordinated decision; the Minecraft issue covers it).
    if is_stable_mc_version(latest_mc) and mc_tuple3(latest_mc) > mc_tuple3(pins.mc):
        try:
            newer_versions = fetch_fabric_api_versions(latest_mc)
            releases = [
                v for v in newer_versions
                if str(v.get("version_type", "")).lower() == "release"
                and latest_mc in (v.get("game_versions") or [])
                and not is_prerelease(str(v.get("version_number", "")))
            ]
            if releases:
                best = max(releases, key=lambda v: semver_key(str(v["version_number"])))
                print(f"  info: Fabric API on newer MC {latest_mc}: "
                      f"{best['version_number']} (coordinate an MC-line move via "
                      f"docs/updater-playbook.md)")
        except Exception as exc:
            print(f"WARN: Fabric API newer-line lookup for {latest_mc} failed "
                  f"(informational only): {exc}", file=sys.stderr)

    print(f"{'Component':<26}{'Pinned':<18}{'Latest':<18}Status")
    for component, pinned, latest, status in rows:
        print(f"{component:<26}{pinned:<18}{latest:<18}{status}")
    print()

    if args.dry_run:
        if findings:
            print(f"Would open {len(findings)} issue(s):")
            for finding in findings:
                print(f"  - [{LABEL}] {finding.title}")
        else:
            print("Up to date (no new upstream releases).")
        if errors:
            print(f"Completed with {len(errors)} check error(s).", file=sys.stderr)
            return 1
        return 0

    # Issue mode: needs the gh CLI plus a token; otherwise refuse loudly.
    ok, reason = gh_available()
    if not ok:
        print(f"ERROR: issue mode needs the gh CLI: {reason}", file=sys.stderr)
        return 2
    repo = args.repo or os.environ.get("GITHUB_REPOSITORY") or DEFAULT_REPO
    try:
        existing_titles = gh_issue_titles(repo)
    except RuntimeError as exc:
        print(f"ERROR: could not list open issues for dedup: {exc}", file=sys.stderr)
        return 1
    gh_ensure_label(repo)
    for finding in findings:
        report_finding(repo, finding, existing_titles, dry_run=False)
    if not findings:
        print("Up to date (no new upstream releases).")
    if errors:
        print(f"Completed with {len(errors)} check error(s).", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())