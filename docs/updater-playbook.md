# SlateChart upstream update playbook

Use this when `upstream-watch.yml` opens an `upstream-release` issue or when you are asked to update outdated dependencies.

## Pins and coupled files

- `scripts/setup-deps.sh` is the build-pin source for the default Minecraft server jar, Fabric Loader, and Fabric API presets. It generates `libs/active.env`; do not edit that generated manifest, and use `./scripts/setup-deps.sh <version>` to switch presets.
- `src/main/resources/fabric.mod.json` contains the mod's compatibility floor and release version.
- Update `README.md` and `docs/STOREFRONT.md` in the same change when supported Minecraft, Loader, Java, commands, permissions, config, features, names, or URLs change.
- `scripts/publish-curseforge.py` defaults to the current build Minecraft version; pass repeated `--game-version` options when a newly tested version should be declared on CurseForge.

## Update procedure

1. Read the issue and identify the exact upstream component and release. Do not move to a prerelease unless it is an intentional, documented choice.
2. Update the relevant pin in `scripts/setup-deps.sh` and the CurseForge publishing version arguments when applicable. Keep the `fabric.mod.json` dependency floor conservative unless the code requires it.
3. Run:

   ```bash
   ./scripts/setup-deps.sh
   ./build.sh
   python3 -m unittest discover -s scripts -p 'test_*.py' -v
   shellcheck build.sh release.sh scripts/*.sh
   ```

4. Update the README and storefront claims, then run `python3 scripts/check-upstream.py --dry-run` to confirm the intended pins are current. A newer Minecraft line may require a coordinated Fabric API and dependency update; do not bump only the server jar.
5. Test the actual server startup and web map before closing the issue. Record the verified versions and the commit that resolved it.

The watcher never upgrades pins automatically and never comments repeatedly on an already-open issue with the same title.
