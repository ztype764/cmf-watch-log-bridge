import os
from pathlib import Path
import shutil
import subprocess
import sys

from . import package

ROOT = Path(__file__).resolve().parents[2]


def _cargo_cmd_and_env() -> tuple[list[str], dict[str, str]]:
    env = os.environ.copy()
    if os.name == "nt":
        extra = [p for p in (r"C:\msys64\mingw64\bin", r"C:\msys64\ucrt64\bin",
                             r"C:\Tools\LLVM-19.1.7\bin", r"C:\Tools\xpack-arm\bin") if Path(p).is_dir()]
        if extra:
            env["PATH"] = os.pathsep.join(extra) + os.pathsep + env.get("PATH", "")
        if shutil.which("link.exe") is None and any(Path(p).is_dir() for p in (r"C:\msys64\mingw64\bin", r"C:\msys64\ucrt64\bin")):
            return ["cargo", "+stable-x86_64-pc-windows-gnu"], env
    return ["cargo"], env


def _find_objcopy(env: dict[str, str]) -> str:
    for name in ("llvm-objcopy", "arm-none-eabi-objcopy", "rust-objcopy"):
        hit = shutil.which(name, path=env.get("PATH"))
        if hit:
            return hit
    raise FileNotFoundError("llvm-objcopy or arm-none-eabi-objcopy not found on PATH")


def build_log_bridge(target_dir: Path | None = None, *, version: int = 1) -> Path:
    target = (target_dir or ROOT / "target").resolve()
    target.mkdir(parents=True, exist_ok=True)
    cargo, env = _cargo_cmd_and_env()
    objcopy = _find_objcopy(env)
    fw_dir = ROOT / "fw"
    res = subprocess.run([*cargo, "build", "--release", "-p", "log-bridge"], cwd=fw_dir, env=env, stdout=sys.stderr)
    if res.returncode != 0:
        raise ValueError(f"command failed ({res.returncode}): cargo build --release -p log-bridge")
    elf = fw_dir / "target" / "thumbv7em-none-eabi" / "release" / "log-bridge"
    raw_bin = target / "log-bridge.bin"
    pkg_out = target / "log-bridge.wp2app"
    res = subprocess.run(
        [objcopy, "-O", "binary", "--set-section-flags", ".data=alloc,load,contents", str(elf), str(raw_bin)],
        cwd=ROOT, env=env, stdout=sys.stderr,
    )
    if res.returncode != 0:
        raise ValueError(f"command failed ({res.returncode}): {objcopy}")
    image = raw_bin.read_bytes()
    elf_bytes = elf.read_bytes()
    entry = package.check_elf(image, elf_bytes)
    data = package.pack(image, name="log-bridge", version=version, entry=entry,
                        relocs=package.relocations(elf_bytes), abi_minor=1, kind=package.KIND_APP)
    pkg_out.write_bytes(data)
    return pkg_out
