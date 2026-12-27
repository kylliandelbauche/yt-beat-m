import os
import sys

from yt_beat_m import bundled_tools, diagnostics


def test_installed_windows_tools_precede_path_and_are_inherited_without_duplicates(
    monkeypatch, tmp_path
):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sys, "executable", str(tmp_path / "engine/beat-m-engine.exe"))
    original = os.pathsep.join([str(tmp_path / "system"), str(tmp_path / "other")])
    monkeypatch.setenv("PATH", original)
    bundled_tools.configure_tools()
    expected = str(tmp_path / "engine/tools") + os.pathsep + original
    assert os.environ["PATH"] == expected
    bundled_tools.configure_tools()
    assert os.environ["PATH"] == expected
    # This alters only the engine process environment, not a registry/user PATH.
    monkeypatch.setattr(diagnostics, "command_version", lambda *_: None)
    report = diagnostics.get_diagnostics()
    assert not report["ready"]
    assert all(
        "Réinstaller" in d["hint"] and "PATH" not in d["hint"] for d in report["dependencies"]
    )


def test_frozen_mac_uses_only_its_tools_and_macos_utilities(monkeypatch, tmp_path):
    engine = tmp_path / "Beat m.app/Contents/Resources/engine"
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(sys, "executable", str(engine / "beat-m-engine"))
    monkeypatch.setenv("PATH", "/opt/homebrew/bin:/usr/local/bin")
    monkeypatch.setenv("NODE_OPTIONS", "--inspect")
    monkeypatch.setenv("NODE_PATH", "/usr/local/lib/node_modules")
    for _ in range(2):  # engine, then yt-dlp
        bundled_tools.configure_tools()
        assert os.environ["PATH"] == f"{engine.resolve() / 'tools'}:/usr/bin:/bin:/usr/sbin:/sbin"
        assert "NODE_OPTIONS" not in os.environ and "NODE_PATH" not in os.environ
    monkeypatch.setattr(diagnostics, "command_version", lambda *_: None)
    report = diagnostics.get_diagnostics()
    assert not report["ready"]
    assert all("Réinstaller" in d["hint"] for d in report["dependencies"])


def test_development_keeps_system_tools(monkeypatch):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    monkeypatch.setenv("PATH", "existing")
    bundled_tools.configure_tools()
    assert os.environ["PATH"] == "existing"
