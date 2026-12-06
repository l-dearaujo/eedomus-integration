"""Data coordinator for eedomus peripherals."""

from __future__ import annotations

import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import EedomusApi, EedomusError
from .const import DOMAIN, SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)


class EedomusCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fetch peripheral metadata and values from eedomus."""

    def __init__(self, hass: HomeAssistant, api: EedomusApi) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=SCAN_INTERVAL,
        )
        self.api = api
        self._value_lists: dict[str, list[dict[str, Any]]] = {}

    async def _async_update_data(self) -> dict[str, Any]:
        """Fetch current devices, values, and list options."""
        try:
            peripherals = await self.api.async_get_peripherals()
            characteristics = await self.api.async_get_characteristics()
            list_ids = [
                str(peripheral["periph_id"])
                for peripheral in peripherals
                if str(peripheral.get("value_type", "")).lower() == "list"
            ]
            missing_value_list_ids = [
                peripheral_id
                for peripheral_id in list_ids
                if peripheral_id not in self._value_lists
            ]
            if missing_value_list_ids:
                self._value_lists.update(
                    await self.api.async_get_value_lists(missing_value_list_ids)
                )
        except EedomusError as err:
            raise UpdateFailed("Unable to update eedomus peripherals") from err

        merged: dict[str, dict[str, Any]] = {}
        for peripheral in peripherals:
            peripheral_id = str(peripheral["periph_id"])
            merged[peripheral_id] = {
                **peripheral,
                **characteristics.get(peripheral_id, {}),
            }
        return {"peripherals": merged, "value_lists": self._value_lists}
