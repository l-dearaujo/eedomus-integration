"""Climate entities for eedomus thermostat setpoints."""

from __future__ import annotations

from typing import Any

from homeassistant.components.climate import (
    ClimateEntity,
    ClimateEntityFeature,
    HVACMode,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .classifier import is_climate_peripheral, thermostat_values
from .const import DOMAIN
from .coordinator import EedomusCoordinator


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up supported eedomus thermostat setpoints."""
    coordinator: EedomusCoordinator = hass.data[DOMAIN][entry.entry_id]
    added_peripherals: set[str] = set()

    def add_new_entities() -> None:
        entities = [
            EedomusClimate(coordinator, peripheral_id)
            for peripheral_id, peripheral in coordinator.data["peripherals"].items()
            if peripheral_id not in added_peripherals
            and is_climate_peripheral(
                peripheral,
                coordinator.data["value_lists"].get(peripheral_id, []),
            )
        ]
        added_peripherals.update(entity._peripheral_id for entity in entities)
        if entities:
            async_add_entities(entities)

    add_new_entities()
    entry.async_on_unload(coordinator.async_add_listener(add_new_entities))


class EedomusClimate(CoordinatorEntity[EedomusCoordinator], ClimateEntity):
    """Expose a numeric thermostat setpoint as a heat-only climate entity."""

    _attr_has_entity_name = True
    _attr_supported_features = ClimateEntityFeature.TARGET_TEMPERATURE
    _attr_native_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_icon = "mdi:thermostat"

    def __init__(self, coordinator: EedomusCoordinator, peripheral_id: str) -> None:
        super().__init__(coordinator)
        self._peripheral_id = peripheral_id
        self._attr_unique_id = peripheral_id

    @property
    def _peripheral(self) -> dict[str, Any]:
        return self.coordinator.data["peripherals"][self._peripheral_id]

    @property
    def _targets(self) -> list[tuple[float, str]]:
        return thermostat_values(
            self.coordinator.data["value_lists"].get(self._peripheral_id, [])
        )

    @property
    def name(self) -> str | None:
        return None

    @property
    def hvac_modes(self) -> list[HVACMode]:
        # The eedomus setpoint peripheral does not expose a related off/cool mode.
        return [HVACMode.HEAT]

    @property
    def hvac_mode(self) -> HVACMode:
        return HVACMode.HEAT

    @property
    def min_temp(self) -> float:
        return min((value for value, _ in self._targets), default=4.0)

    @property
    def max_temp(self) -> float:
        return max((value for value, _ in self._targets), default=28.0)

    @property
    def target_temperature_step(self) -> float:
        sorted_values = sorted({value for value, _ in self._targets})
        differences = [
            right - left
            for left, right in zip(sorted_values, sorted_values[1:])
            if right > left
        ]
        return min(differences, default=1.0)

    @property
    def native_target_temperature(self) -> float | None:
        return _as_float(self._peripheral.get("last_value"))

    @property
    def native_current_temperature(self) -> float | None:
        for peripheral in self.coordinator.data["peripherals"].values():
            if str(peripheral.get("parent_periph_id", "")) != self._peripheral_id:
                continue
            if (
                str(peripheral.get("usage_id", "")) != "7"
                and "temperature" not in str(peripheral.get("usage_name", "")).lower()
            ):
                continue
            value = _as_float(peripheral.get("last_value"))
            if value is not None and value > -100:
                return value
        return None

    @property
    def device_info(self) -> DeviceInfo:
        return DeviceInfo(
            identifiers={(DOMAIN, self._peripheral_id)},
            name=str(self._peripheral.get("name", self._peripheral_id)),
            manufacturer="eedomus",
            suggested_area=(
                str(self._peripheral["room_name"])
                if self._peripheral.get("room_name")
                else None
            ),
        )

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Send the nearest setpoint that eedomus actually supports."""
        requested = _as_float(kwargs.get("temperature"))
        if requested is None or not self._targets:
            return
        _, raw_value = min(
            self._targets, key=lambda target: abs(target[0] - requested)
        )
        await self.coordinator.api.async_set_value(self._peripheral_id, raw_value)
        await self.coordinator.async_request_refresh()


def _as_float(value: Any) -> float | None:
    """Convert a numeric API value to a float."""
    if value in (None, "") or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
