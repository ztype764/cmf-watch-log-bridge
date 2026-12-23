import importlib.util
import io
import json
from pathlib import Path
import struct
import tempfile
import unittest
from unittest import mock

from wp2log import cli, install, link, package


def _load_install_release():
    path = Path(__file__).resolve().parents[1] / "scripts" / "install-release.py"
    spec = importlib.util.spec_from_file_location("install_release", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class FakeAppSession:
    def __init__(self, *, stub_ver=(13, 3), stored=None):
        self.stub_ver = stub_ver
        self.stored = dict(stored or {})

    async def request(self, c1, c2, payload, expect, **_kwargs):
        if c2 == install.INFO and payload == bytes([install.STUB_SLOT]):
            return bytes([install.Status.OK]) + struct.pack("<IB", *self.stub_ver)
        if c2 == install.INFO:
            slot = payload[0]
            if slot not in self.stored:
                return bytes([install.Status.OK])
            return bytes([install.Status.OK]) + self.stored[slot][:package.HEADER_SIZE]
        if c2 == install.BEGIN:
            self.xfer_slot = payload[0]
            self.buf = bytearray()
            return bytes([install.Status.OK])
        if c2 == install.DATA:
            self.buf.extend(payload[4:])
            return bytes([install.Status.OK]) + struct.pack("<I", len(self.buf))
        if c2 == install.END:
            self.stored[self.xfer_slot] = bytes(self.buf)
            return bytes([install.Status.OK])
        raise AssertionError(c2)


class LogBridgeHostTest(unittest.IsolatedAsyncioTestCase):
    def test_pack_app_roundtrip(self):
        raw = package.pack(b"\x00\xbf" * 8, name="log-bridge", version=1, entry=0,
                           abi_minor=1, kind=package.KIND_APP)
        pkg = package.parse(raw)
        self.assertEqual((pkg.kind, pkg.abi_minor, pkg.name), (package.KIND_APP, 1, "log-bridge"))

    async def test_install_picks_first_free_or_reuses_app_slot(self):
        existing_other = package.pack(b"\x00" * 16, name="other", version=1, kind=package.KIND_APP)
        s = FakeAppSession(stored={0: existing_other})
        app = package.pack(b"\x00" * 16, name="log-bridge", version=1, abi_minor=1, kind=package.KIND_APP)

        slot = await install.install(s, app)
        self.assertEqual(slot, 1)

        app2 = package.pack(b"\x01" * 16, name="log-bridge", version=2, abi_minor=1, kind=package.KIND_APP)
        slot2 = await install.install(s, app2)
        self.assertEqual(slot2, 1)
        self.assertEqual((await install.info(s, 1)).version, 2)

    async def test_session_routes_events_separately_and_pings(self):
        key = bytes.fromhex("33" * 16)
        s = link.Session()
        s.key = key
        writes = []
        notify_cb = None

        class FakeGatt:
            async def subscribe(self, uuid, cb):
                nonlocal notify_cb
                if uuid == link.CMD_N:
                    notify_cb = cb

            async def write(self, uuid, data, response=True):
                writes.append((uuid, data))
                if uuid == link.CMD_W:
                    notify_cb(link.frame(link.SYSTEM, link.STUB_PING | 0xA000, b"\x00\x01\x01", key))
                    notify_cb(link.frame(link.SYSTEM, link.STUB_EVENT, b"\x05\x01INFO ok", key))

        await s.attach(FakeGatt())
        running, flags = await s.ping()
        self.assertEqual((running, flags), (1, 1))
        seq, slot, data = await s.recv_event(timeout=1.0)
        self.assertEqual((seq, slot, data), (5, 1, b"INFO ok"))

    def test_human_readable_log_translation_and_explain(self):
        self.assertIn("initial GPS request=0 (OK)", cli.format_human("BOOT abi=1.3 gps_rc=0 ctx_addr=0x3801a658"))
        self.assertIn("update loader.wp2app", cli.format_human("BOOT abi=1.1 gps_rc=-22 ctx_addr=0x0"))
        self.assertIn(
            "BLOCKED by special mode=2 (EPO download)",
            cli.format_human("CHG t=4 st=[1,1,0,2,0,0] rc=0 evt=0"),
        )
        self.assertIn(
            "pairing key=MISSING",
            cli.format_human("BLE t=4 conn=0 ak=0 sk=0 ph=0:0 p62=0:0x0 buf=0x0"),
        )
        self.assertIn(
            "no satellite signals heard",
            cli.format_human("INFO t=4 fix=0 sat=0 ttff=0 snr=0/0/0 lat=0 lon=0"),
        )
        self.assertIn("returned None", cli.format_human("FIX t=4 None"))
        self.assertIn("App PAUSED", cli.format_human("LIFECYCLE kind=5"))
        diag_lines = "\n".join(cli.format_diag_human({
            "stub": {"version": 13, "abi_minor": 3},
            "loader": {"name": "loader", "version": 1, "abi_minor": 3},
            "vis": {"name": "menu-visibility", "version": 1},
            "running_slot": None,
            "apps": {"0": {"name": "log-bridge", "version": 1, "abi_minor": 1}},
            "at_getgpssnr": "GETGPSSNR:0,OK",
        }))
        self.assertIn("supports GPS API", diag_lines)
        self.assertIn("log-bridge", diag_lines)

        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "run.jsonl"
            p.write_text(
                json.dumps({"ts": "2026-12-23T00:00:00Z", "seq": 1, "slot": 0, "text": "GPS_EVT #2 x=1 y=8"}) + "\n",
                encoding="utf-8",
            )
            out = io.StringIO()
            with mock.patch("sys.stdout", out):
                cli.main(["explain", str(p)])
            self.assertIn("GPS event #2: GPS fix (3D/standard), satellites in use=8.", out.getvalue())

    def test_install_release_url_and_local_asset(self):
        rel = _load_install_release()
        self.assertEqual(
            rel.release_download_url("log-bridge.wp2app", "v0.2.0"),
            "https://github.com/ztype764/cmf-watch-log-bridge/releases/download/v0.2.0/log-bridge.wp2app",
        )
        self.assertEqual(
            rel.release_download_url("log-bridge.wp2app"),
            "https://github.com/ztype764/cmf-watch-log-bridge/releases/latest/download/log-bridge.wp2app",
        )
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            pkg = tmp_path / "log-bridge.wp2app"
            pkg.write_bytes(b"pkg")
            self.assertEqual(rel.resolve_asset(None, "log-bridge.wp2app", search_dirs=(tmp_path,)), pkg)
            with self.assertRaises(FileNotFoundError):
                rel.resolve_asset(tmp_path / "missing.wp2app", "log-bridge.wp2app")
