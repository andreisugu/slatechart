# CI and release checks

SlateChart uses GitHub Actions for repeatable local-style checks. The workflows are:

- `ci.yml`: runs on pushes to `main`, version tags, pull requests, and manual dispatches. It runs the Python unit tests, shellcheck, Java builds for the `26.3`, `26.2`, and `26.4.1` presets, the shutdown regression test, the command compatibility test, and artifact checks. Builds use JDK 25 and target Java 21 bytecode.
- `upstream-watch.yml`: runs daily and on manual dispatch. It checks the Minecraft, Fabric Loader, and Fabric API pins against official release metadata. Manual runs can use the `dry_run` input; scheduled runs may open deduplicated `upstream-release` issues when updates are available. This is a read-only version check, not a publishing integration.
- `release.yml`: builds a tagged release, creates the GitHub release, and publishes the jar to **CurseForge only** when the CurseForge secrets are configured.

Run the same fast checks locally with:

```bash
python3 -m unittest discover -s scripts -p 'test_*.py' -v
shellcheck build.sh release.sh scripts/*.sh
./scripts/setup-deps.sh
./build.sh
bash scripts/test-shutdown.sh
bash scripts/test-command-compatibility.sh
```

The artifact check verifies that the jar contains `fabric.mod.json` and `assets/slatechart/icon.png`, and that `SlateChartMod` has Java 21 class version 65.

CI does not need CurseForge credentials. The release publishing step skips cleanly when both CurseForge secrets are absent; a partially configured secret pair is treated as an error so a release does not silently skip a requested publish.
