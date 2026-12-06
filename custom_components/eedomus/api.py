"""Asynchronous client for the local eedomus API."""

from __future__ import annotations

import asyncio
import json
from typing import Any

import aiohttp
from yarl import URL


class EedomusError(Exception):
    """Base exception for eedomus API errors."""


class EedomusAuthError(EedomusError):
    """The API credentials were rejected."""


class EedomusConnectionError(EedomusError):
    """The eedomus box could not be reached."""


class EedomusApiError(EedomusError):
    """The eedomus API returned an error."""


class EedomusApi:
    """Small async wrapper around the documented eedomus HTTP API."""

    def __init__(
        self,
        host: str,
        api_user: str,
        api_secret: str,
        session: aiohttp.ClientSession,
    ) -> None:
        self.host = host.rstrip("/")
        if self.host.endswith("/api"):
            self.host = self.host[:-4]
        self.api_user = api_user
        self.api_secret = api_secret
        self.session = session

    async def request(
        self,
        request_type: str,
        action: str,
        **params: str | int,
    ) -> Any:
        """Call an eedomus API action and return its body."""
        url = URL(f"{self.host}/api/{request_type}")
        query = {
            "action": action,
            "api_user": self.api_user,
            "api_secret": self.api_secret,
            **{key: str(value) for key, value in params.items()},
        }
        try:
            async with self.session.get(
                url, params=query, timeout=aiohttp.ClientTimeout(total=15)
            ) as response:
                response.raise_for_status()
                raw_payload = await response.read()
                charset = response.charset
        except (aiohttp.ClientError, asyncio.TimeoutError) as err:
            # Never include the request URL: eedomus credentials are query parameters.
            raise EedomusConnectionError("Unable to reach the eedomus box") from err

        try:
            if charset:
                try:
                    response_text = raw_payload.decode(charset)
                except (LookupError, UnicodeDecodeError):
                    response_text = raw_payload.decode("cp1252")
            else:
                try:
                    response_text = raw_payload.decode("utf-8-sig")
                except UnicodeDecodeError:
                    # The local eedomus API may send JSON as text/html with legacy
                    # Western-European bytes and no charset in the response header.
                    response_text = raw_payload.decode("cp1252")
            payload = json.loads(response_text)
        except (UnicodeDecodeError, json.JSONDecodeError) as err:
            raise EedomusApiError("The eedomus API returned invalid JSON") from err

        if not isinstance(payload, dict) or str(payload.get("success")) != "1":
            body = payload.get("body", {}) if isinstance(payload, dict) else {}
            error_code = str(body.get("error_code", "")) if isinstance(body, dict) else ""
            if error_code == "1":
                raise EedomusAuthError("The eedomus API credentials were rejected")
            message = body.get("error_msg", "Unknown eedomus API error") if isinstance(body, dict) else "Unknown eedomus API error"
            raise EedomusApiError(str(message))

        return payload.get("body")

    async def async_validate(self) -> None:
        """Validate credentials and local API access."""
        await self.request("get", "auth.test")
        await self.async_get_peripherals()

    async def async_get_peripherals(self) -> list[dict[str, Any]]:
        """Return all peripheral metadata."""
        body = await self.request("get", "periph.list")
        peripherals = _normalize_peripherals(body)
        if peripherals is None:
            if isinstance(body, dict):
                shape = f"object with keys {', '.join(map(str, body.keys()))}"
            else:
                shape = type(body).__name__
            raise EedomusApiError(
                f"Unexpected periph.list response body ({shape})"
            )
        return peripherals

    async def async_get_characteristics(self) -> dict[str, dict[str, Any]]:
        """Return current values and characteristics for all peripherals."""
        body = await self.request("get", "periph.caract", periph_id="all")
        return _normalize_id_mapping(body)

    async def async_get_value_lists(
        self, peripheral_ids: list[str]
    ) -> dict[str, list[dict[str, Any]]]:
        """Get selectable values for list peripherals."""
        if not peripheral_ids:
            return {}
        # The API supports periph_id=all. Filter its response to list peripherals
        # discovered by periph.list, avoiding one HTTP request per device.
        body = await self.request("get", "periph.value_list", periph_id="all")
        return _normalize_value_lists(body, set(peripheral_ids))

    async def async_set_value(self, peripheral_id: str, value: str) -> None:
        """Set a peripheral value through the documented API."""
        await self.request(
            "set", "periph.value", periph_id=peripheral_id, value=value
        )


def _normalize_peripherals(body: Any) -> list[dict[str, Any]] | None:
    """Normalize the list and object forms returned by eedomus firmware versions."""
    if isinstance(body, list):
        records = body
    elif isinstance(body, dict):
        records = None
        for key in ("peripherals", "periph_list", "devices", "periph"):
            if isinstance(body.get(key), list):
                records = body[key]
                break
        if records is None and body.get("periph_id") is not None:
            records = [body]
        if records is None:
            records = [
                value
                for value in body.values()
                if isinstance(value, dict) and value.get("periph_id") is not None
            ]
            if not records and not body:
                records = []
        if records is None:
            return None
    else:
        return None

    return [
        item
        for item in records
        if isinstance(item, dict) and item.get("periph_id") is not None
    ]


def _normalize_id_mapping(body: Any) -> dict[str, dict[str, Any]]:
    """Accept the documented single-device shape and common bulk response shapes."""
    if isinstance(body, list):
        return {
            str(item["periph_id"]): item
            for item in body
            if isinstance(item, dict) and item.get("periph_id") is not None
        }
    if not isinstance(body, dict):
        return {}
    if body.get("periph_id") is not None:
        return {str(body["periph_id"]): body}
    result: dict[str, dict[str, Any]] = {}
    for key, value in body.items():
        if isinstance(value, dict):
            peripheral_id = value.get("periph_id", key)
            result[str(peripheral_id)] = value
    return result


def _normalize_value_lists(
    body: Any, requested_ids: set[str]
) -> dict[str, list[dict[str, Any]]]:
    """Normalize value_list responses without assuming one bulk JSON layout."""
    if isinstance(body, dict):
        records = [(None, body)] if "values" in body else list(body.items())
    elif isinstance(body, list):
        records = [(None, record) for record in body]
    else:
        return {}

    result: dict[str, list[dict[str, Any]]] = {}
    for fallback_id, record in records:
        if not isinstance(record, dict) or not isinstance(record.get("values"), list):
            continue
        peripheral_id = record.get("periph_id", fallback_id)
        if peripheral_id is None:
            continue
        key = str(peripheral_id)
        if key in requested_ids:
            result[key] = [value for value in record["values"] if isinstance(value, dict)]
    return result
