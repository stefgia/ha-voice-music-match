"""The play tool offered to AI conversation agents."""

from __future__ import annotations

from typing import Any

from homeassistant.components.llm import LLMTools
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import intent
from homeassistant.helpers.llm import LLM_API_ASSIST, IntentTool, LLMContext

from .const import DOMAIN, INTENT_MUSIC_MATCH_PLAY

TOOL_NAME = f"{DOMAIN}__play_music"

TOOL_DESCRIPTION = (
    "Plays music from the library: an artist, album, song or playlist. "
    "Pass the name as heard; it is corrected against the library."
)

# Small models put the title in name, or invent a floor, when offered those slots.
PARAMETER_DESCRIPTIONS = {
    "search_query": "The artist, album, song or playlist name, as the user said it.",
    "media_class": "artist, album, track or playlist, if the user said which.",
    "area": "The room to play in, only if the user named one.",
}

PROMPT = (
    f"To play music by name, call {TOOL_NAME}. "
    "Do not search for the music first. "
    "If it asks whether the user meant another name, ask the user and, "
    f"if they agree, call {TOOL_NAME} again with that name."
)


@callback
def async_get_tools(
    hass: HomeAssistant, llm_context: LLMContext, api_id: str
) -> LLMTools | None:
    """Offer the play tool while Music Match is loaded."""
    if api_id != LLM_API_ASSIST:
        return None
    handler = next(
        (h for h in intent.async_get(hass) if h.intent_type == INTENT_MUSIC_MATCH_PLAY),
        None,
    )
    if handler is None:
        return None
    tool = IntentTool(TOOL_NAME, handler)
    tool.description = TOOL_DESCRIPTION
    tool.parameters = _music_and_room_only(tool.parameters)
    tool.integration = DOMAIN
    return LLMTools(tools=[tool], prompt=PROMPT)


def _music_and_room_only(schema: Any) -> Any:
    """The intent's schema cut to the music and the room, with descriptions."""
    return type(schema)(
        {
            type(key)(str(key), description=PARAMETER_DESCRIPTIONS[str(key)]): value
            for key, value in schema.schema.items()
            if str(key) in PARAMETER_DESCRIPTIONS
        }
    )
