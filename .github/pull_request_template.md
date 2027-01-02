## Summary

<!-- Describe what changed and why. -->

## Linked Issue

<!-- Closes # / Refs # (or state N/A with reason). -->

## Verification

- [ ] `python3 -B -m unittest discover -s scripts -p 'test_*.py' -v`
- [ ] `shellcheck build.sh release.sh scripts/*.sh`
- [ ] Preset builds (`./scripts/setup-deps.sh <26.2|26.3|26.4.1>` then `./build.sh`)
- [ ] `bash scripts/test-shutdown.sh`
- [ ] `bash scripts/test-command-compatibility.sh`
- [ ] `docs/STOREFRONT.md` and `README.md` updated if commands, permissions, config, features, versions, or URLs changed

## Risk & Unverified Blind Spots

<!-- Call out anything not verified here, such as live CurseForge upload behavior, real Minecraft server startup/web map behavior, in-game multi-player testing, or skipped checks. -->

## Release / Tag Reminder

- Do **not** push version tags or publish releases from a PR. Releases are tag-only (`v*` tags or `release.yml` dispatch with an existing tag); do not publish to CurseForge or create GitHub releases from PRs.
- Do **not** edit `.github/workflows/**`, `scripts/publish-curseforge.py`, or `release.sh` unless explicitly requested.
- Do **not** include private host identifiers or AI/tool-attribution trailers in commits.
