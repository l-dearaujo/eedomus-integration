"""Helpers to map eedomus usages to Home Assistant entity classes."""

from __future__ import annotations

import unicodedata
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass


def normalize_label(value: Any) -> str:
    """Normalize a label for accent-insensitive matching."""
    text = unicodedata.normalize("NFKD", str(value or ""))
    return "".join(char for char in text if not unicodedata.combining(char)).lower()


def binary_sensor_device_class(
    peripheral: dict[str, Any],
) -> BinarySensorDeviceClass | None:
    """Return a Home Assistant binary-sensor class for known eedomus usages."""
    usage_id = str(peripheral.get("usage_id", ""))
    usage_name = normalize_label(peripheral.get("usage_name", ""))
    name = normalize_label(peripheral.get("name", ""))

    labels = f"{usage_name} {name}"
    if any(label in labels for label in ("porte", "door")):
        return BinarySensorDeviceClass.DOOR
    if usage_id == "11" or any(
        label in labels for label in ("fenetre", "window")
    ):
        return BinarySensorDeviceClass.WINDOW
    if usage_id == "27" or any(
        label in f"{usage_name} {name}" for label in ("fumee", "smoke")
    ):
        return BinarySensorDeviceClass.SMOKE
    return None


def is_climate_peripheral(
    peripheral: dict[str, Any], values: list[dict[str, Any]]
) -> bool:
    """Identify eedomus thermostat setpoints with numeric selectable targets."""
    labels = " ".join(
        (
            normalize_label(peripheral.get("usage_name", "")),
            normalize_label(peripheral.get("name", "")),
        )
    )
    if str(peripheral.get("usage_id", "")) != "0" or "thermostat" not in labels:
        return False

    return any(_as_float(option.get("value")) is not None for option in values)


def thermostat_values(values: list[dict[str, Any]]) -> list[tuple[float, str]]:
    """Return numeric thermostat targets and their original API values."""
    result: list[tuple[float, str]] = []
    for option in values:
        number = _as_float(option.get("value"))
        if number is not None:
            result.append((number, str(option.get("value"))))
    return result


def _as_float(value: Any) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def is_switch_peripheral(
    peripheral: dict[str, Any], values: list[dict[str, Any]]
) -> bool:
    """Identify eedomus on/off actuators that should be Home Assistant switches."""
    if binary_sensor_device_class(peripheral) is not None:
        return False

    usage_id = str(peripheral.get("usage_id", ""))
    labels = " ".join(
        (
            normalize_label(peripheral.get("usage_name", "")),
            normalize_label(peripheral.get("name", "")),
        )
    )
    likely_switch = usage_id == "2" or any(
        label in labels
        for label in (
            "appareil electrique",
            "interrupteur",
            "prise",
            "switch",
            "plug",
        )
    )
    return (
        likely_switch
        and _find_switch_option(values, turn_on=True) is not None
        and _find_switch_option(values, turn_on=False) is not None
    )


def switch_option(
    values: list[dict[str, Any]], turn_on: bool
) -> dict[str, Any] | None:
    """Find the API value that means on or off."""
    return _find_switch_option(values, turn_on)


def switch_is_on(
    peripheral: dict[str, Any], values: list[dict[str, Any]]
) -> bool | None:
    """Read an on/off state from the eedomus value and its description."""
    current = peripheral.get("last_value", peripheral.get("value"))
    current_text = normalize_label(peripheral.get("last_value_text", ""))
    text_state = _switch_label_state(current_text)
    if text_state is not None:
        return text_state

    for option in values:
        if str(option.get("value")) == str(current):
            state = _switch_label_state(normalize_label(option.get("description", "")))
            if state is not None:
                return state

    raw_value = str(current).strip().lower()
    if raw_value in ("0", "0.0"):
        return False
    if raw_value in ("100", "100.0"):
        return True
    return None


def _find_switch_option(
    values: list[dict[str, Any]], turn_on: bool
) -> dict[str, Any] | None:
    for option in values:
        state = _switch_label_state(normalize_label(option.get("description", "")))
        if state is turn_on:
            return option

    fallback_value = "100" if turn_on else "0"
    return next(
        (option for option in values if str(option.get("value")) == fallback_value),
        None,
    )


def _switch_label_state(label: str) -> bool | None:
    if label in {"on", "marche", "allume", "allumee", "active", "actif"}:
        return True
    if label in {"off", "arret", "eteint", "eteinte", "desactive", "inactif"}:
        return False
    return None


def is_control_peripheral(peripheral: dict[str, Any]) -> bool:
    """Return true only for list usages that are known to represent actuators."""
    if binary_sensor_device_class(peripheral) is not None:
        return False

    usage_id = str(peripheral.get("usage_id", ""))
    if usage_id in {"2", "38", "111"}:
        return True

    labels = " ".join(
        (
            normalize_label(peripheral.get("usage_name", "")),
            normalize_label(peripheral.get("name", "")),
        )
    )
    return any(
        label in labels
        for label in (
            "thermostat",
            "chauffage",
            "heating",
            "appareil electrique",
            "interrupteur",
            "switch",
            "prise",
            "plug",
            "eclairage",
            "lumiere",
            "light",
            "lamp",
            "volet",
            "shutter",
            "store",
        )
    )


def binary_sensor_is_on(
    peripheral: dict[str, Any], values: list[dict[str, Any]]
) -> bool | None:
    """Translate the current eedomus list value to an active/inactive state."""
    current = peripheral.get("last_value", peripheral.get("value"))
    current_text = normalize_label(peripheral.get("last_value_text", ""))

    if current_text:
        state = _state_from_label(current_text)
        if state is not None:
            return state

    for option in values:
        if str(option.get("value")) == str(current):
            state = _state_from_label(normalize_label(option.get("description", "")))
            if state is not None:
                return state

    raw_value = str(current).strip().lower()
    if raw_value in ("0", "0.0", "false", "off"):
        return False
    if raw_value in ("1", "1.0", "100", "100.0", "true", "on"):
        return True
    return None


def _state_from_label(label: str) -> bool | None:
    """Map common eedomus value labels to an active state."""
    if any(
        word in label
        for word in (
            "ouvert",
            "open",
            "alarme",
            "alarm",
            "detecte",
            "detected",
            "arrachement",
            "tamper",
        )
    ):
        return True
    if any(
        word in label
        for word in (
            "ferme",
            "closed",
            "ok",
            "normal",
            "off",
            "clear",
            "aucune",
            "non detecte",
        )
    ):
        return False
    return None
