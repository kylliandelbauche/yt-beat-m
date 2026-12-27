"""Build private Windows audio tools from verified LGPL sources and official Node binaries."""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import tarfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def download(spec, cache):
    path = cache / spec["url"].rsplit("/", 1)[1]
    if not path.is_file() or digest(path) != spec["sha256"]:
        temporary = path.with_suffix(path.suffix + ".partial")
        with urllib.request.urlopen(spec["url"], timeout=60) as response:
            if not response.url.startswith("https://"):
                raise ValueError("Refusing an insecure tool download")
            with temporary.open("wb") as output:
                shutil.copyfileobj(response, output)
        if digest(temporary) != spec["sha256"]:
            temporary.unlink()
            raise ValueError("Tool source checksum mismatch")
        temporary.replace(path)
    return path


def run(args, cwd, env=None):
    subprocess.run([str(a) for a in args], cwd=cwd, env=env, check=True)


def source(archive, work):
    with tarfile.open(archive) as package:
        top = package.getmembers()[0].name.split("/")[0]
        package.extractall(work, filter="data")
    return work / top


def build(lock, cache, work, output):
    if os.name == "nt":
        raise RuntimeError("Cross-build these tools on the Linux CI job with MinGW installed")
    specs = json.loads(lock.read_text(encoding="utf-8"))
    cache.mkdir(parents=True, exist_ok=True)
    # The caller supplies dedicated build folders, never a library or preferences.
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    archives = {name: download(spec, cache) for name, spec in specs.items()}
    prefix = work / "prefix"
    lame = source(archives["lame"], work)
    env = {**os.environ, "CC": "x86_64-w64-mingw32-gcc", "AR": "x86_64-w64-mingw32-ar"}
    run(
        [
            "./configure",
            "--host=x86_64-w64-mingw32",
            f"--prefix={prefix}",
            "--disable-shared",
            "--enable-static",
            "--disable-frontend",
            "--disable-decoder",
            "--disable-nasm",
            "CFLAGS=-O2 -Wno-error=implicit-function-declaration",
        ],
        lame,
        env,
    )
    run(["make", "-j2", "install"], lame, env)
    ffmpeg = source(archives["ffmpeg"], work)
    # yt-dlp also converts the WebP covers of YouTube to JPEG with these tools.
    run(
        [
            "./configure",
            "--target-os=mingw32",
            "--arch=x86_64",
            "--cross-prefix=x86_64-w64-mingw32-",
            "--enable-cross-compile",
            f"--prefix={prefix}",
            f"--extra-cflags=-I{prefix / 'include'}",
            f"--extra-ldflags=-L{prefix / 'lib'} -static",
            "--disable-autodetect",
            "--disable-debug",
            "--disable-doc",
            "--disable-x86asm",
            "--disable-gpl",
            "--disable-nonfree",
            "--disable-version3",
            "--disable-shared",
            "--enable-static",
            "--disable-pthreads",
            "--enable-w32threads",
            "--disable-everything",
            "--disable-programs",
            "--enable-ffmpeg",
            "--enable-ffprobe",
            "--enable-avcodec",
            "--enable-avformat",
            "--enable-avfilter",
            "--enable-swresample",
            "--enable-network",
            "--enable-schannel",
            "--enable-libmp3lame",
            "--enable-encoder=libmp3lame,mjpeg,pcm_s16le",
            "--enable-decoder=aac,aac_fixed,mp3,mp3float,opus,vorbis,flac,pcm_s16le,pcm_s24le,"
            "pcm_s32le,pcm_f32le,pcm_s16be,webp,mjpeg",
            "--enable-parser=aac,aac_latm,mpegaudio,opus,vorbis,flac,webp,mjpeg",
            "--enable-demuxer=mov,matroska,aac,mp3,ogg,flac,wav,hls,mpegts,concat,image2,"
            "image_webp_pipe,image_jpeg_pipe",
            "--enable-muxer=mp3,mp4,ipod,matroska,ogg,wav,image2",
            "--enable-bsf=mjpeg2jpeg,aac_adtstoasc",
            "--enable-protocol=file,pipe,http,https,tcp,tls,crypto,data",
            "--enable-filter=aresample,anull,atrim,asetpts,afade,aformat,format,scale,null",
        ],
        ffmpeg,
    )
    run(["make", "-j2", "ffmpeg.exe", "ffprobe.exe"], ffmpeg)
    for name in ("ffmpeg.exe", "ffprobe.exe"):
        shutil.copy2(ffmpeg / name, output / name)
    notices = output / "licenses"
    sources = notices / "sources"
    sources.mkdir(parents=True)
    for name in ("ffmpeg", "lame"):
        shutil.copy2(archives[name], sources / archives[name].name)
    shutil.copy2(ffmpeg / "COPYING.LGPLv2.1", notices / "FFmpeg-LGPL-2.1.txt")
    shutil.copy2(lame / "COPYING", notices / "LAME-LGPL.txt")
    shutil.copy2(lock, notices / "source-lock.json")
    shutil.copy2(__file__, notices / "build-windows-tools.py")
    for pattern in ("gcc*mingw*/copyright", "mingw-w64*/copyright"):
        for copyright in Path("/usr/share/doc").glob(pattern):
            shutil.copy2(copyright, notices / f"{copyright.parent.name}-copyright.txt")
    for name in ("GPL-3", "LGPL-2.1"):
        shutil.copy2(Path("/usr/share/common-licenses") / name, notices / f"GNU-{name}.txt")
    with zipfile.ZipFile(archives["node"]) as package:
        root = f"node-v{specs['node']['version']}-win-x64"
        (output / "node.exe").write_bytes(package.read(f"{root}/node.exe"))
        (notices / "Node-LICENSE.txt").write_bytes(package.read(f"{root}/LICENSE"))
    (notices / "README.txt").write_text(
        "Beat m uses separate FFmpeg and LAME executables under the LGPL and Node.js under "
        "its included license/notices. Beat m remains MIT.\n"
        "FFmpeg/LAME are unmodified; corresponding source archives and the build recipe are "
        "provided here. No GPL/nonfree components are enabled. These executables may be "
        "replaced by compatible versions in this application's private tools directory.\n"
        "Build on Linux with gcc-mingw-w64-x86-64-posix, make and Python 3.13: python "
        "build-windows-tools.py --lock source-lock.json --cache sources --work /tmp/beat-m-work "
        "--output /tmp/beat-m-tools\n",
        encoding="utf-8",
    )
    manifest = {
        "sources": specs,
        "files": {p.name: digest(p) for p in output.glob("*.exe")},
    }
    (output / "tools-manifest.json").write_text(
        json.dumps(manifest, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock", type=Path, default=ROOT / "desktop/windows-tools.lock.json")
    parser.add_argument("--cache", type=Path, default=ROOT / ".local/windows-tools/sources")
    parser.add_argument("--work", type=Path, default=ROOT / ".local/windows-tools/build")
    parser.add_argument("--output", type=Path, default=ROOT / ".local/windows-tools/bundle")
    args = parser.parse_args()
    build(*(p.resolve() for p in (args.lock, args.cache, args.work, args.output)))
