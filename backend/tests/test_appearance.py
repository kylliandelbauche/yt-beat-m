import json

import pytest
from fastapi.testclient import TestClient
from yt_beat_m.app import create_app
from yt_beat_m.library_manager import LibraryManager

ORIGIN = "http://127.0.0.1:8765"
CHOICE = {
    "theme": "ocean",
    "mode": "dark",
    "colors": {"ocean": {"light": {}, "dark": {"accent": "#ff8800"}}},
}


def client_for(tmp_path):
    return TestClient(
        create_app(frontend=tmp_path, preferences=tmp_path / "prefs.json"), base_url=ORIGIN
    )


def headers(client):
    return {"Origin": ORIGIN, "X-Session-Token": client.get("/api/session").json()["token"]}


def test_theme_survives_a_restart_and_keeps_other_preferences(tmp_path):
    preferences = tmp_path / "prefs.json"
    preferences.write_text(json.dumps({"trim_leading_silence": False}))
    with client_for(tmp_path) as client:
        assert client.get("/api/appearance").json() == {"appearance": None}
        assert client.put("/api/appearance", json=CHOICE).status_code == 403
        saved = client.put("/api/appearance", json=CHOICE, headers=headers(client))
        assert saved.json() == {"appearance": CHOICE}
    with client_for(tmp_path) as client:
        assert client.get("/api/appearance").json() == {"appearance": CHOICE}
        assert client.get("/api/import-settings").json() == {"trim_leading_silence": False}
        assert client.get("/api/library").json() == {"library": None, "error": None}


def test_choosing_a_library_keeps_the_theme(tmp_path):
    with client_for(tmp_path) as client:
        client.put("/api/appearance", json=CHOICE, headers=headers(client))
    manager = LibraryManager(tmp_path / "prefs.json")
    manager.select(str(tmp_path / "library"), create=True)
    try:
        assert manager.appearance() == CHOICE
    finally:
        manager.close()


@pytest.mark.parametrize(
    "change",
    [
        {"mode": "auto"},
        {"theme": "../etc"},
        {"colors": {"ocean": {"dark": {"accent": "red"}}}},
        {"colors": {"ocean": {"dark": {"border": "#ffffff"}}}},
    ],
)
def test_invalid_theme_is_refused(tmp_path, change):
    with client_for(tmp_path) as client:
        response = client.put("/api/appearance", json=CHOICE | change, headers=headers(client))
        assert response.status_code == 422
        assert client.get("/api/appearance").json() == {"appearance": None}


@pytest.mark.parametrize("saved", ["blue", {"theme": "ocean"}, {**CHOICE, "mode": 3}])
def test_damaged_theme_is_ignored(tmp_path, saved):
    preferences = tmp_path / "prefs.json"
    preferences.write_text(json.dumps({"appearance": saved}))
    assert LibraryManager(preferences).appearance() is None
