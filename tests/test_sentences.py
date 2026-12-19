"""The custom sentences Music Match ships and installs for AI agent setups."""

from __future__ import annotations

import asyncio
from pathlib import Path
import threading
from unittest.mock import patch

import pytest
import yaml
from hassil import Intents, recognize_best
from homeassistant.core import HomeAssistant, ServiceCall
from pytest_homeassistant_custom_component.common import async_mock_service

from custom_components.ha_voice_music_match import sentences
from custom_components.ha_voice_music_match.const import (
    CONF_INSTALL_SENTENCES,
    CONF_LANGUAGE,
    INTENT_MUSIC_MATCH_PLAY,
)
from custom_components.ha_voice_music_match.settings import Settings

from .conftest import setup_integration

SENTENCES = (
    Path(__file__).parent.parent
    / "custom_components/ha_voice_music_match/custom_sentences/en/ha_voice_music_match.yaml"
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


@pytest.fixture
def config_dir(hass: HomeAssistant, tmp_path: Path) -> Path:
    hass.config.config_dir = str(tmp_path)
    return tmp_path


@pytest.fixture
def reloads(hass: HomeAssistant) -> list[ServiceCall]:
    return async_mock_service(hass, "conversation", "reload")


def _installed(config_dir: Path, language: str = "en") -> Path:
    return config_dir / "custom_sentences" / language / "ha_voice_music_match.yaml"


@pytest.mark.usefixtures("fake_library", "player")
async def test_installs_the_sentences_and_reloads(
    hass: HomeAssistant, config_dir: Path, reloads: list[ServiceCall]
) -> None:
    await setup_integration(hass)

    assert _installed(config_dir).read_text(encoding="utf-8") == SENTENCES.read_text(encoding="utf-8")
    assert len(reloads) == 1


@pytest.mark.usefixtures("fake_library", "player")
async def test_replaces_an_outdated_copy(hass: HomeAssistant, config_dir: Path) -> None:
    _installed(config_dir).parent.mkdir(parents=True)
    _installed(config_dir).write_text("language: en\n", encoding="utf-8")

    await setup_integration(hass)

    assert _installed(config_dir).read_text(encoding="utf-8") == SENTENCES.read_text(encoding="utf-8")


@pytest.mark.usefixtures("fake_library", "player")
async def test_an_up_to_date_copy_is_not_reloaded(
    hass: HomeAssistant, config_dir: Path, reloads: list[ServiceCall]
) -> None:
    _installed(config_dir).parent.mkdir(parents=True)
    _installed(config_dir).write_text(SENTENCES.read_text(encoding="utf-8"), encoding="utf-8")

    await setup_integration(hass)

    assert not reloads


@pytest.mark.usefixtures("fake_library", "player")
async def test_installs_nothing_when_turned_off(hass: HomeAssistant, config_dir: Path) -> None:
    await setup_integration(hass, {CONF_INSTALL_SENTENCES: False})

    assert not _installed(config_dir).exists()


@pytest.mark.usefixtures("fake_library", "player")
async def test_turning_it_off_removes_the_sentences(hass: HomeAssistant, config_dir: Path) -> None:
    entry = await setup_integration(hass)

    hass.config_entries.async_update_entry(entry, options={CONF_INSTALL_SENTENCES: False})
    await hass.async_block_till_done()

    assert not _installed(config_dir).exists()


@pytest.mark.usefixtures("fake_library", "player")
async def test_a_language_without_sentences_installs_none(
    hass: HomeAssistant, config_dir: Path
) -> None:
    _installed(config_dir).parent.mkdir(parents=True)
    _installed(config_dir).write_text("language: en\n", encoding="utf-8")

    await setup_integration(hass, {CONF_LANGUAGE: "de"})

    assert not _installed(config_dir).exists()
    assert not _installed(config_dir, "de").exists()


@pytest.mark.usefixtures("fake_library", "player")
async def test_removing_the_integration_removes_the_sentences(
    hass: HomeAssistant, config_dir: Path
) -> None:
    entry = await setup_integration(hass)

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    assert not _installed(config_dir).exists()


@pytest.mark.usefixtures("fake_library", "player")
async def test_unloading_the_integration_removes_the_sentences(
    hass: HomeAssistant, config_dir: Path
) -> None:
    """Left behind, they would route play requests to an intent nothing handles."""
    entry = await setup_integration(hass)

    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()

    assert not _installed(config_dir).exists()


@pytest.mark.usefixtures("fake_library", "player")
async def test_other_sentence_files_are_left_alone(hass: HomeAssistant, config_dir: Path) -> None:
    own = config_dir / "custom_sentences" / "en" / "household.yaml"
    own.parent.mkdir(parents=True)
    own.write_text("language: en\n", encoding="utf-8")
    entry = await setup_integration(hass)

    await hass.config_entries.async_remove(entry.entry_id)
    await hass.async_block_till_done()

    assert own.exists()


@pytest.mark.usefixtures("fake_library", "player")
async def test_unloading_waits_for_an_install_in_progress(
    hass: HomeAssistant, config_dir: Path
) -> None:
    """An install still writing when unload starts must not leave the file behind."""
    entry = await setup_integration(hass, {CONF_INSTALL_SENTENCES: False})
    writing = threading.Event()
    write = sentences._sync

    def slow_write(root: Path, language: str | None) -> bool:
        if language:
            writing.wait(5)
        return write(root, language)

    with patch.object(sentences, "_sync", slow_write):
        hass.config_entries.async_update_entry(entry, options={CONF_INSTALL_SENTENCES: True})
        await asyncio.sleep(0)
        unload = hass.async_create_task(hass.config_entries.async_unload(entry.entry_id))
        await asyncio.sleep(0)
        writing.set()
        await unload
        await hass.async_block_till_done()

    assert not _installed(config_dir).exists()


async def test_a_cancelled_install_finishes_writing_before_a_remove(
    hass: HomeAssistant, config_dir: Path
) -> None:
    """Unload cancels the startup install, but its thread keeps writing."""
    writing = threading.Event()
    write = sentences._sync

    def slow_write(root: Path, language: str | None) -> bool:
        if language:
            writing.wait(5)
        return write(root, language)

    with patch.object(sentences, "_sync", slow_write):
        install = hass.async_create_task(sentences.async_sync(hass, Settings.from_options(hass, {})))
        await asyncio.sleep(0)
        install.cancel()
        remove = hass.async_create_task(sentences.async_sync(hass, None))
        await asyncio.sleep(0)
        writing.set()
        await remove
        with pytest.raises(asyncio.CancelledError):
            await install

    assert not _installed(config_dir).exists()
