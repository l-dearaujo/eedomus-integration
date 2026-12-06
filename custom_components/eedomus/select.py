"""Select entities for list-valued eedomus peripherals."""

from __future__ import annotations

from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .classifier import (
    is_climate_peripheral,
    is_control_peripheral,
    is_switch_peripheral,
)
from .const import DOMAIN
from .coordinator import EedomusCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up selectors for list peripherals with known values."""
    coordinator: EedomusCoordinator = hass.data[DOMAIN][entry.entry_id]
    added_peripherals: set[str] = set()

    def add_new_entities() -> None:
        entities = [
            EedomusListSelect(coordinator, peripheral_id)
            for peripheral_id, peripheral in coordinator.data["peripherals"].items()
            if peripheral_id not in added_peripherals
            and str(peripheral.get("value_type", "")).lower() == "list"
            and is_control_peripheral(peripheral)
            and not is_climate_peripheral(
                peripheral,
                coordinator.data["value_lists"].get(peripheral_id, []),
            )
            and not is_switch_peripheral(
                peripheral,
                coordinator.data["value_lists"].get(peripheral_id, []),
            )
            and coordinator.data["value_lists"].get(peripheral_id)
        ]
        added_peripherals.update(entity._peripheral_id for entity in entities)
        if entities:
            async_add_entities(entities)

    add_new_entities()
    entry.async_on_unload(coordinator.async_add_listener(add_new_entities))


class EedomusListSelect(CoordinatorEntity[EedomusCoordinator], SelectEntity):
    """Allow choosing one of the values defined for a list peripheral."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: EedomusCoordinator, peripheral_id: str) -> None:
        super().__init__(coordinator)
        self._peripheral_id = peripheral_id
        self._attr_unique_id = f"{peripheral_id}_select"

    @property
    def _peripheral(self) -> dict[str, Any]:
        return self.coordinator.data["peripherals"][self._peripheral_id]

    @property
    def _values(self) -> list[dict[str, Any]]:
        return self.coordinator.data["value_lists"].get(self._peripheral_id, [])

    @property
    def name(self) -> str | None:
        return None

    @property
    def options(self) -> list[str]:
        return [
            str(value.get("description", value.get("value", "")))
            for value in self._values
            if value.get("description", value.get("value")) is not None
        ]

    @property
    def current_option(self) -> str | None:
        current = self._peripheral.get("last_value", self._peripheral.get("value"))
        for value in self._values:
            if str(value.get("value")) == str(current):
                return str(value.get("description", value.get("value")))
        return None

    @property
    def device_info(self) -> DeviceInfo:
        peripheral = self._peripheral
        return DeviceInfo(
            identifiers={(DOMAIN, self._peripheral_id)},
            name=str(peripheral.get("name", self._peripheral_id)),
            manufacturer="eedomus",
            suggested_area=str(peripheral["room_name"]) if peripheral.get("room_name") else None,
        )

    async def async_select_option(self, option: str) -> None:
        """Set the raw value associated with the selected label."""
        selected = next(
            (
                value
                for value in self._values
                if str(value.get("description", value.get("value", ""))) == option
            ),
            None,
        )
        if selected is None:
            return
        await self.coordinator.api.async_set_value(
            self._peripheral_id, str(selected["value"])
        )
        await self.coordinator.async_request_refresh()
