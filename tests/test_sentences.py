"""The custom sentences file shipped for AI agent setups."""

from __future__ import annotations

from pathlib import Path

import yaml
from hassil import Intents, recognize_best

from custom_components.ha_voice_music_match.const import INTENT_MUSIC_MATCH_PLAY

SENTENCES = (
    Path(__file__).parent.parent
    / "custom_components/ha_voice_music_match/custom_sentences/en/music_match.yaml"
)


def _load() -> dict:
    return yaml.safe_load(SENTENCES.read_text(encoding="utf-8"))


def test_sentences_send_play_requests_to_music_match() -> None:
    data = _load()
    data["expansion_rules"] = {"the": "the", **data.get("expansion_rules", {})}
    data["lists"] |= {
        "media_class": {"values": [{"in": "album", "out": "album"}]},
        "area": {"values": ["Bedroom"]},
        "name": {"values": ["Speaker"]},
    }

    result = recognize_best("play the album gaza grass in the bedroom", Intents.from_dict(data))

    assert result is not None
    assert result.intent.name == INTENT_MUSIC_MATCH_PLAY
    assert result.entities["search_query"].value == "gaza grass"
    assert result.entities["area"].value == "Bedroom"


def test_sentences_give_the_intent_a_reply() -> None:
    """Home Assistant picks the reply by intent name, so the built-in one is not used."""
    responses = _load()["responses"]["intents"]

    assert set(responses) == {INTENT_MUSIC_MATCH_PLAY}
    assert "default" in responses[INTENT_MUSIC_MATCH_PLAY]
