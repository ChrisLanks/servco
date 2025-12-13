"""Config flow for Servco Oil & Propane integration."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult
from homeassistant.exceptions import HomeAssistantError
import homeassistant.helpers.config_validation as cv

from . import DOMAIN
from .api import ServcoAPI, ServcoAuthenticationError, ServcoAPIError
from .const import DEFAULT_SCAN_INTERVAL, MIN_SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)


def get_data_schema(default_scan_interval: int = DEFAULT_SCAN_INTERVAL) -> vol.Schema:
    """Get the data schema with pre-populated defaults."""
    return vol.Schema(
        {
            vol.Optional("email"): cv.string,
            vol.Optional("password"): cv.string,
            vol.Optional("cookies_json"): cv.string,  # JSON string with cookies
            vol.Optional("cookies_file"): cv.string,  # Path to JSON file with cookies
            vol.Optional(
                "scan_interval",
                default=default_scan_interval,
            ): vol.All(
                cv.positive_int,
                vol.Range(min=MIN_SCAN_INTERVAL),
            ),
        }
    )


async def validate_input(hass: HomeAssistant, data: dict[str, Any]) -> dict[str, Any]:
    """Validate the user input allows us to connect."""
    import aiohttp

    # Load cookies if provided
    cookies = None
    try:
        cookies_json = data.get("cookies_json")
        cookies_file = data.get("cookies_file")

        if cookies_file:
            # Load from file
            file_path = Path(cookies_file)
            if not file_path.is_absolute():
                # If relative, assume it's in the Home Assistant config directory
                file_path = Path(hass.config.config_dir) / file_path
            with open(file_path, "r", encoding="utf-8") as f:
                cookies = json.load(f)
            if not isinstance(cookies, dict):
                raise ValueError("Cookie file must contain a JSON object")

        if cookies_json:
            # Parse JSON string
            cookies = json.loads(cookies_json)
            if not isinstance(cookies, dict):
                raise ValueError("Cookies JSON must be an object")
    except json.JSONDecodeError as err:
        raise InvalidCookies(f"Invalid JSON in cookies: {err}") from err
    except Exception as err:
        raise InvalidCookies(f"Failed to load cookies: {err}") from err

    # Validate that either cookies or email/password are provided
    if not cookies and (not data.get("email") or not data.get("password")):
        raise InvalidAuth("Either cookies or email/password must be provided")

    async with aiohttp.ClientSession() as session:
        email = data.get("email")
        password = data.get("password")
        api = ServcoAPI(email, password, session, cookies=cookies)
        try:
            if cookies:
                # Test cookies by trying to fetch tank data
                await api.get_tank_data()
            else:
                # Test login
                await api.login()
        except ServcoAuthenticationError as err:
            raise InvalidAuth from err
        except ServcoAPIError as err:
            raise CannotConnect from err

    # Return info that will be stored in the config entry
    title = f"Servco ({email})" if email else "Servco (Cookie Auth)"
    return {"title": title}


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Servco Oil & Propane."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        if user_input is None:
            # Use default scan interval - the schema will pre-populate it
            return self.async_show_form(
                step_id="user",
                data_schema=get_data_schema(DEFAULT_SCAN_INTERVAL),
                description_placeholders={
                    "info": "Enter either email/password OR cookies (JSON string or file path). "
                    'Cookies format: {".AspNet.ApplicationCookie": "value", ...}',
                    "default_interval": str(DEFAULT_SCAN_INTERVAL),
                    "min_interval": str(MIN_SCAN_INTERVAL),
                },
            )

        errors = {}

        try:
            info = await validate_input(self.hass, user_input)
        except CannotConnect:
            errors["base"] = "cannot_connect"
        except InvalidAuth:
            errors["base"] = "invalid_auth"
        except InvalidCookies:
            errors["base"] = "invalid_cookies"
        except Exception:  # pylint: disable=broad-except
            _LOGGER.exception("Unexpected exception")
            errors["base"] = "unknown"
        else:
            # Ensure scan_interval is set to default if not provided
            if (
                "scan_interval" not in user_input
                or user_input.get("scan_interval") is None
            ):
                user_input["scan_interval"] = DEFAULT_SCAN_INTERVAL
            return self.async_create_entry(title=info["title"], data=user_input)

        # Preserve user input for scan_interval if provided, otherwise use default
        scan_interval = (
            user_input.get("scan_interval", DEFAULT_SCAN_INTERVAL)
            if user_input
            else DEFAULT_SCAN_INTERVAL
        )
        return self.async_show_form(
            step_id="user", data_schema=get_data_schema(scan_interval), errors=errors
        )


class CannotConnect(HomeAssistantError):
    """Error to indicate we cannot connect."""


class InvalidAuth(HomeAssistantError):
    """Error to indicate there is invalid auth."""


class InvalidCookies(HomeAssistantError):
    """Error to indicate cookies are invalid."""
