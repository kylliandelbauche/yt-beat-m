"""Real process checks for the desktop engine's ownership and lifetime contract."""

import base64
import hashlib
import http.client
import json
import os
import queue
import socket
import subprocess
import sys
import threading
import time
import wave
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from uuid import UUID

import pytest
from PIL import Image
from yt_beat_m.library import Library

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("frozen", [False, True])
def test_owned_port_origin_audio_persistence_and_pipe_shutdown(tmp_path, frozen):
    binary = os.environ.get("BEAT_M_TEST_ENGINE")
    if frozen and not binary:
        pytest.skip("Set BEAT_M_TEST_ENGINE to verify the packaged engine too")
    library = Library.create(tmp_path / "collection", "Desktop test")
    audio = base64.b64decode((ROOT / "backend/tests/fixtures/long-tone.mp3.base64").read_text())
    identity = str(UUID(int=1))
    media = library.safe_path("audio/test.mp3")
    media.write_bytes(audio)
    with library.catalog() as c:
        c.execute(
            "INSERT INTO beats(id,title,audio_path,added_at,field_provenance) VALUES(?,?,?,?,?)",
            (
                identity,
                "Desktop test",
                "audio/test.mp3",
                "2026-01-01T00:00:00Z",
                json.dumps({"audio_analysis": {"state": "queued"}}),
            ),
        )
    preferences = tmp_path / "preferences.json"
    preferences.write_text(
        json.dumps({"library_root": str(library.root), "library_id": library.manifest["id"]})
    )
    library.close()
    frontend = tmp_path / "frontend"
    frontend.mkdir()
    (frontend / "index.html").write_text("<!doctype html><title>Desktop test</title>")

    def start():
        args = (
            [binary]
            if frozen
            else [
                sys.executable,
                "-c",
                "import asyncio,sys; from pathlib import Path; "
                "from yt_beat_m.desktop import serve; "
                "asyncio.run(serve(Path(sys.argv[1]),Path(sys.argv[2])))",
                str(preferences),
                str(frontend),
            ]
        )
        process = subprocess.Popen(
            args,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            cwd=ROOT,
            env={**os.environ, "PATH": minimal_path()} if frozen else None,
        )
        try:
            if frozen:
                process.stdin.write((json.dumps({"preferences": str(preferences)}) + "\n").encode())
                process.stdin.flush()
            lines = queue.Queue()
            threading.Thread(
                target=lambda: lines.put(process.stdout.readline()), daemon=True
            ).start()
            ready = json.loads(lines.get(timeout=20))
            return process, ready["port"]
        except BaseException:
            process.kill()
            process.communicate()
            raise

    def request(port, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
        try:
            connection.request(method, path, body, headers or {})
            response = connection.getresponse()
            return response.status, response.read(), response.getheaders()
        finally:
            connection.close()

    # Keep another listener alive: starting the desktop must neither attach to it
    # nor stop it, even when other local engines already exist.
    with socket.socket() as other:
        other.bind(("127.0.0.1", 0))
        other.listen()
        for expected_favorite in (False, True):
            process, port = start()
            try:
                assert port != other.getsockname()[1]
                assert request(port, "GET", "/api/health")[0] == 200
                assert request(port, "GET", "/")[0] == 200
                if frozen:
                    status, payload, _ = request(port, "GET", "/api/diagnostics")
                    assert status == 200 and json.loads(payload)["ready"], payload
                    # The shipped FFmpeg decodes and the frozen engine analyses. A held
                    # tone has no pulse, so the analysis finishes without inventing values.
                    for _ in range(60):
                        beat = json.loads(request(port, "GET", f"/api/beats/{identity}")[1])
                        analysis = beat["metadata_provenance"]["audio_analysis"]
                        if analysis["state"] != "queued":
                            break
                        time.sleep(0.25)
                    assert analysis["state"] == "done" and beat["bpm"] is None, analysis
                assert request(port, "GET", "/api/session", headers={"Host": "evil.test"})[0] == 400
                assert (
                    request(port, "GET", "/api/session", headers={"Origin": "https://evil.test"})[0]
                    == 403
                )
                status, body, _ = request(port, "GET", f"/api/beats/{identity}")
                assert status == 200
                assert json.loads(body)["favorite"] is expected_favorite
                status, body, headers = request(
                    port,
                    "GET",
                    f"/api/beats/{identity}/audio",
                    headers={"Range": "bytes=32-63"},
                )
                assert status == 206 and body == audio[32:64]
                assert dict(headers)["content-range"].startswith("bytes 32-63/")
                _, session, _ = request(port, "GET", "/api/session")
                origin = f"http://127.0.0.1:{port}"
                token = json.loads(session)["token"]
                assert (
                    request(
                        port,
                        "PATCH",
                        f"/api/beats/{identity}/favorite",
                        '{"favorite":true}',
                        {"Origin": origin, "Content-Type": "application/json"},
                    )[0]
                    == 403
                )
                assert (
                    request(
                        port,
                        "PATCH",
                        f"/api/beats/{identity}/favorite",
                        '{"favorite":true}',
                        {
                            "Origin": origin,
                            "Content-Type": "application/json",
                            "X-Session-Token": token,
                        },
                    )[0]
                    == 200
                )
            finally:
                process.stdin.close()
                try:
                    assert process.wait(timeout=15) == 0
                finally:
                    if process.poll() is None:
                        process.kill()
                    process.stdout.close()
                    process.stderr.close()
            with socket.socket() as probe:
                assert probe.connect_ex(("127.0.0.1", port)) != 0
        assert hashlib.sha256(media.read_bytes()).digest() == hashlib.sha256(audio).digest()


def test_frozen_downloader_dispatch():
    binary = os.environ.get("BEAT_M_TEST_ENGINE")
    if not binary:
        pytest.skip("Set BEAT_M_TEST_ENGINE to verify the packaged downloader")
    from importlib.metadata import version

    result = subprocess.run(
        [binary, "-m", "yt_dlp", "--ignore-config", "--no-plugin-dirs", "--version"],
        env={**os.environ, "PATH": minimal_path()},
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    assert result.stdout.strip() == version("yt-dlp")


def test_frozen_media_and_cover(tmp_path):
    """Run the shipping tools against loopback media, without a developer PATH."""
    binary = os.environ.get("BEAT_M_TEST_ENGINE")
    if not binary:
        pytest.skip("Set BEAT_M_TEST_ENGINE to verify the packaged media tools")
    engine = Path(binary).resolve()
    tools = engine.parent / "tools"
    env = {"HOME": str(tmp_path), "PATH": minimal_path(), "LANG": "en_US.UTF-8"}
    if os.name == "nt":
        env = {**os.environ, "PATH": minimal_path()}

    def run(*args, stdin=None):
        return subprocess.run(
            args,
            cwd=tmp_path,
            env=env,
            timeout=45,
            capture_output=True,
            encoding="utf-8",
            errors="replace",
            input=stdin,
            check=True,
        ).stdout

    system = "windows" if os.name == "nt" else "macos"
    lock = json.loads((ROOT / f"desktop/{system}-tools.lock.json").read_text())
    assert run(tools / "node", "--version").strip() == "v" + lock["node"]["version"]
    assert run(tools / "node", "--permission", "-", stdin="console.log(6 * 7)").strip() == "42"
    for name in ("ffmpeg", "lame"):
        source = tools / "licenses/sources" / lock[name]["url"].rsplit("/", 1)[1]
        assert hashlib.sha256(source.read_bytes()).hexdigest() == lock[name]["sha256"]
    media = tmp_path / "source"
    media.mkdir()
    with wave.open(str(media / "beat.wav"), "wb") as audio:
        audio.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
        audio.writeframes(b"\x00\x10\x00\xf0" * 8000)
    Image.new("RGB", (128, 72), "#106050").save(media / "cover.webp")
    handler = partial(SimpleHTTPRequestHandler, directory=str(media))
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        url = f"http://127.0.0.1:{server.server_port}"
        info = {
            "id": "test",
            "title": "Test",
            "extractor": "generic",
            "extractor_key": "Generic",
            "url": url + "/beat.wav",
            "ext": "wav",
            "thumbnail": url + "/cover.webp",
        }
        (tmp_path / "test.info.json").write_text(json.dumps(info))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            run(
                engine,
                "-m",
                "yt_dlp",
                "--ignore-config",
                "--no-plugin-dirs",
                "--no-js-runtimes",
                "--js-runtimes",
                "node",
                "--load-info-json",
                "test.info.json",
                "--no-simulate",
                "-f",
                "bestaudio/best",
                "-x",
                "--audio-format",
                "mp3",
                "--audio-quality",
                "192K",
                "--write-thumbnail",
                "--convert-thumbnails",
                "jpg",
                "-o",
                "été.%(ext)s",
            )
        finally:
            server.shutdown()
            thread.join(timeout=5)
    probe = run(
        tools / "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "stream=codec_name:format=duration",
        "-of",
        "json",
        "été.mp3",
    )
    result = json.loads(probe)
    assert result["streams"][0]["codec_name"] == "mp3"
    assert 0.9 < float(result["format"]["duration"]) < 1.2
    # Same components as the leading-silence cut of a real import.
    run(tools / "ffmpeg", "-v", "error", "-i", media / "beat.wav", "-c:a", "pcm_s16le", "cut.wav")
    fade = "atrim=start_sample=100,asetpts=PTS-STARTPTS,afade=t=in:ns=48"
    run(tools / "ffmpeg", "-v", "error", "-i", "cut.wav", "-af", fade, "cut.mp3")
    assert (tmp_path / "cut.mp3").stat().st_size
    with Image.open(tmp_path / "été.jpg") as cover:
        assert cover.format == "JPEG" and cover.size == (128, 72)
        cover.verify()


def minimal_path():
    if os.name == "nt":
        system = Path(os.environ["SystemRoot"])
        return os.pathsep.join((str(system / "System32"), str(system)))
    return "/usr/bin:/bin"


def test_child_processes_ignore_the_private_pipe():
    """A Python child must start while the engine is waiting on its own stdin."""
    script = (
        "import sys, threading, time\n"
        "from yt_beat_m.import_process import ProcessRunner\n"
        "threading.Thread(target=sys.stdin.buffer.read, daemon=True).start()\n"
        "time.sleep(0.5)\n"
        "child = [sys.executable, '-c', 'import sys; print(repr(sys.stdin.read()))']\n"
        "print(ProcessRunner(threading.Event()).run(child, timeout=15).strip(), flush=True)\n"
        "import os; os._exit(0)\n"
    )
    process = subprocess.Popen(
        [sys.executable, "-c", script],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        encoding="utf-8",
    )
    try:
        # The pipe stays open, as with the Rust parent.
        assert process.wait(timeout=40) == 0, process.stderr.read()
        assert process.stdout.read().strip() == "''"
    finally:
        process.kill()
        process.communicate()
