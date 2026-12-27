import json
import subprocess
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from yt_beat_m.app import create_app
from yt_beat_m.directory_picker import MAC_SCRIPT, WINDOWS_SCRIPT, DirectoryPicker
from yt_beat_m.library import LibraryBusyError, LibraryError


@pytest.mark.parametrize(
    "system,path,output",
    [
        (
            "darwin",
            "/Volumes/Disque musique/Été d'hiver/",
            "/Volumes/Disque musique/Été d'hiver/\n",
        ),
        ("win32", "D:\\Été d'hiver\\Mes prods", json.dumps({"path": "D:\\Été d'hiver\\Mes prods"})),
    ],
)
def test_native_commands_preserve_selected_paths_without_shell(monkeypatch, system, path, output):
    runner = Mock(return_value=subprocess.CompletedProcess([], 0, output, ""))
    monkeypatch.setattr(subprocess, "run", runner)
    assert DirectoryPicker(system).choose() == path
    args, kwargs = runner.call_args
    command = args[0]
    assert kwargs["timeout"] == 300 and kwargs["encoding"] == "utf-8"
    assert "shell" not in kwargs
    if system == "darwin":
        assert command == ["/usr/bin/osascript", "-e", MAC_SCRIPT]
        assert "on error number -128" in MAC_SCRIPT
    else:
        assert command[0] == "powershell.exe" and "-STA" in command
        assert command[-1] == WINDOWS_SCRIPT
        assert kwargs["creationflags"] == 0x08000000
        assert "$dialog.Dispose()" in WINDOWS_SCRIPT
        # The owner keeps the dialog in front of the desktop window.
        assert "TopMost=$true" in WINDOWS_SCRIPT and "ShowDialog($owner)" in WINDOWS_SCRIPT


@pytest.mark.parametrize("system,output", [("darwin", "\n"), ("win32", '{"path":null}\n')])
def test_cancellation_is_not_an_error(monkeypatch, system, output):
    monkeypatch.setattr(
        subprocess, "run", lambda *a, **k: subprocess.CompletedProcess([], 0, output, "")
    )
    assert DirectoryPicker(system).choose() is None


@pytest.mark.parametrize(
    "system,kind,marker",
    [
        ("darwin", {}, "choose folder"),
        ("darwin", {"audio": True}, "public.mp3"),
        ("darwin", {"image": True}, "public.png"),
        ("win32", {}, "FolderBrowserDialog"),
        ("win32", {"audio": True}, "*.mp3"),
        ("win32", {"image": True}, "*.png"),
    ],
)
def test_desktop_shutdown_reaps_an_open_picker(monkeypatch, system, kind, marker):
    launched = threading.Event()
    closing = threading.Event()
    children = []
    popen = subprocess.Popen

    def fake_dialog(command, **kwargs):
        program = "/usr/bin/osascript" if system == "darwin" else "powershell.exe"
        assert command[0] == program and marker in command[-1]
        hidden = kwargs.pop("creationflags", None)
        assert hidden == (0x08000000 if system == "win32" else None)
        process = popen([sys.executable, "-c", "import time; time.sleep(10)"], **kwargs)
        children.append(process)
        launched.set()
        return process

    monkeypatch.setattr(subprocess, "Popen", fake_dialog)
    picker = DirectoryPicker(system, closing=closing, **kind)
    with ThreadPoolExecutor(max_workers=1) as pool:
        result = pool.submit(picker.choose)
        try:
            assert launched.wait(timeout=3)
        finally:
            closing.set()
        assert result.result(timeout=3) is None
    assert children[0].returncode is not None
    assert picker.choose() is None
    assert len(children) == 1


@pytest.mark.parametrize(
    "system,output,path",
    [
        ("darwin", "/Été d'hiver/", "/Été d'hiver/"),
        ("win32", '{"path":"D:\\\\Été d\'hiver"}', "D:\\Été d'hiver"),
        ("win32", '{"path":null}', None),
    ],
)
def test_desktop_picker_preserves_result_after_timeout_poll(monkeypatch, system, output, path):
    popen = subprocess.Popen

    def fake_dialog(command, **kwargs):
        kwargs.pop("creationflags", None)
        return popen(
            [
                sys.executable,
                "-X",
                "utf8",
                "-c",
                "import sys,time; time.sleep(.35); print(sys.argv[1])",
                output,
            ],
            **kwargs,
        )

    monkeypatch.setattr(subprocess, "Popen", fake_dialog)
    picker = DirectoryPicker(system, closing=threading.Event())
    assert picker.choose() == path


@pytest.mark.parametrize("kind,extension", [("audio", "*.mp3"), ("image", "*.png")])
def test_windows_file_selection_preserves_unicode_and_cancellation(monkeypatch, kind, extension):
    chosen = "D:\\Mes sons été\\Mon fichier.mp3"
    runner = Mock(
        side_effect=[
            subprocess.CompletedProcess([], 0, json.dumps({"path": chosen}), ""),
            subprocess.CompletedProcess([], 0, '{"path":null}', ""),
        ]
    )
    monkeypatch.setattr(subprocess, "run", runner)
    picker = DirectoryPicker("win32", **{kind: True})
    assert picker.choose() == chosen
    command = runner.call_args.args[0]
    assert "OpenFileDialog" in command[-1] and extension in command[-1]
    assert picker.choose() is None


@pytest.mark.parametrize(
    "failure",
    [
        FileNotFoundError(),
        subprocess.CalledProcessError(1, ["picker"]),
        subprocess.TimeoutExpired(["picker"], 300),
    ],
)
def test_picker_failure_is_recoverable_and_releases_dialog_lock(monkeypatch, failure):
    runner = Mock(side_effect=[failure, subprocess.CompletedProcess([], 0, "/chosen/\n", "")])
    monkeypatch.setattr(subprocess, "run", runner)
    picker = DirectoryPicker("darwin")
    with pytest.raises(LibraryError, match="chemin"):
        picker.choose()
    assert picker.choose() == "/chosen/"


@pytest.mark.parametrize("output", ['{"path":42}', "[]", "not-json"])
def test_invalid_native_response_gives_a_recoverable_error(monkeypatch, output):
    monkeypatch.setattr(
        subprocess, "run", lambda *a, **k: subprocess.CompletedProcess([], 0, output, "")
    )
    with pytest.raises(LibraryError, match="sélecteur"):
        DirectoryPicker("win32").choose()


def test_refuses_concurrent_dialogs_and_unsupported_os(monkeypatch):
    runner = Mock()
    monkeypatch.setattr(subprocess, "run", runner)
    picker = DirectoryPicker("darwin")
    picker._lock.acquire()
    try:
        with pytest.raises(LibraryBusyError, match="déjà ouverte"):
            picker.choose()
    finally:
        picker._lock.release()
    with pytest.raises(LibraryError, match="Mac et Windows"):
        DirectoryPicker("unsupported").choose()
    runner.assert_not_called()


def test_api_picker_is_protected_and_does_not_select_or_create_a_library(monkeypatch, tmp_path):
    chosen = tmp_path / "Dossier choisi avec accents été"
    chooser = Mock(side_effect=[str(chosen), None, LibraryBusyError("Déjà ouverte.")])
    monkeypatch.setattr(DirectoryPicker, "choose", chooser)
    with TestClient(
        create_app(frontend=tmp_path, preferences=tmp_path / "prefs.json"),
        base_url="http://127.0.0.1:8765",
    ) as client:
        path = "/api/library/pick-folder"
        token = client.get("/api/session").json()["token"]
        assert client.get(path).status_code == 405
        assert client.post(path).status_code == 403
        assert (
            client.post(
                path, headers={"Origin": "https://external.test", "X-Session-Token": token}
            ).status_code
            == 403
        )
        chooser.assert_not_called()
        headers = {"Origin": "http://127.0.0.1:8765", "X-Session-Token": token}
        assert client.post(path, headers=headers).json() == {"path": str(chosen)}
        assert client.post(path, headers=headers).json() == {"path": None}
        assert client.post(path, headers=headers).status_code == 409
        assert client.get("/api/library").json()["library"] is None
        assert not chosen.exists() and not (tmp_path / "prefs.json").exists()
