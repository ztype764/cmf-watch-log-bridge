#!/usr/bin/env python3
# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "wp2log @ https://github.com/ztype764/cmf-watch-log-bridge/archive/refs/heads/main.tar.gz",
# ]
# ///
"""Install a pre-built CMF Watch Pro 2 Log Bridge release (log-bridge.wp2app) over Channel K."""

from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
import shutil
import sys
import urllib.request

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
if (REPO_ROOT / "src" / "wp2log").is_dir():
    sys.path.insert(0, str(REPO_ROOT / "src"))

from wp2log import blegatt, cli, install, link  # noqa: E402

REPO = "ztype764/cmf-watch-log-bridge"
APP_ASSET = "log-bridge.wp2app"


def release_download_url(asset: str, tag: str | None = None) -> str:
    """Return the direct GitHub Release asset URL for a tag or the latest release."""
    if tag and tag != "latest":
        return f"https://github.com/{REPO}/releases/download/{tag}/{asset}"
    return f"https://github.com/{REPO}/releases/latest/download/{asset}"


def download_asset(asset: str, dest: Path, *, tag: str | None = None, timeout: float = 60.0) -> Path:
    """Download a release asset atomically to dest."""
    url = release_download_url(asset, tag)
    print(f"Downloading {asset} from {url} ...", file=sys.stderr)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "wp2log-install-release"})
        with urllib.request.urlopen(req, timeout=timeout) as resp, tmp.open("wb") as out:
            shutil.copyfileobj(resp, out)
        tmp.replace(dest)
    except Exception:
        tmp.unlink(missing_ok=True)
        raise
    return dest


def resolve_asset(
    explicit: Path | None,
    asset: str,
    *,
    tag: str | None = None,
    search_dirs: tuple[Path, ...] | None = None,
    download_dir: Path | None = None,
) -> Path:
    """Locate a release asset locally or download it from GitHub Releases."""
    if explicit is not None:
        if not explicit.is_file():
            raise FileNotFoundError(f"asset not found: {explicit}")
        return explicit
    dirs = search_dirs or (SCRIPT_DIR, Path.cwd())
    if tag is None:
        for base in dirs:
            candidate = base / asset
            if candidate.is_file():
                return candidate
    target_dir = download_dir or (REPO_ROOT / "target" if (REPO_ROOT / "src" / "wp2log").is_dir() else dirs[0])
    return download_asset(asset, target_dir / asset, tag=tag)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="install-release.py",
        description="Install pre-built CMF Watch Pro 2 Log Bridge (.wp2app) from a GitHub release.",
    )
    p.add_argument("--address", help="Watch BLE address (auto-scans for 'CMF Watch Pro 2*' if omitted)")
    p.add_argument("--hci-port", type=int, help="Emulator H4 port instead of BLE")
    p.add_argument("--scan", action="store_true", help="Scan for nearby CMF watches and print BLE addresses")
    p.add_argument("--slot", type=int, help="Target app slot (default: reuse log-bridge slot or first free)")
    p.add_argument("--tag", help="GitHub release tag to download (defaults to local asset or latest release)")
    p.add_argument("--pkg", type=Path, help=f"Path to local {APP_ASSET} package")
    p.add_argument("--watch", action="store_true", help="Immediately stream live logs after installation")
    p.add_argument("--seconds", type=float, help="Stop streaming logs after N seconds (with --watch)")
    return p


async def _install_async(args: argparse.Namespace, pkg_path: Path) -> None:
    data = pkg_path.read_bytes()
    async with cli._transport(args.address, args.hci_port) as gatt:
        s = link.Session()
        used_k = await s.connect_preferred(gatt, allow_bind=True)
        slot = await install.install(s, data, slot=args.slot)
        diag = await cli.probe_watch(s)
        print(json.dumps({
            "installed": "log-bridge",
            "package": str(pkg_path),
            "slot": slot,
            "pairing_preserved": used_k,
            "watch": diag,
        }, indent=2))


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.scan:
        devices = asyncio.run(blegatt.scan(timeout=5.0))
        print(json.dumps({"devices": [{"name": n, "rssi": r, "address": a} for n, r, a in devices]}))
        return 0
    pkg_path = resolve_asset(args.pkg, APP_ASSET, tag=args.tag)
    asyncio.run(_install_async(args, pkg_path))
    if args.watch:
        cli_args = ["watch"]
        if args.address:
            cli_args += ["--address", args.address]
        if args.hci_port is not None:
            cli_args += ["--hci-port", str(args.hci_port)]
        if args.seconds is not None:
            cli_args += ["--seconds", str(args.seconds)]
        cli.main(cli_args)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
