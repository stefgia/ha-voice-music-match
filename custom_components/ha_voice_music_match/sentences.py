"""Keeps Music Match's own sentences in the config's custom_sentences folder."""

from __future__ import annotations

import asyncio
from pathlib import Path

from homeassistant.core import HomeAssistant
from homeassistant.util.hass_dict import HassKey

from .const import DOMAIN
from .settings import Settings, primary_language

_SHIPPED = Path(__file__).parent / "custom_sentences"
_FILE_NAME = f"{DOMAIN}.yaml"
_LOCK: HassKey[asyncio.Lock] = HassKey(f"{DOMAIN}_sentences_lock")


async def async_sync(hass: HomeAssistant, settings: Settings | None) -> None:
    """Install the sentences for the language, or remove them; reload if anything changed.

    Syncs run one at a time, in order, so a remove never runs before an earlier install.
    """
    language = primary_language(settings.language) if settings and settings.install_sentences else None
    root = Path(hass.config.path("custom_sentences"))
    async with hass.data.setdefault(_LOCK, asyncio.Lock()):
        write = hass.async_add_executor_job(_sync, root, language)
        try:
            changed = await asyncio.shield(write)
        except asyncio.CancelledError:
            # The thread keeps writing; hold the lock until it is done.
            await write
            raise
    if changed and hass.services.has_service("conversation", "reload"):
        await hass.services.async_call("conversation", "reload", blocking=True)


def _sync(root: Path, language: str | None) -> bool:
    """Leave only the wanted language's copy, up to date. Return whether a file changed."""
    changed = False
    wanted = root / language / _FILE_NAME if language else None
    for installed in root.glob(f"*/{_FILE_NAME}"):
        if installed != wanted:
            installed.unlink()
            changed = True
    shipped = _SHIPPED / language / _FILE_NAME if language else None
    if wanted is None or shipped is None or not shipped.is_file():
        return changed
    content = shipped.read_text(encoding="utf-8")
    if wanted.is_file() and wanted.read_text(encoding="utf-8") == content:
        return changed
    wanted.parent.mkdir(parents=True, exist_ok=True)
    wanted.write_text(content, encoding="utf-8")
    return True
