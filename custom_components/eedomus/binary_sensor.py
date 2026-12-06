"""Binary sensors for eedomus peripherals."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .classifier import binary_sensor_device_class, binary_sensor_is_on
from .const import DOMAIN
from .coordinator import EedomusCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up classified eedomus binary sensors."""
    coordinator: EedomusCoordinator = hass.data[DOMAIN][entry.entry_id]
    added_peripherals: set[str] = set()

    def add_new_entities() -> None:
        entities = [
            EedomusBinarySensor(coordinator, peripheral_id)
            for peripheral_id, peripheral in coordinator.data["peripherals"].items()
            if peripheral_id not in added_peripherals
            and binary_sensor_device_class(peripheral) is not None
        ]
        added_peripherals.update(entity._peripheral_id for entity in entities)
        if entities:
            async_add_entities(entities)

    add_new_entities()
    entry.async_on_unload(coordinator.async_add_listener(add_new_entities))


class EedomusBinarySensor(
    CoordinatorEntity[EedomusCoordinator], BinarySensorEntity
):
    """Expose an eedomus contact or alarm as a classified binary sensor."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: EedomusCoordinator, peripheral_id: str) -> None:
        super().__init__(coordinator)
        self._peripheral_id = peripheral_id
        self._attr_unique_id = peripheral_id
        self._attr_device_class = binary_sensor_device_class(self._peripheral)

    @property
    def _peripheral(self) -> dict[str, Any]:
        return self.coordinator.data["peripherals"][self._peripheral_id]

    @property
    def name(self) -> str | None:
        return None

    @property
    def is_on(self) -> bool | None:
        return binary_sensor_is_on(
            self._peripheral,
            self.coordinator.data["value_lists"].get(self._peripheral_id, []),
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        return {
            key: self._peripheral[key]
            for key in ("usage_name", "last_value", "last_value_text", "last_value_change")
            if self._peripheral.get(key) not in (None, "")
        }

    @property
    def device_info(self) -> DeviceInfo:
        peripheral = self._peripheral
        return DeviceInfo(
            identifiers={(DOMAIN, self._peripheral_id)},
            name=str(peripheral.get("name", self._peripheral_id)),
            manufacturer="eedomus",
            suggested_area=str(peripheral["room_name"]) if peripheral.get("room_name") else None,
        )
