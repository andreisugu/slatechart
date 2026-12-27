# CurseForge publishing

SlateChart publishes **only to CurseForge**. `scripts/publish-curseforge.py` uploads the release jar and its changelog through the CurseForge API; it does not publish to another distribution platform.

## One-time setup

1. Create a CurseForge API token for the account that owns the SlateChart project.
2. Open the SlateChart project and copy its numeric CurseForge project ID.
3. Add these **GitHub Actions secrets** to `andreisugu/slatechart`:
   - `CURSEFORGE_TOKEN`: the CurseForge API token.
   - `CURSEFORGE_PROJECT_ID`: the numeric SlateChart project ID.

Do not commit either value. The uploader reads them only from `CURSEFORGE_TOKEN` and `CURSEFORGE_PROJECT_ID` environment variables and redacts the token from API errors.

## Publish a release

Push a `v*` tag, or dispatch `release.yml` with an existing tag. The workflow builds `slatechart-<version>.jar`, creates the GitHub release, retrieves its Markdown changelog, and uploads the jar to CurseForge.

If neither CurseForge secret is present, the publishing step reports that it is skipping. If only one is present, the workflow fails with a configuration error instead of silently skipping a requested publish.

To preview the request without uploading:

```bash
python3 scripts/publish-curseforge.py --version 1.1.1 --dry-run
```

With `CURSEFORGE_TOKEN` and `CURSEFORGE_PROJECT_ID` exported, the same command also resolves the CurseForge game-version IDs without uploading. The default Minecraft version is `26.4.1`; repeat `--game-version <version>` to declare additional versions.

The CurseForge project logo is uploaded manually from `src/main/resources/assets/slatechart/icon.png`. The uploader sends the jar, changelog, compatibility metadata, and Fabric API dependency relation, not the logo.
