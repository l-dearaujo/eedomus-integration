"""Sensors for eedomus peripherals."""

from __future__ import annotations

from typing import Any

from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .classifier import (
    binary_sensor_device_class,
    is_climate_peripheral,
    is_switch_peripheral,
    normalize_label,
)
from .const import DOMAIN
from .coordinator import EedomusCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up eedomus peripheral sensors."""
    coordinator: EedomusCoordinator = hass.data[DOMAIN][entry.entry_id]
    added_peripherals: set[str] = set()
    added_batteries: set[str] = set()

    def add_new_entities() -> None:
        entities: list[SensorEntity] = []
        for peripheral_id, peripheral in coordinator.data["peripherals"].items():
            if (
                peripheral_id not in added_peripherals
                and binary_sensor_device_class(peripheral) is None
                and not is_climate_peripheral(
                    peripheral,
                    coordinator.data["value_lists"].get(peripheral_id, []),
                )
                and not is_switch_peripheral(
                    peripheral,
                    coordinator.data["value_lists"].get(peripheral_id, []),
                )
            ):
                entities.append(EedomusPeripheralSensor(coordinator, peripheral_id))
                added_peripherals.add(peripheral_id)
            if (
                peripheral_id not in added_batteries
                and _as_number(peripheral.get("battery")) is not None
            ):
                entities.append(EedomusBatterySensor(coordinator, peripheral_id))
                added_batteries.add(peripheral_id)
        if entities:
            async_add_entities(entities)

    add_new_entities()
    entry.async_on_unload(coordinator.async_add_listener(add_new_entities))


class EedomusPeripheralSensor(CoordinatorEntity[EedomusCoordinator], SensorEntity):
    """Expose a peripheral's current value as a sensor."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: EedomusCoordinator, peripheral_id: str) -> None:
        super().__init__(coordinator)
        self._peripheral_id = peripheral_id
        self._attr_unique_id = peripheral_id

    @property
    def _peripheral(self) -> dict[str, Any]:
        return self.coordinator.data["peripherals"][self._peripheral_id]

    @property
    def name(self) -> str | None:
        return None

    @property
    def native_value(self) -> str | int | float | None:
        value = self._peripheral.get("last_value")
        if value is None:
            value = self._peripheral.get("value")
        if value is None:
            return None
        parsed = _as_number(value)
        if parsed is not None and str(self._peripheral.get("value_type", "")).lower() == "float":
            return parsed
        text = self._peripheral.get("last_value_text")
        return str(text if text not in (None, "") else value)

    @property
    def device_class(self) -> SensorDeviceClass | None:
        """Infer common measurement classes from eedomus usage and units."""
        usage_name = normalize_label(self._peripheral.get("usage_name", ""))
        unit = str(self._peripheral.get("unit", "")).strip().lower()
        if str(self._peripheral.get("usage_id", "")) == "7" or "temperature" in usage_name:
            return SensorDeviceClass.TEMPERATURE
        if unit in ("w", "kw"):
            return SensorDeviceClass.POWER
        if unit in ("wh", "kwh"):
            return SensorDeviceClass.ENERGY
        return None

    @property
    def native_unit_of_measurement(self) -> str | None:
        unit = str(self._peripheral.get("unit", "")).strip()
        if unit:
            return unit
        if self.device_class == SensorDeviceClass.TEMPERATURE:
            return "°C"
        return None

    @property
    def state_class(self) -> SensorStateClass | None:
        device_class = self.device_class
        if device_class in (SensorDeviceClass.TEMPERATURE, SensorDeviceClass.POWER):
            return SensorStateClass.MEASUREMENT
        if device_class == SensorDeviceClass.ENERGY:
            return SensorStateClass.TOTAL_INCREASING
        return None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        attrs = {
            key: self._peripheral[key]
            for key in ("usage_name", "room_name", "last_value_change", "channel_id")
            if self._peripheral.get(key) not in (None, "")
        }
        return attrs

    @property
    def device_info(self) -> DeviceInfo:
        peripheral = self._peripheral
        return DeviceInfo(
            identifiers={(DOMAIN, self._peripheral_id)},
            name=str(peripheral.get("name", self._peripheral_id)),
            manufacturer="eedomus",
            suggested_area=str(peripheral["room_name"]) if peripheral.get("room_name") else None,
        )


def _as_number(value: Any) -> int | float | None:
    """Convert API numeric strings without turning booleans into numbers."""
    if isinstance(value, bool) or value in (None, ""):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return int(number) if number.is_integer() else number


class EedomusBatterySensor(EedomusPeripheralSensor):
    """Expose a peripheral's battery percentage."""

    _attr_native_unit_of_measurement = "%"
    _attr_icon = "mdi:battery"

    @property
    def name(self) -> str:
        return "Batterie"

    def __init__(self, coordinator: EedomusCoordinator, peripheral_id: str) -> None:
        super().__init__(coordinator, peripheral_id)
        self._attr_unique_id = f"{peripheral_id}_battery"
        self._attr_name = "Batterie"

    @property
    def native_value(self) -> int | float | None:
        return _as_number(self._peripheral.get("battery"))

    @property
    def device_class(self) -> SensorDeviceClass:
        return SensorDeviceClass.BATTERY

    @property
    def native_unit_of_measurement(self) -> str:
        return "%"

    @property
    def state_class(self) -> SensorStateClass:
        return SensorStateClass.MEASUREMENT
