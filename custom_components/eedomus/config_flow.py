"""Config flow for eedomus."""

from __future__ import annotations

import logging
from typing import Any
from urllib.parse import urlsplit

import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import EedomusApi, EedomusApiError, EedomusAuthError, EedomusConnectionError
from .const import CONF_API_SECRET, CONF_API_USER, DEFAULT_HOST, DOMAIN

_LOGGER = logging.getLogger(__name__)


def _normalize_host(host: str) -> str:
    """Normalize a box URL and reject unsupported schemes or paths."""
    normalized = host.strip().rstrip("/")
    if normalized.endswith("/api"):
        normalized = normalized[:-4]
    parsed = urlsplit(normalized)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("invalid_host")
    if parsed.path not in ("", "/") or parsed.query or parsed.fragment:
        raise ValueError("invalid_host")
    return normalized


async def _validate_input(hass: HomeAssistant, data: dict[str, str]) -> str:
    """Validate API credentials and return the normalized host."""
    host = _normalize_host(data[CONF_HOST])
    api = EedomusApi(
        host,
        data[CONF_API_USER].strip(),
        data[CONF_API_SECRET].strip(),
        async_get_clientsession(hass),
    )
    await api.async_validate()
    return host


class EedomusConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for eedomus."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> config_entries.FlowResult:
        """Handle the initial setup step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            try:
                host = await _validate_input(self.hass, user_input)
            except ValueError:
                errors["base"] = "invalid_host"
            except EedomusAuthError:
                errors["base"] = "invalid_auth"
            except EedomusConnectionError:
                errors["base"] = "cannot_connect"
            except EedomusApiError as err:
                # API exceptions never include the request URL or credentials.
                _LOGGER.warning("eedomus API validation failed: %s", err)
                errors["base"] = "invalid_api_response"
            else:
                await self.async_set_unique_id(host.lower())
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title="eedomus",
                    data={
                        CONF_HOST: host,
                        CONF_API_USER: user_input[CONF_API_USER].strip(),
                        CONF_API_SECRET: user_input[CONF_API_SECRET].strip(),
                    },
                )

        schema = vol.Schema(
            {
                vol.Required(CONF_HOST, default=DEFAULT_HOST): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.URL)
                ),
                vol.Required(CONF_API_USER): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.TEXT)
                ),
                vol.Required(CONF_API_SECRET): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)
