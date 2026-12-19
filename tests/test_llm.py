"""The play tool offered to AI conversation agents."""

from __future__ import annotations

from collections.abc import Iterator
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.components.homeassistant.exposed_entities import async_expose_entity
from homeassistant.components.media_player.intent import MediaSearchAndPlayHandler
from homeassistant.core import Context, HomeAssistant
from homeassistant.helpers.llm import LLM_API_ASSIST, LLMContext, ToolInput

from custom_components.ha_voice_music_match.llm import async_get_tools

from .conftest import PLAYER, setup_integration

pytestmark = pytest.mark.usefixtures("fake_library", "player")

TOOL = "ha_voice_music_match__play_music"


def _context(assistant: str | None = "conversation") -> LLMContext:
    return LLMContext(
        platform="test", context=Context(), language="en", assistant=assistant, device_id=None
    )


@pytest.fixture
def builtin() -> Iterator[AsyncMock]:
    mock = AsyncMock(side_effect=lambda intent_obj: intent_obj.create_response())
    with patch.object(MediaSearchAndPlayHandler, "async_handle", mock):
        yield mock


async def test_offers_the_play_tool_to_the_assist_api(hass: HomeAssistant) -> None:
    await setup_integration(hass)

    tools = async_get_tools(hass, _context(), LLM_API_ASSIST)

    assert tools is not None
    assert [tool.name for tool in tools.tools] == [TOOL]
    assert TOOL in tools.prompt


async def test_offers_nothing_to_other_apis(hass: HomeAssistant) -> None:
    await setup_integration(hass)

    assert async_get_tools(hass, _context(), "some_other_api") is None


async def test_offers_nothing_without_an_assistant(hass: HomeAssistant) -> None:
    """Without one, target matching treats every player as exposed."""
    await setup_integration(hass)

    assert async_get_tools(hass, _context(assistant=None), LLM_API_ASSIST) is None


async def test_offers_nothing_when_no_player_is_exposed(hass: HomeAssistant) -> None:
    await setup_integration(hass)
    async_expose_entity(hass, "conversation", PLAYER, False)

    assert async_get_tools(hass, _context(), LLM_API_ASSIST) is None


async def test_offers_nothing_once_unloaded(hass: HomeAssistant) -> None:
    entry = await setup_integration(hass)
    assert await hass.config_entries.async_unload(entry.entry_id)

    assert async_get_tools(hass, _context(), LLM_API_ASSIST) is None


async def test_tool_asks_only_for_the_music_and_the_room(hass: HomeAssistant) -> None:
    """Small models put the title in name or invent a floor when offered those slots."""
    await setup_integration(hass)

    tool = async_get_tools(hass, _context(), LLM_API_ASSIST).tools[0]

    assert {str(key) for key in tool.parameters.schema} == {"search_query", "media_class", "area"}


async def test_tool_corrects_the_name_before_playing(
    hass: HomeAssistant, builtin: AsyncMock
) -> None:
    await setup_integration(hass)
    tool = async_get_tools(hass, _context(), LLM_API_ASSIST).tools[0]

    await tool.async_call(
        hass, ToolInput(tool_name=TOOL, tool_args={"search_query": "Gaza Grass"}), _context()
    )

    assert builtin.await_args.args[0].slots["search_query"]["value"] == "Gangstagrass"
