# SlateChart

A fast, lightweight live 2D web map for Fabric servers with real-time player tracking.

SlateChart runs an ultra-lightweight web server directly inside your server: players open a web browser on any desktop, tablet, or phone to view a live map of your world, watch friends move across dimensions in real time, search coordinates, and rotate the terrain a full 360 degrees.

Source code: https://github.com/andreisugu/slatechart
Report issues: https://github.com/andreisugu/slatechart/issues
CurseForge: https://www.curseforge.com/minecraft/mc-mods/slatechart

Thank you for checking out the mod!

## Screenshots

### Overworld
![SlateChart Overworld](https://raw.githubusercontent.com/andreisugu/slatechart/main/docs/screenshots/slatechart-overworld.png)

### Nether
![SlateChart Nether](https://raw.githubusercontent.com/andreisugu/slatechart/main/docs/screenshots/slatechart-nether.png)

### The End
![SlateChart The End](https://raw.githubusercontent.com/andreisugu/slatechart/main/docs/screenshots/slatechart-the-end.png)

### Live players
![SlateChart live players](https://raw.githubusercontent.com/andreisugu/slatechart/main/docs/screenshots/slatechart-players.png)

## Features

* **Familiar Map Colors:** Renders terrain using vanilla Minecraft map colors and palettes (one byte per surface column: top-down map color plus shading).
* **Low Server Overhead:** Captures compact binary tiles in memory as chunks load and serves them straight from RAM. No PNG rasterization or raytracing on the server.
* **Shutdown-Safe Tile Writes:** Flushes pending tile writes during server shutdown and handles late chunk-unload saves without rejected executor tasks.
* **Cross-Version Command Compatibility:** Registers `/webmap` commands on Minecraft 26.3 and 26.4.1 with version-specific entity argument handling.
* **Live Player Tracking:** Shows player positions in real time with heading arrows, nametag pills, and dimension tags, plus a sidebar player list with coordinates.
* **Follow Player Mode:** Clicking a player in the sidebar locks the camera to follow their movement, including across dimensions. Panning manually disengages follow mode.
* **Full Multi-Dimension Support:** View the Overworld, The Nether (a cavern floor scanner bores through the solid ceiling so lava oceans and cavern floors are visible), and The End.
* **4 UI Themes:** Includes Parchment (default), Slate Dark, AMOLED Black, and Light modes.
* **Interactive 360° Rotation:** Rotate the map at any angle with Ctrl + Drag or right-click drag, complete with a live compass needle. Click the compass to reset north.
* **Chunk Grid Overlay:** Toggle an F3+G style 16-block chunk boundary overlay.
* **Coordinate Search:** Dedicated X and Z input boxes to quickly jump to specific coordinates, plus a live cursor coordinate HUD.
* **Map Screenshots:** One-click PNG screenshot export directly from the browser interface.
* **View Controls:** Smooth zoom (mouse wheel), fullscreen and frame views, center on world origin (0,0), and one-click server IP copy.
* **Player Privacy Controls:** Hide yourself or other players from the map with `/webmap hide`; spectators and invisible players are hidden by default.
* **Pregen Compatible:** Captures chunks as they load, so pregeneration tools like Chunky work without stalling the server. Terrain changes are picked up by a player-proximity scanner, a chunk-unload finalizer, and a periodic spawn-chunk scanner.
* **Fully Server-Side:** No client mod required.

## FAQ

* **Do players need to install this mod to join?** No. SlateChart is 100% server-side; players only need a web browser (Chrome, Firefox, Safari, Edge) on desktop, tablet, or phone.
* **How do I open the map?** Locally at `http://localhost:8105/`, or from LAN/the internet at `http://<your-server-ip>:8105/` (open or forward port 8105). You can also run it behind a reverse proxy (Nginx, Caddy, Cloudflare) with SSL at `https://map.yourserver.com/`.
* **Why is SlateChart so lightweight compared to Dynmap or BlueMap?** Traditional web maps either rasterize thousands of PNG tiles onto disk or run heavy 3D/raytraced rendering that competes with the server tick loop. SlateChart instead: 1) records a compact 256-byte binary tile per chunk (one byte per surface column: top-down map color plus shading) when chunks load, 2) stitches chunks into 512×512 block region tiles kept in RAM (with an async disk cache) and serves them over plain HTTP, and 3) lets the viewer's browser do all rendering on an HTML5 canvas, so the drawing cost lives on the viewer's device, not your server. Changed terrain is only re-captured when the tile bytes actually differ.
* **Can I hide players from the map?** Yes. `/webmap hide` hides yourself, `/webmap hide <player>` (operators) hides someone else, and `/webmap show` / `/webmap show <player>` bring them back. Spectators and invisible players are excluded automatically (configurable via `hide_spectators` and `hide_invisible`).
* **How do I pre-render around spawn or a base?** Operators run `/webmap render <radius>` (1–64 chunks, default 12), e.g. `/webmap render 16` renders a 16-chunk radius around the executing player.
* **When do config changes apply?** Automatically within a few seconds (the config is watched live), or immediately with `/webmap reload`. Changing `http_port`, `bind_address`, or `tile_cache_directory` requires a restart, since the web server binds and the tile cache directory is opened at startup.
* **Supported versions?** Minecraft 1.21+ (the range declared in `fabric.mod.json`; the build compiles against Minecraft 26.4.1, with 26.3 and 26.2 presets in `scripts/setup-deps.sh`), Fabric Loader 0.16+ (dependency setup uses 0.20.1 for 26.4.1, 26.3, and 26.2), Fabric API required. Use the Java runtime required by your server (Java 25 for 26.x, Java 21 for 1.21.x); building from source requires JDK 25+.

## In-Game Commands

Works with LuckPerms, the Fabric Permissions API, and vanilla permission levels:

| Command | Permission Node | Default Level | Description |
| :--- | :--- | :--- | :--- |
| `/webmap` | `slatechart.command` | All Players (0) | Shows the command help list. |
| `/webmap status` | `slatechart.command.status` | All Players (0) | Displays HTTP address and port, online player count, cached tile stats per dimension, server MSPT, and the map web URL. |
| `/webmap hide` | `slatechart.command.hide` | All Players (0) | Hides yourself from the live web map. |
| `/webmap hide <player>` | `slatechart.command.hide.others` | Operators (2) | Hides another player from the live web map. |
| `/webmap show` | `slatechart.command.show` | All Players (0) | Unhides yourself on the live web map. |
| `/webmap show <player>` | `slatechart.command.show.others` | Operators (2) | Unhides another player on the live web map. |
| `/webmap render [radius]` | `slatechart.command.render` | Operators (2) | Force-scans and renders chunks around the player (radius 1–64, default 12). |
| `/webmap reload` | `slatechart.command.reload` | Operators (2) | Reloads `config/slatechart.json` without restarting the server. |
| `/webmap clear` | `slatechart.command.clear` | Operators (2) | Clears in-memory and on-disk tile caches. |

The master permission `slatechart.admin` (operator level by default) grants access to all SlateChart commands.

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

* `server_title`: Title shown in the browser tab and the map header.
* `server_ip`: Server IP shown in the sidebar and copied with one click.
* `header_link_url`: External link opened when clicking the header title (empty = no link).
* `http_port`: Port for the built-in HTTP server (default `8105`). Requires a restart to change.
* `bind_address`: Network interface to bind (`0.0.0.0` for all interfaces). Requires a restart to change.
* `tile_cache_directory`: Directory where `.vmap` tile cache files are saved. Read once at startup; requires a restart to change.
* `scan_radius`: Chunk radius scanned around players for terrain changes (clamped to 1–6, default `2`).
* `scan_interval_ticks`: Terrain scan interval in ticks (minimum `10`, default `40`).
* `hide_spectators` / `hide_invisible`: Exclude spectator-mode and invisible players from the map (server-side).
* `show_player_health` / `show_coordinates`: Informational API flags — `/api/players` always includes each player's x/y/z and the bundled web UI always shows coordinates (it does not draw health bars); `show_player_health` gates whether the `health` field is included in `/api/players`, while `show_coordinates` is only echoed in `/api/config` and ignored by the web UI.
* `max_background_tiles_per_second`, `pause_on_low_tps`, `max_mspt_threshold`, `debug_logging`: Reserved for future performance tuning; they have no effect yet.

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

## Modpacks & Permissions

* **Modpacks:** Free to include in any public or private modpack on CurseForge or custom launchers.
* **Videos & Streams:** Welcome to showcase or use it in videos, streams, and server guides.