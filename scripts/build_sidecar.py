"""Build the FastAPI backend sidecar executable via PyInstaller for Tauri bundling."""

import platform
import shutil
import subprocess
import sys
from pathlib import Path


def target_triple() -> str:
    machine = platform.machine().lower()
    sys_name = platform.system().lower()
    if sys_name == "windows":
        arch = "x86_64" if machine in ("amd64", "x86_64") else machine
        return f"{arch}-pc-windows-msvc"
    if sys_name == "darwin":
        arch = "aarch64" if machine == "arm64" else "x86_64"
        return f"{arch}-apple-darwin"
    arch = "x86_64" if machine in ("amd64", "x86_64") else machine
    return f"{arch}-unknown-linux-gnu"


def main() -> int:
    root = Path(__file__).resolve().parents[1]
    backend_dir = root / "backend"
    tauri_bin_dir = root / "School-Management-System" / "src-tauri" / "binaries"
    tauri_bin_dir.mkdir(parents=True, exist_ok=True)

    triple = target_triple()
    ext = ".exe" if platform.system().lower() == "windows" else ""
    out_name = f"school-api-{triple}{ext}"

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onefile",
        "--name",
        "school-api",
        "--paths",
        str(backend_dir),
        str(backend_dir / "app" / "main.py"),
    ]
    print("Running:", " ".join(cmd))
    res = subprocess.run(cmd, cwd=backend_dir, check=False)
    if res.returncode != 0:
        return res.returncode

    built = backend_dir / "dist" / f"school-api{ext}"
    dest = tauri_bin_dir / out_name
    shutil.copy2(built, dest)
    print(f"Copied sidecar to {dest}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
