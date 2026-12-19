"""Music Match: find what a misheard music request meant in the library."""

from __future__ import annotations

from homeassistant.components.media_player.const import INTENT_MEDIA_SEARCH_AND_PLAY
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import intent
from homeassistant.helpers.start import async_at_started

from .const import INTENT_MUSIC_MATCH_PLAY
from .handler import MusicMatchPlayHandler, MusicMatchSearchAndPlayHandler
from .library import MusicLibrary
from .sentences import async_sync
from .settings import Settings

type MusicMatchConfigEntry = ConfigEntry[MusicLibrary]


async def async_setup_entry(hass: HomeAssistant, entry: MusicMatchConfigEntry) -> bool:
    """Load the library and take over the play intent."""
    library = MusicLibrary(hass)
    entry.runtime_data = library
    entry.async_on_unload(library.async_start())

    @callback
    def _async_take_over(_hass: HomeAssistant) -> None:
        # Wait for media_player to register the built-in handler, restored on unload.
        original = next(
            (h for h in intent.async_get(hass) if h.intent_type == INTENT_MEDIA_SEARCH_AND_PLAY),
            None,
        )
        intent.async_register(hass, MusicMatchSearchAndPlayHandler(entry))
        intent.async_register(hass, MusicMatchPlayHandler(entry))

        @callback
        def _async_hand_back() -> None:
            if original is not None:
                intent.async_register(hass, original)
            else:
                intent.async_remove(hass, INTENT_MEDIA_SEARCH_AND_PLAY)
            intent.async_remove(hass, INTENT_MUSIC_MATCH_PLAY)

        entry.async_on_unload(_async_hand_back)
        entry.async_create_background_task(
            hass, async_sync(hass, Settings.from_options(hass, entry.options)), "install sentences"
        )

    entry.async_on_unload(async_at_started(hass, _async_take_over))
    entry.async_on_unload(entry.add_update_listener(_async_options_changed))
    return True


async def _async_options_changed(hass: HomeAssistant, entry: MusicMatchConfigEntry) -> None:
    await async_sync(hass, Settings.from_options(hass, entry.options))


async def async_unload_entry(hass: HomeAssistant, entry: MusicMatchConfigEntry) -> bool:
    """Undo setup. The sentences go too, or they would route to an intent nothing handles."""
    await async_sync(hass, None)
    return True


async def async_remove_entry(hass: HomeAssistant, entry: MusicMatchConfigEntry) -> None:
    """Take the installed sentences away with the integration."""
    await async_sync(hass, None)
