"""Build the private Apple Silicon media tools. Also shipped as the rebuild recipe."""

import argparse
import hashlib
import json
import platform
import shutil
import subprocess
import sysconfig
import tarfile
import tempfile
import urllib.request
from importlib.metadata import distribution
from pathlib import Path


def archive(spec, cache):
    path = cache / spec["url"].rsplit("/", 1)[1]

    def verified(file):
        with file.open("rb") as stream:
            return hashlib.file_digest(stream, "sha256").hexdigest() == spec["sha256"]

    if path.is_file() and verified(path):
        return path
    with tempfile.TemporaryDirectory(dir=cache) as folder:
        download = Path(folder) / "download"
        with urllib.request.urlopen(spec["url"], timeout=90) as response:
            if not response.url.startswith("https://"):
                raise ValueError("Insecure tool download")
            with download.open("wb") as target:
                shutil.copyfileobj(response, target)
        if not verified(download):
            raise ValueError(f"Incorrect checksum for {path.name}")
        download.replace(path)
    return path


def compile_audio(work, lame, ffmpeg):
    # Use only the system SDK. Relative paths also keep the build host out of -version.
    env = {"PATH": "/usr/bin:/bin:/usr/sbin:/sbin", "MACOSX_DEPLOYMENT_TARGET": "14.0"}

    def run(cwd, *args):
        subprocess.run(args, cwd=cwd, env=env, check=True)

    run(
        lame,
        "./configure",
        "--build=aarch64-apple-darwin",
        f"--prefix={work / 'prefix'}",
        "--disable-shared",
        "--enable-static",
        "--disable-frontend",
        "--disable-decoder",
        "--disable-nasm",
        "CFLAGS=-O2 -std=gnu17",
    )
    run(lame, "make", "-j3", "install")
    # yt-dlp extracts audio *and* invokes image2/mjpeg2jpeg for WebP/PNG covers.
    run(
        ffmpeg,
        "./configure",
        "--extra-cflags=-I../prefix/include",
        "--extra-ldflags=-L../prefix/lib",
        "--disable-autodetect",
        "--disable-debug",
        "--disable-doc",
        "--disable-gpl",
        "--disable-nonfree",
        "--disable-version3",
        "--disable-shared",
        "--enable-static",
        "--disable-everything",
        "--disable-programs",
        "--enable-ffmpeg",
        "--enable-ffprobe",
        "--enable-network",
        "--enable-securetransport",
        "--enable-zlib",
        "--enable-libmp3lame",
        "--enable-encoder=libmp3lame,mjpeg,pcm_s16le",
        "--enable-decoder=aac,aac_fixed,mp3,mp3float,opus,vorbis,flac,pcm_s16le,pcm_s24le,"
        "pcm_s32le,pcm_f32le,pcm_s16be,webp,mjpeg,png,gif",
        "--enable-parser=aac,aac_latm,mpegaudio,opus,vorbis,flac,webp,mjpeg,png",
        "--enable-demuxer=mov,matroska,aac,mp3,ogg,flac,wav,hls,mpegts,concat,image2,"
        "image_webp_pipe,image_png_pipe,image_jpeg_pipe,gif",
        "--enable-muxer=mp3,mp4,ipod,matroska,ogg,wav,image2",
        "--enable-bsf=mjpeg2jpeg,aac_adtstoasc",
        "--enable-protocol=file,pipe,http,https,tcp,tls,crypto,data",
        "--enable-filter=aresample,anull,atrim,asetpts,afade,aformat,format,scale,null",
    )
    run(ffmpeg, "make", "-j3", "ffmpeg", "ffprobe")


def engine_notices(output):
    """Include the frozen interpreter and direct dependencies' license files."""
    notices = output / "licenses"
    shutil.copyfile(Path(sysconfig.get_path("stdlib")) / "LICENSE.txt", notices / "Python.txt")
    for package in (
        "fastapi",
        "mutagen",
        "numpy",
        "pillow",
        "platformdirs",
        "portalocker",
        "uvicorn",
        "pyinstaller",
        "yt-dlp",
        "yt-dlp-ejs",
    ):
        for path in distribution(package).files or ():
            if ".dist-info/" in str(path) and path.name.startswith(("LICENSE", "COPYING")):
                shutil.copyfile(path.locate(), notices / f"{package}-{path.stem}.txt")


def build(lock, cache, output):
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise RuntimeError("Construire le paquet Mac sur Apple Silicon.")
    specs = json.loads(lock.read_text(encoding="utf-8"))
    cache.mkdir(parents=True, exist_ok=True)
    inputs = {name: archive(spec, cache) for name, spec in specs.items()}
    with tempfile.TemporaryDirectory(prefix="beat-m-media-") as folder:
        work = Path(folder)
        for name in ("ffmpeg", "lame"):
            with tarfile.open(inputs[name]) as package:
                package.extractall(work, filter="data")
        lame = work / f"lame-{specs['lame']['version']}"
        ffmpeg = work / f"ffmpeg-{specs['ffmpeg']['version']}"
        compile_audio(work, lame, ffmpeg)
        notices = output / "licenses"
        sources = notices / "sources"
        sources.mkdir(parents=True, exist_ok=True)
        for name in ("ffmpeg", "ffprobe"):
            shutil.copyfile(ffmpeg / name, output / name)
        for name in ("ffmpeg", "lame"):
            shutil.copyfile(inputs[name], sources / inputs[name].name)
        shutil.copyfile(ffmpeg / "COPYING.LGPLv2.1", notices / "FFmpeg-LGPL-2.1.txt")
        shutil.copyfile(lame / "COPYING", notices / "LAME-LGPL.txt")
    with tarfile.open(inputs["node"]) as package:
        root = f"node-v{specs['node']['version']}-darwin-arm64"
        for name, target in (("bin/node", output / "node"), ("LICENSE", notices / "Node.txt")):
            with package.extractfile(f"{root}/{name}") as stream, target.open("wb") as dest:
                shutil.copyfileobj(stream, dest)
    for name in ("ffmpeg", "ffprobe", "node"):
        binary = output / name
        binary.chmod(0o755)
        subprocess.run(["/usr/bin/lipo", "-verify_arch", "arm64", binary], check=True)
        subprocess.run(["/usr/bin/codesign", "--verify", binary], check=True)
    shutil.copyfile(lock, notices / "macos-tools.lock.json")
    shutil.copyfile(__file__, notices / "macos_media_tools.py")
    (notices / "README.txt").write_text(
        "Beat m calls standalone FFmpeg/ffprobe with LAME (LGPL) and Node.js. See the "
        "included licenses. FFmpeg and LAME sources are unmodified. No GPL/nonfree "
        "options are enabled. These programs may be replaced by compatible builds.\n"
        "Rebuild from a writable copy of this folder on Apple Silicon with Apple command "
        "line tools and Python 3.13 (the locked Node archive is fetched if missing):\n"
        "python3 macos_media_tools.py macos-tools.lock.json sources ../rebuilt-tools\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("lock", type=Path)
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--engine-notices", action="store_true")
    args = parser.parse_args()
    build(args.lock, args.cache, args.output)
    if args.engine_notices:
        engine_notices(args.output)
