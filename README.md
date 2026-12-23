# CMF Watch Pro 2 — Log Bridge

Standalone watch-side diagnostic app (`fw/log-bridge`) and Channel-K BLE host tool (`wp2log` / `log-bridge`) for debugging **GPS**, **BLE / phone pairing**, and **App Loader** issues on the CMF Watch Pro 2.

## Features

- **Human-readable watch UI (`fw/log-bridge`)**:
  - Displays plain-English status of App Loader ABI version, GPS hardware request vs active power state, `special_mode` blocks (e.g., EPO download), fix/satellite/SNR readouts (`0x38016C40`), and BLE stream/pairing/session key state (`0x3801A658` / `AUTHKEY` / `SESSION_KEY`).
  - Tap the screen to toggle `api.gps()` ON/OFF; press the crown to snapshot status and force a log flush.
- **Channel-K Host CLI (`uv run log-bridge`)**:
  - `scan`: Find nearby `CMF Watch Pro 2*` devices over BLE.
  - `diag`: Probe watch stub version, App Loader ABI, installed slots, and `AT GETGPSSNR` without touching phone pairing.
  - `build`: Compile `fw/log-bridge` and pack `target/log-bridge.wp2app`.
  - `install`: Build and upload `log-bridge.wp2app` to an app slot (`0..7` / `0..15` / `0..23`) over Channel K.
  - `watch`: Stream live Channel-K `EVENT` (`0xB0A6`) frames, translate them into plain-English explanations, send runtime commands (`!gps on`, `!gps off`, `!mode <n>`, `!ux <prop>`, `!ble`, `!info`, `!ping`), and save raw + translated traces to `runs/log-bridge-*.jsonl`.
  - `explain`: Re-translate any saved `runs/log-bridge-*.jsonl` log file offline.

## Quick Start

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

## Tests

```bash
uv run python -m unittest discover -s tests -v
(cd fw && cargo +stable-x86_64-pc-windows-gnu test -p log-bridge --target x86_64-pc-windows-gnu)
```
