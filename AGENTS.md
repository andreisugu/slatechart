# AGENTS.md — SlateChart

Rules for coding agents working in this repository.

## Repository Overview

SlateChart is a server-side Fabric mod (Java) with a built-in HTTP server and web UI, plus Python operations scripts. Source layout:

- `src/main/java/xyz/chaonius/webmap/` — mod, HTTP server, tile manager, config, commands, permissions.
- `src/main/resources/` — `fabric.mod.json`, icon, and bundled web UI (`assets/slatechart/web/index.html`).
- `src/test/java/xyz/chaonius/webmap/` — Java shutdown and command-compatibility regression tests.
- `scripts/` — dependency setup, version bumping, upstream watcher, CurseForge publisher, and their Python `unittest` suites.
- `docs/` — CI, publishing, updater playbook, and storefront copy.

## Storefront & Docs Sync

Whenever you change commands, permissions, config keys/defaults, features, supported Minecraft/Loader/Java versions, or the project name/URLs, update `docs/STOREFRONT.md` and `README.md` in the same change. `docs/STOREFRONT.md` is the source of truth for the CurseForge page copy; keep its claims verifiable against the code.

Also update `docs/CI.md` / `docs/PUBLISHING.md` / `docs/updater-playbook.md` when the corresponding workflow, script, or dependency-pin behavior changes.

## Build & Dependency Presets

- Builds run on **JDK 25** (CI uses Temurin 25). `build.sh` compiles with `javac --release 21`, so the mod jar targets Java 21 bytecode (class major 65) even though Minecraft 26.x dependency jars are Java 25 bytecode.
- `scripts/setup-deps.sh` is the single source of truth for dependency pins and downloads the Mojang server jar, Fabric Loader, and Fabric API. It supports the Minecraft presets **`26.2`, `26.3`, and `26.4.1`** (default `26.4.1`) with Fabric Loader `0.20.1`. It writes `libs/active.env`; never edit that generated manifest by hand.
- `build.sh` reads `libs/active.env` (falling back to flat `libs/` layout), compiles `src/main/java/xyz/chaonius/webmap/*.java`, copies resources, and packages `slatechart-<version>.jar` using the version from `src/main/resources/fabric.mod.json`.
- `fabric.mod.json` declares the compatibility floor (`minecraft >=1.21`, `fabricloader >=0.16.0`, required `fabric-api`). Keep the dependency floor conservative unless code requires otherwise.

## Local Verification

Run the same checks as CI (`.github/workflows/ci.yml`):

```bash
python3 -B -m unittest discover -s scripts -p 'test_*.py' -v
shellcheck build.sh release.sh scripts/*.sh
for version in 26.3 26.2 26.4.1; do
  ./scripts/setup-deps.sh "$version"
  ./build.sh
done
bash scripts/test-shutdown.sh
bash scripts/test-command-compatibility.sh
```

- **Python unit tests:** `scripts/test_check_upstream.py` (upstream watcher) and `scripts/test_publish_curseforge.py` (CurseForge uploader), discovered via `python3 -m unittest discover -s scripts -p 'test_*.py' -v`.
- **Shell checks:** `shellcheck build.sh release.sh scripts/*.sh`.
- **Preset builds:** CI builds all three supported presets (`26.3`, `26.2`, `26.4.1`) and checks the jar contains `fabric.mod.json` and `assets/slatechart/icon.png`, and that `SlateChartMod` has class major version 65.
- **Shutdown regression test:** `bash scripts/test-shutdown.sh` compiles and runs `BinaryTileManagerShutdownTest` against the active build dependencies.
- **Command compatibility test:** `bash scripts/test-command-compatibility.sh` compiles and runs `WebMapCommandCompatibilityTest` for Minecraft `26.3` (Fabric API `0.166.2+26.3`) and `26.4.1` (Fabric API `0.170.1+26.4.1`), downloading any missing test dependencies.

## Workflows

- `.github/workflows/ci.yml` — runs on pushes to `main`, `v*` tags, pull requests, and manual dispatch: Python unit tests, shellcheck, builds for `26.3`/`26.2`/`26.4.1`, artifact checks, shutdown and command-compatibility tests; uploads artifacts only for non-PR runs.
- `.github/workflows/upstream-watch.yml` — runs daily (`17 6 * * *`) and on manual dispatch (`dry_run` input). Runs `test_check_upstream.py`, then `scripts/check-upstream.py` to compare `setup-deps.sh` / `fabric.mod.json` pins against Mojang, Fabric Meta, and Fabric Maven, opening deduplicated `upstream-release` issues. It is read-only and never bumps pins automatically.
- `.github/workflows/release.yml` — tag-only release (`v*` tags or manual dispatch of an existing tag). Builds the jar, verifies the tag matches `fabric.mod.json`, runs tests, publishes the GitHub release, and publishes to CurseForge only when secrets are configured.

## Forbidden Paths & Actions

- **Never modify** `.github/workflows/**`, `scripts/publish-curseforge.py`, or `release.sh` from agent PR work unless a human explicitly instructs it. These are release/publishing controls.
- **No deployments, releases, or publishing from PRs** (or agent branches): do not push tags, create GitHub releases, publish to CurseForge, deploy, or post public GitHub comments. Releases are **tag-only** via `.github/workflows/release.yml` and maintainer action.
- **Secrets:** never commit `CURSEFORGE_TOKEN`, `CURSEFORGE_PROJECT_ID`, or any credentials; publishing reads them only from environment/GitHub Actions secrets.
- **No private identifiers:** never add private deployment hostnames, emails, IPs, or fleet nicknames to any file. Use neutral placeholders such as `play.myserver.com` in docs/config examples.
- **No AI attribution:** never add AI or tool-attribution trailers (`Co-Authored-By`, `Generated by`, etc.) to commits or files.
- **Scope:** keep changes minimal and focused; do not touch unrelated files or generated artifacts (`libs/`, `bin/`, `*.jar`).
