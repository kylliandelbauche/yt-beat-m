"""Build the desktop application without including a library or preferences."""

import argparse
import hashlib
import json
import os
import platform
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DESKTOP = ROOT / "desktop"


def run(*args, cwd=ROOT):
    if os.name == "nt" and args[0] == "npm":
        # Execute npm's JS entry directly instead of invoking a .cmd through a shell.
        npm = shutil.which("npm")
        node = shutil.which("node")
        if not npm or not node:
            raise RuntimeError("Node.js et npm sont requis pour construire l’application.")
        cli = Path(npm).parent / "node_modules/npm/bin/npm-cli.js"
        if not cli.is_file():
            raise RuntimeError("Installation npm non reconnue ; utiliser Node.js officiel.")
        args = (node, str(cli), *args[1:])
    subprocess.run(args, cwd=cwd, check=True)


def prepare():
    run("npm", "ci", cwd=ROOT / "frontend")
    run("npm", "run", "build", cwd=ROOT / "frontend")
    run("npm", "ci", cwd=DESKTOP)
    run(
        "uv",
        "run",
        "--locked",
        "--group",
        "desktop",
        "python",
        "-m",
        "PyInstaller",
        "--noconfirm",
        "--clean",
        "--onedir",
        "--name",
        "beat-m-engine",
        "--distpath",
        str(ROOT / ".local/desktop-build/dist"),
        "--workpath",
        str(ROOT / ".local/desktop-build/work"),
        "--specpath",
        str(ROOT / ".local/desktop-build"),
        "--paths",
        str(ROOT / "backend"),
        "--add-data",
        f"{ROOT / 'frontend/dist'}{os.pathsep}frontend",
        "--add-data",
        f"{ROOT / 'backend/yt_beat_m/migrations'}{os.pathsep}yt_beat_m/migrations",
        "--collect-all",
        "yt_dlp",
        "--collect-all",
        "yt_dlp_ejs",
        "--copy-metadata",
        "yt-dlp",
        "--copy-metadata",
        "yt-dlp-ejs",
        str(DESKTOP / "engine_entry.py"),
    )
    # Copy only the allowlisted build output, never the project tree or .local.
    destination = DESKTOP / "src-tauri/resources/engine"
    if destination.exists():
        shutil.rmtree(destination)
    shutil.copytree(ROOT / ".local/desktop-build/dist/beat-m-engine", destination)
    if platform.system() == "Darwin":
        run(
            "uv",
            "run",
            "--locked",
            "--group",
            "desktop",
            "python",
            "scripts/macos_media_tools.py",
            str(DESKTOP / "macos-tools.lock.json"),
            str(ROOT / ".local/macos-tools/sources"),
            str(destination / "tools"),
            "--engine-notices",
        )
        shutil.copyfile(ROOT / "LICENSE", destination / "tools/licenses/Beat-m-MIT.txt")
        for package in ("react", "react-dom", "scheduler"):
            shutil.copyfile(
                ROOT / f"frontend/node_modules/{package}/LICENSE",
                destination / f"tools/licenses/{package}.txt",
            )
    elif os.name == "nt":
        tools = DESKTOP / "src-tauri/resources/windows-tools"
        manifest = json.loads((tools / "tools-manifest.json").read_text(encoding="utf-8"))
        expected = json.loads((DESKTOP / "windows-tools.lock.json").read_text(encoding="utf-8"))
        if manifest["sources"] != expected:
            raise RuntimeError("Les outils Windows ne correspondent pas au verrou de versions.")
        for name in ("ffmpeg.exe", "ffprobe.exe", "node.exe"):
            with (tools / name).open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != manifest["files"][name]:
                    raise RuntimeError("L’empreinte d’un outil Windows ne correspond pas.")
        shutil.copytree(tools, destination / "tools")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["prepare", "build", "dev"])
    args = parser.parse_args()
    if platform.system() not in {"Darwin", "Windows"}:
        parser.error("Construire sur Mac pour le DMG ou sur Windows pour le .exe.")
    if platform.system() == "Darwin" and platform.machine() != "arm64":
        parser.error("Le paquet Mac embarque Node pour Apple Silicon uniquement.")
    prepare()
    if args.action != "prepare":
        run("npm", "run", args.action, cwd=DESKTOP)


if __name__ == "__main__":
    main()
