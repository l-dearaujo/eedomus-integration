"""eedomus Home Assistant integration."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import EedomusApi
from .const import CONF_API_SECRET, CONF_API_USER, CONF_HOST, DOMAIN
from .coordinator import EedomusCoordinator

PLATFORMS = ["sensor", "binary_sensor", "switch", "climate", "select"]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up eedomus from a config entry."""
    api = EedomusApi(
        entry.data[CONF_HOST],
        entry.data[CONF_API_USER],
        entry.data[CONF_API_SECRET],
        async_get_clientsession(hass),
    )
    coordinator = EedomusCoordinator(hass, api)
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload an eedomus config entry."""
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    hass.data[DOMAIN].pop(entry.entry_id)
    return True
