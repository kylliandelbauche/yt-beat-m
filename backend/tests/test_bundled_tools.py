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


def test_development_and_mac_keep_system_tools(monkeypatch):
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    monkeypatch.setenv("PATH", "existing")
    bundled_tools.configure_tools()
    assert os.environ["PATH"] == "existing"
    monkeypatch.setattr(sys, "frozen", True)
    monkeypatch.setattr(sys, "platform", "darwin")
    bundled_tools.configure_tools()
    assert os.environ["PATH"] == "existing"
