# SlateChart

[![Minecraft](https://img.shields.io/badge/Minecraft-1.21%2B%20%7C%2026.2%20%7C%2026.3%20%7C%2026.4.1-brightgreen.svg)](https://www.curseforge.com/minecraft/mc-mods/slatechart)
[![Fabric Mod](https://img.shields.io/badge/Mod%20Loader-Fabric-blue.svg)](https://fabricmc.net/)
[![Build Status](https://github.com/andreisugu/slatechart/actions/workflows/ci.yml/badge.svg)](https://github.com/andreisugu/slatechart/actions/workflows/ci.yml)
[![CurseForge](https://img.shields.io/badge/CurseForge-SlateChart-orange.svg)](https://www.curseforge.com/minecraft/mc-mods/slatechart)
[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](https://github.com/andreisugu/slatechart/blob/main/LICENSE)
[![Java](https://img.shields.io/badge/Java-21%2B%20%7C%2025-red.svg)](https://adoptium.net/)

[CurseForge](https://www.curseforge.com/minecraft/mc-mods/slatechart) | [GitHub](https://github.com/andreisugu/slatechart) | [Issues](https://github.com/andreisugu/slatechart/issues) | [License](https://github.com/andreisugu/slatechart/blob/main/LICENSE)

A fast, lightweight live 2D web map for Fabric servers with real-time player tracking.

## Storefront Description

The copy-paste description for the CurseForge mod page is maintained in `docs/STOREFRONT.md`. It is the source of truth for the storefront text and must be updated — together with this README — whenever commands, permissions, config keys/defaults, features, supported Minecraft/Loader/Java versions, or the project name/URLs change.

## CI and publishing

GitHub Actions runs the unit tests, shellcheck, build, and artifact checks in [CI](docs/CI.md). The daily upstream watcher and release publishing setup are documented in [the updater playbook](docs/updater-playbook.md) and [CurseForge publishing guide](docs/PUBLISHING.md). CurseForge publishing uses the configured repository secrets.

## About

Unlike traditional web map plugins that generate thousands of PNG files on disk or freeze server ticks with heavy raytracing calculations, SlateChart keeps things fast and simple. It captures block map palettes as chunks are naturally loaded and streams compact region tiles directly to an HTML5 canvas in the browser.

Because all map rendering happens on the player's browser GPU rather than the server CPU, server tick rates (TPS) remain stable even during rapid chunk generation with pregen mods like Chunky.

This mod is purely server-side. Players joining your server do not need to install anything on their client—they just open a web link in their browser.

## Screenshots

### Overworld
![SlateChart Overworld](docs/screenshots/slatechart-overworld.png)

### Nether
![SlateChart Nether](docs/screenshots/slatechart-nether.png)

### The End
![SlateChart The End](docs/screenshots/slatechart-the-end.png)

### Live players
![SlateChart live players](docs/screenshots/slatechart-players.png)

## Features

* **Familiar Map Colors:** Renders terrain using vanilla Minecraft map colors and palettes.
* **Low Server Overhead:** Captures block palettes in memory during chunk load events and serves them straight from RAM.
* **Shutdown-Safe Tile Writes:** Flushes pending tile writes during server shutdown and handles late chunk-unload saves without rejected executor tasks.
* **Cross-Version Command Compatibility:** Registers `/webmap` commands on Minecraft 26.3 and 26.4.1 with version-specific entity argument handling.
* **Live Player Tracking:** Shows player positions in real time with direction markers, custom nametags, and dimension indicators.
* **Follow Player Mode:** Clicking a player in the sidebar automatically locks the camera to follow their movement across dimensions.
* **Full Multi-Dimension Support:** View the Overworld, The Nether (with cavern roof culling so lava lakes and fortresses are visible), and The End.
* **4 UI Themes:** Includes Parchment, Slate Dark, AMOLED Black, and Light modes.
* **Interactive 360° Rotation:** Rotate the map at any angle with `Ctrl + Drag` or right-click drag, complete with a live compass needle.
* **Chunk Grid Overlay:** Toggle an F3+G style chunk boundary overlay.
* **Coordinate Search:** Dedicated X and Z input boxes to quickly jump to specific coordinates.
* **Map Screenshots:** One-click PNG screenshot export directly from the browser interface.
* **Fully Server-Side:** No client mod required.

## Compatibility

| Minecraft | Loader | Status | Notes |
| :--- | :--- | :--- | :--- |
| 26.4.1 | Fabric | Supported | Built against Fabric Loader 0.20.1 and Fabric API 0.170.1+26.4.1 (`scripts/setup-deps.sh`) |
| 26.3 | Fabric | Supported | Built against Fabric Loader 0.20.1 and Fabric API 0.170.0+26.3 (`scripts/setup-deps.sh`) |
| 26.2 | Fabric | Supported | Built against Fabric Loader 0.20.1 and Fabric API 0.161.2+26.2 (`scripts/setup-deps.sh`) |
| 1.21.x | Fabric | Supported | Declared in `fabric.mod.json` (`minecraft >=1.21`); requires Fabric API |

## Installation

1. Download `slatechart-1.2.1.jar` from [CurseForge](https://www.curseforge.com/minecraft/mc-mods/slatechart) or [GitHub Releases](https://github.com/andreisugu/slatechart/releases).
2. Drop the jar into your server's `mods/` directory.
3. Make sure Fabric Loader (0.16+) and Fabric API are installed.
4. Start your server. The web map will start automatically on port `8105`.

Access the map in your browser at `http://<server-ip>:8105/`.

## Commands & Permissions

Compatible with LuckPerms, Fabric Permissions API, and vanilla permission levels:

| Command | Permission Node | Default Level | Description |
| :--- | :--- | :--- | :--- |
| `/webmap` | `slatechart.command` | All Players (0) | Shows the command help list. |
| `/webmap status` | `slatechart.command.status` | All Players (0) | Displays HTTP address and port, online player count, cached tile stats per dimension, server MSPT, and the map web URL. |
| `/webmap hide` | `slatechart.command.hide` | All Players (0) | Hides yourself from the live web map. |
| `/webmap hide <player>` | `slatechart.command.hide.others` | Operators (2) | Hides another player from the live web map. |
| `/webmap show` | `slatechart.command.show` | All Players (0) | Unhides yourself on the live web map. |
| `/webmap show <player>` | `slatechart.command.show.others` | Operators (2) | Unhides another player on the live web map. |
| `/webmap render [radius]` | `slatechart.command.render` | Operators (2) | Force-scans and renders chunks around the player. |
| `/webmap reload` | `slatechart.command.reload` | Operators (2) | Reloads `config/slatechart.json` without restarting the server. |
| `/webmap clear` | `slatechart.command.clear` | Operators (2) | Clears in-memory and disk tile caches. |

> Master permission `slatechart.admin` grants access to all SlateChart commands.

## Configuration

The config file is generated at `config/slatechart.json`:

```json
{
  "config_version": 1,
  "server_title": "SlateChart",
  "server_ip": "play.myserver.com",
  "header_link_url": "",
  "http_port": 8105,
  "bind_address": "0.0.0.0",
  "max_background_tiles_per_second": 8,
  "pause_on_low_tps": true,
  "max_mspt_threshold": 40.0,
  "tile_cache_directory": "webmap_cache/tiles",
  "show_player_health": true,
  "show_coordinates": true,
  "hide_spectators": true,
  "hide_invisible": true,
  "debug_logging": false,
  "scan_radius": 2,
  "scan_interval_ticks": 40
}
```

* `server_title`: Title shown in the browser tab and top header.
* `server_ip`: IP address shown in the sidebar and copied with one click.
* `header_link_url`: External link opened when clicking the server title.
* `http_port`: Port for the built-in HTTP server (Default: `8105`). Requires a restart to change.
* `bind_address`: Network interface (`0.0.0.0` for all interfaces). Requires a restart to change.
* `tile_cache_directory`: Directory where `.vmap` tile cache files are saved. Read once at startup; requires a restart to change.
* `scan_radius`: Chunk radius scanned around players for terrain changes (clamped to 1–6, default `2`).
* `scan_interval_ticks`: Terrain scan interval in ticks (minimum `10`, default `40`).
* `hide_spectators` / `hide_invisible`: Exclude spectator-mode and invisible players from the map.
* `show_player_health` / `show_coordinates`: Informational API flags — `/api/players` always includes each player's x/y/z and the bundled web UI always shows coordinates (it does not draw health bars); `show_player_health` gates whether the `health` field is included in `/api/players`, while `show_coordinates` is only echoed in `/api/config` and ignored by the web UI.
* `max_background_tiles_per_second`, `pause_on_low_tps`, `max_mspt_threshold`, `debug_logging`: Reserved for future performance tuning; no effect yet.

Config edits apply automatically within a few seconds (live watcher), or run `/webmap reload` to apply immediately. Changes to `http_port`, `bind_address`, and `tile_cache_directory` require a restart.

## Reverse Proxy (Nginx)

To run the map under a domain with SSL:

```nginx
location / {
    proxy_pass http://127.0.0.1:8105;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
}
```

## Building from Source

### Prerequisites
* JDK 25 or higher to build (the Minecraft 26.x dependency jars are Java 25 bytecode). Use the Java runtime required by your server: Java 25 for 26.x and Java 21 for 1.21.x.

### Quick Build
```bash
# 1. Download dependencies (first time only)
chmod +x scripts/setup-deps.sh
./scripts/setup-deps.sh

# 2. Build mod jar
chmod +x build.sh
./build.sh
```

Compiled jar will be located at `slatechart-1.2.1.jar`.

## License

Licensed under the [Apache License, Version 2.0](https://github.com/andreisugu/slatechart/blob/main/LICENSE).
