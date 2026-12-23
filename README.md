# CMF Watch Pro 2 — Log Bridge

Standalone watch-side diagnostic app (`fw/log-bridge`) and Channel-K BLE host tool (`wp2log` / `log-bridge`) for debugging **GPS**, **BLE / phone pairing**, and **App Loader** issues on the CMF Watch Pro 2.

## Screenshots

| Live GPS & BLE View (`LIVE`) | Crown-Scrolled Log History (`LOG`) |
|---|---|
| ![Live view](docs/images/1_live.png) | ![Crown-scrolled view](docs/images/2_scrolled.png) |

## Features

- **Human-readable watch UI (`fw/log-bridge`)**:
  - Displays App Loader ABI version, GPS hardware request vs active power state, `special_mode` blocks (e.g., EPO download), fix/satellite/SNR readouts (`0x38016C40`), and BLE stream/pairing/session key state (`0x3801A658` / `AUTHKEY` / `SESSION_KEY`).
  - **Smooth, flicker-free crown scrolling:** Coalesces rapid rotary crown bursts and eases sub-line pixel offsets across the 48-entry log ring with a live scrollbar and anchor preservation (`LIVE` vs `LOG` history indicator).
  - **Watch controls:** Turn the crown to scroll logs smoothly, tap the screen to toggle `api.gps()` ON/OFF, and press the side button to exit.
- **Channel-K Host CLI (`uv run log-bridge`)**:
  - `scan`: Find nearby `CMF Watch Pro 2*` devices over BLE.
  - `diag`: Probe watch stub version, App Loader ABI, installed slots, and `AT GETGPSSNR` without touching phone pairing.
  - `build`: Compile `fw/log-bridge` and pack `target/log-bridge.wp2app`.
  - `install`: Build and upload `log-bridge.wp2app` to an app slot (`0..7` / `0..15` / `0..23`) over Channel K.
  - `watch`: Stream live Channel-K `EVENT` (`0xB0A6`) frames, translate them into plain-English explanations, send runtime commands (`!gps on`, `!gps off`, `!mode <n>`, `!ux <prop>`, `!ping`, `!dump`, `!clear`), and save raw + translated traces to `runs/log-bridge-*.jsonl`.
  - `explain`: Re-translate any saved `runs/log-bridge-*.jsonl` log file offline.

## Installing from Releases (Pre-built)

No Rust toolchain or repo clone is required — you only need [`uv`](https://docs.astral.sh/uv/) and Python 3.12+ (automatically managed by `uv`).

1. Open [GitHub Releases](https://github.com/ztype764/cmf-watch-log-bridge/releases/latest) and download `log-bridge.wp2app` and `install-release.py` into the same folder.
2. Make sure the watch is nearby over Bluetooth with `App Loader` installed, then run:

```bash
uv run install-release.py
```

Or download directly from a release tag and immediately stream live logs:

```bash
uv run install-release.py --scan
uv run install-release.py --tag v0.2.0 --watch
uv run install-release.py --address <WATCH_ADDR>
```

## Quick Start (From Source)

```bash
# Build target/log-bridge.wp2app
uv run log-bridge build

# Scan for watch MAC address (optional; auto-matches "CMF Watch Pro 2*" if omitted)
uv run log-bridge scan --show-address

# Probe stub / App Loader / slot summary
uv run log-bridge diag

# Build & install onto the watch over Channel K (non-destructive)
uv run log-bridge install

# Stream human-readable GPS/BLE diagnostics while running log-bridge on the watch
uv run log-bridge watch --cmd "!gps on"

# Translate an existing log file
uv run log-bridge explain runs/log-bridge-*.jsonl --raw
```

## Tests & Releases

```bash
uv run --locked python -m unittest discover -s tests -v
(cd fw && cargo +stable-x86_64-pc-windows-gnu test -p log-bridge --target x86_64-pc-windows-gnu)
```

Pushing code changes to `main` (or bumping `version` in `pyproject.toml`) runs `.github/workflows/release.yml` to test, build `target/log-bridge.wp2app` + wheel/sdist, tag `v<version>`, and publish a GitHub Release with `install-release.py`.
