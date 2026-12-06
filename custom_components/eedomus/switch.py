"""Switches for eedomus on/off actuators."""

from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchDeviceClass, SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .classifier import is_switch_peripheral, switch_is_on, switch_option
from .const import DOMAIN
from .coordinator import EedomusCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up switches for eedomus on/off actuators."""
    coordinator: EedomusCoordinator = hass.data[DOMAIN][entry.entry_id]
    added_peripherals: set[str] = set()

    def add_new_entities() -> None:
        entities = [
            EedomusSwitch(coordinator, peripheral_id)
            for peripheral_id, peripheral in coordinator.data["peripherals"].items()
            if peripheral_id not in added_peripherals
            and is_switch_peripheral(
                peripheral,
                coordinator.data["value_lists"].get(peripheral_id, []),
            )
        ]
        added_peripherals.update(entity._peripheral_id for entity in entities)
        if entities:
            async_add_entities(entities)

    add_new_entities()
    entry.async_on_unload(coordinator.async_add_listener(add_new_entities))


class EedomusSwitch(CoordinatorEntity[EedomusCoordinator], SwitchEntity):
    """Expose an eedomus on/off actuator as a Home Assistant switch."""

    _attr_has_entity_name = True
    _attr_device_class = SwitchDeviceClass.OUTLET

    def __init__(self, coordinator: EedomusCoordinator, peripheral_id: str) -> None:
        super().__init__(coordinator)
        self._peripheral_id = peripheral_id
        self._attr_unique_id = peripheral_id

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
    def is_on(self) -> bool:
        return switch_is_on(self._peripheral, self._values) is True

    @property
    def available(self) -> bool:
        return super().available and switch_is_on(self._peripheral, self._values) is not None

    @property
    def device_info(self) -> DeviceInfo:
        peripheral = self._peripheral
        return DeviceInfo(
            identifiers={(DOMAIN, self._peripheral_id)},
            name=str(peripheral.get("name", self._peripheral_id)),
            manufacturer="eedomus",
            suggested_area=str(peripheral["room_name"]) if peripheral.get("room_name") else None,
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        """Send the eedomus option corresponding to On."""
        option = switch_option(self._values, turn_on=True)
        if option is None:
            return
        await self.coordinator.api.async_set_value(
            self._peripheral_id, str(option["value"])
        )
        await self.coordinator.async_request_refresh()

    async def async_turn_off(self, **kwargs: Any) -> None:
        """Send the eedomus option corresponding to Off."""
        option = switch_option(self._values, turn_on=False)
        if option is None:
            return
        await self.coordinator.api.async_set_value(
            self._peripheral_id, str(option["value"])
        )
        await self.coordinator.async_request_refresh()
