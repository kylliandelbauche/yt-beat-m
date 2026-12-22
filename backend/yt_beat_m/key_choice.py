"""One or two keys per beat: what the beatmaker publishes, then what the audio suggests."""

import json
import re

from yt_beat_m.beatmakers import provenance, source_text
from yt_beat_m.musical_keys import canonical_key, explicit_keys

PITCHES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
AUDIO = "audio_analysis"


def sound(key):
    """A# minor and Bb minor are two spellings of the same key."""
    match = re.fullmatch(r"([A-G])([#b]?) (minor|major)", canonical_key(key) or "")
    if not match:
        return key
    return (PITCHES[match[1]] + {"#": 1, "b": -1, "": 0}[match[2]]) % 12, match[3]


def choose(published, ranking):
    """Order (key, source) pairs; the audio only decides between contradictory publications."""
    unique = {}
    for key, source in published:
        unique.setdefault(sound(key), (key, source))
    order = [sound(key) for key in ranking]
    chosen = list(unique.values())
    if len(chosen) > 1 and order:
        chosen.sort(key=lambda pair: order.index(sound(pair[0])) if sound(pair[0]) in order else 99)
    if len(chosen) < 2:
        # Published first. The best estimate is second only when it differs.
        estimates = ranking[:1] if chosen else ranking[:2]
        chosen += [(key, AUDIO) for key in estimates if sound(key) not in unique]
    return chosen[:2]


def protected(row, sources) -> bool:
    """Never replace a correction, nor an old value whose origin was not recorded."""
    source = sources.get("musical_key")
    return source == "manual" or bool(row["musical_key"]) and source is None


def shop_keys(connection, row) -> list[str]:
    from yt_beat_m.marketplace import request_key

    stored = connection.execute(
        "SELECT * FROM marketplace_enrichments WHERE beat_id=?", (row["id"],)
    ).fetchone()
    if (
        not stored
        or stored["state"] != "ready"
        or stored["request_key"] != request_key(connection, row)
    ):
        return []
    proposals = json.loads(stored["result"]).get("proposals", [])
    return [p["value"] for p in proposals if p["field"] == "musical_key"]


def settle_keys(connection, identity, shop: list[str] | None = None) -> str | None:
    """Recompute both proposals from the stored sources and return the source of the first."""
    row = connection.execute("SELECT * FROM beats WHERE id=?", (identity,)).fetchone()
    sources = provenance(row)
    current, source = row["musical_key"] or None, sources.get("musical_key")
    if protected(row, sources):
        return source
    if current and source not in {"marketplace", AUDIO}:
        if canonical_key(current) is None:
            return source  # An unknown spelling was kept as is; there is nothing to compare.
        # The audio may later prefer another published key: remember this one.
        sources["source_key"] = current
    published = [(sources["source_key"], "explicit_text")] if sources.get("source_key") else []
    published += [(key, "explicit_text") for key in explicit_keys(*source_text(dict(row)))]
    shop = shop_keys(connection, row) if shop is None else shop
    if not shop and source == "marketplace" and current:
        shop = [current]
    published += [(key, "marketplace") for key in shop]
    analysis = sources.get(AUDIO)
    ranking = analysis.get("ranking") if isinstance(analysis, dict) else None
    chosen = choose(published, ranking or [])
    if not chosen:
        return source
    key, first = chosen[0]
    sources["musical_key"] = first
    sources.pop("second_key", None)
    if len(chosen) > 1:
        sources["second_key"] = {"value": chosen[1][0], "source": chosen[1][1]}
    connection.execute(
        "UPDATE beats SET musical_key=?,field_provenance=? WHERE id=?",
        (key, json.dumps(sources, ensure_ascii=False), identity),
    )
    return first
