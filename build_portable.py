#!/usr/bin/env python3
"""Build the Windows portable executable for taiko-recommender.

Wraps PyInstaller with the repository's ``taiko-personal.spec`` and produces
a ready-to-zip artifact under ``dist/``.

Usage:
    python -m pip install pyinstaller
    python build_portable.py                # build dist/taiko-personal.exe
    python build_portable.py --zip          # also produce dist/taiko-personal-<tag>.zip
    python build_portable.py --tag v0.4.0   # override the zip file name

The spec bundles the static site plus data/recommend.json, so the executable
works on a machine without Python.  Optional overrides (config.json with an
osu! OAuth app, or an external data/recommend.json) are read from the folder
next to the exe at runtime - the program never embeds real credentials.
"""
import argparse
import os
import shutil
import subprocess
import sys
import zipfile
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.abspath(__file__))
SPEC = os.path.join(ROOT, "taiko-personal.spec")
DIST = os.path.join(ROOT, "dist")
BUILD = os.path.join(ROOT, "build")
EXE_NAME = "taiko-personal.exe"


def run(cmd):
    """Run a command, echoing it first. Returns the exit code."""
    printable = " ".join(cmd)
    print(f"$ {printable}", flush=True)
    return subprocess.call(cmd)


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the Windows portable build.")
    parser.add_argument("--zip", action="store_true", help="also produce a zip archive")
    parser.add_argument("--tag", default=None, help="version tag used in the zip name")
    parser.add_argument("--no-clean", action="store_true", help="keep the build/ directory")
    args = parser.parse_args()

    if sys.platform != "win32":
        print("提示：便携版目标是 Windows；在其他系统上构建请使用 --name 覆盖或自行调整 spec。",
              file=sys.stderr)

    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("缺少 PyInstaller，请先运行：python -m pip install pyinstaller", file=sys.stderr)
        return 1

    if not os.path.isfile(SPEC):
        print(f"找不到 spec 文件：{SPEC}", file=sys.stderr)
        return 1

    if not args.no_clean:
        for path in (DIST, BUILD):
            if os.path.isdir(path):
                shutil.rmtree(path)

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm",
        "--clean",
        SPEC,
    ]
    code = run(cmd)
    if code != 0:
        print("构建失败。", file=sys.stderr)
        return code

    exe_path = os.path.join(DIST, EXE_NAME)
    if not os.path.isfile(exe_path):
        print(f"构建结束但未找到产物：{exe_path}", file=sys.stderr)
        return 1

    size_mb = os.path.getsize(exe_path) / (1024 * 1024)
    print(f"构建完成：{exe_path}（{size_mb:.1f} MB）")

    if args.zip:
        tag = args.tag or datetime.now(timezone.utc).strftime("%Y%m%d")
        zip_name = f"taiko-personal-{tag}-windows-x64-portable.zip"
        zip_path = os.path.join(DIST, zip_name)
        print(f"$ 打包 {zip_path}")
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(exe_path, EXE_NAME)
            for extra in ("config.example.json", "README.md", "README.zh.md"):
                src = os.path.join(ROOT, extra)
                if os.path.isfile(src):
                    zf.write(src, extra)
        print(f"已生成 {zip_path}（{os.path.getsize(zip_path) / (1024 * 1024):.1f} MB）")

    print("\n下一步：")
    print(f"  1. 本地验证：{exe_path} --no-open --port 8000")
    print("  2. 打开发布页上传该 zip 到 GitHub Releases")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
