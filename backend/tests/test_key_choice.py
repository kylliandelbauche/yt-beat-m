"""One or two keys: the beatmaker first, the audio to decide or to complete."""

import json

import pytest
from test_audio_analysis import add, library, read  # noqa: F401
from yt_beat_m.key_choice import choose, settle_keys
from yt_beat_m.key_refresh import refresh_missing_keys
from yt_beat_m.metadata import MetadataUpdate, correct_metadata

TEXT, SHOP, AUDIO = "explicit_text", "marketplace", "audio_analysis"


@pytest.mark.parametrize(
    ("published", "ranking", "expected"),
    [
        ([], [], []),
        ([], ["D minor", "F major", "A minor"], [("D minor", AUDIO), ("F major", AUDIO)]),
        ([("F minor", TEXT)], [], [("F minor", TEXT)]),
        ([("F minor", TEXT)], ["F minor", "C minor"], [("F minor", TEXT)]),
        ([("F minor", TEXT)], ["C minor", "F minor"], [("F minor", TEXT), ("C minor", AUDIO)]),
        # Two spellings of one key are one proposal, whatever their source.
        ([("Bb minor", TEXT), ("A# minor", SHOP)], ["A# minor"], [("Bb minor", TEXT)]),
        # A contradiction shows both; without analysis the YouTube text stays first.
        (
            [("Ab minor", TEXT), ("Bb minor", SHOP)],
            ["C major", "A# minor", "G# minor"],
            [("Bb minor", SHOP), ("Ab minor", TEXT)],
        ),
        ([("E minor", TEXT), ("E major", SHOP)], [], [("E minor", TEXT), ("E major", SHOP)]),
    ],
)
def test_order_of_the_proposals(published, ranking, expected):
    assert choose(published, ranking) == expected


def settle(library, identity, *shop):  # noqa: F811
    with library.catalog() as c:
        settle_keys(c, identity, list(shop) or None)
    _, key, sources = read(library, identity)
    return key, sources["musical_key"], sources.get("second_key", {}).get("value")


def test_a_contradiction_can_be_settled_again_without_losing_a_key(library):  # noqa: F811
    identity = add(library, {"musical_key": TEXT}, musical_key="E minor")
    assert settle(library, identity, "E major") == ("E minor", TEXT, "E major")
    with library.catalog() as c:
        row = c.execute("SELECT field_provenance FROM beats WHERE id=?", (identity,)).fetchone()
        sources = json.loads(row[0]) | {AUDIO: {"state": "done", "ranking": ["E major"]}}
        c.execute("UPDATE beats SET field_provenance=? WHERE id=?", (json.dumps(sources), identity))
    for _ in range(2):
        assert settle(library, identity, "E major") == ("E major", SHOP, "E minor")
    correct_metadata(library, identity, MetadataUpdate(musical_key="C major"))
    assert settle(library, identity, "E major")[:2] == ("C major", "manual")


def test_two_keys_in_the_youtube_text_are_both_proposed(library):  # noqa: F811
    identity = add(library, description="Key: F minor / G minor")
    assert refresh_missing_keys(library)["updated"] == 1
    assert settle(library, identity) == ("F minor", TEXT, "G minor")
