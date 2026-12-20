"""Verify the shipped DMG, then test a relocated copy without the mounted disk."""

import json
import os
import plistlib
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TAURI = ROOT / "desktop/src-tauri"


def run(*args, **kwargs):
    subprocess.run(args, check=True, **kwargs)


def verify_copy(app, config):
    run("codesign", "--verify", "--deep", "--strict", app)
    info = plistlib.loads((app / "Contents/Info.plist").read_bytes())
    assert info["CFBundleShortVersionString"] == config["version"]
    engine = app / "Contents/Resources/engine"
    tools = engine / "tools"
    binaries = [
        app / "Contents/MacOS" / info["CFBundleExecutable"],
        engine / "beat-m-engine",
        tools / "node",
        tools / "ffmpeg",
        tools / "ffprobe",
    ]
    for path in binaries:
        run("lipo", "-verify_arch", "arm64", path)
        run("codesign", "--verify", "--strict", path)
    for path in app.rglob("*"):
        if path.is_symlink():
            assert path.resolve(strict=True).is_relative_to(app.resolve()), path
        if path.suffix in {".dylib", ".so"}:
            binaries.append(path)
        assert path.name not in {"library.json", "preferences.json", ".env"}
        assert path.suffix not in {".sqlite3", ".mp3", ".wav", ".log"}
    linked = subprocess.check_output(["otool", "-arch", "arm64", "-L", *binaries], text=True)
    for line in linked.splitlines():
        if line.startswith("\t"):
            dependency = line.strip().split(" (compatibility version")[0]
            assert dependency.startswith(
                ("/System/Library/", "/usr/lib/", "@rpath/", "@loader_path/", "@executable_path/")
            ), dependency
    run(
        sys.executable,
        "-m",
        "pytest",
        "backend/tests/test_desktop.py",
        env={**os.environ, "BEAT_M_TEST_ENGINE": str(engine / "beat-m-engine")},
        cwd=ROOT,
    )


def main():
    if sys.platform != "darwin":
        raise SystemExit("Vérifier cette image disque sur macOS.")
    config = json.loads((TAURI / "tauri.macos.conf.json").read_text())
    name = config["productName"]
    image = TAURI / "target/release/bundle/dmg" / f"{name}_{config['version']}_aarch64.dmg"
    run("hdiutil", "verify", "-quiet", image)
    with tempfile.TemporaryDirectory(prefix="beat-m-") as directory:
        root = Path(directory)
        mount = root / "volume"
        mount.mkdir()
        copy = root / "Applications été" / f"{name}.app"
        run("hdiutil", "attach", "-readonly", "-nobrowse", "-quiet", "-mountpoint", mount, image)
        try:
            assert (mount / "Applications").resolve() == Path("/Applications").resolve()
            run("ditto", mount / copy.name, copy)
        finally:
            run("hdiutil", "detach", "-quiet", mount)
        verify_copy(copy, config)


if __name__ == "__main__":
    main()
