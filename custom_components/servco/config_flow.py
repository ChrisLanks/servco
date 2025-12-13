"""Config flow for Servco Oil & Propane integration."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult
from homeassistant.exceptions import HomeAssistantError
import homeassistant.helpers.config_validation as cv

from . import DOMAIN
from .api import ServcoAPI, ServcoAuthenticationError, ServcoAPIError
from .const import COOKIES_FILE, DEFAULT_SCAN_INTERVAL, MIN_SCAN_INTERVAL

_LOGGER = logging.getLogger(__name__)


def _save_cookies_sync(file_path: Path, cookies: dict[str, str]) -> None:
    """Synchronous helper to save cookies to file."""
    file_path.parent.mkdir(parents=True, exist_ok=True)
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(cookies, f, indent=2)


def _load_cookies_sync(file_path: Path) -> dict[str, str] | None:
    """Synchronous helper to load cookies from file."""
    try:
        with open(file_path, "r", encoding="utf-8") as f:
            cookies = json.load(f)
        if not isinstance(cookies, dict):
            raise ValueError("Cookie file must contain a JSON object")
        return cookies
    except Exception as err:
        _LOGGER.warning("Failed to load existing cookies file: %s", err)
        return None


def get_data_schema(
    default_scan_interval: int = DEFAULT_SCAN_INTERVAL,
) -> vol.Schema:
    """Get the data schema with pre-populated defaults.

    All fields are optional in the schema - validation is done in validate_input.
    """
    return vol.Schema(
        {
            vol.Optional("email"): cv.string,
            vol.Optional("password"): cv.string,
            vol.Optional("cookies_json"): cv.string,
            vol.Optional(
                "scan_interval",
                default=default_scan_interval,
            ): vol.All(
                cv.positive_int,
                vol.Range(min=MIN_SCAN_INTERVAL),
            ),
        }
    )


def extract_cookies_from_session(session: aiohttp.ClientSession) -> dict[str, str]:
    """Extract cookies from aiohttp session cookie jar."""
    cookies_dict = {}
    for cookie in session.cookie_jar:
        cookies_dict[cookie.key] = cookie.value
    return cookies_dict


async def validate_input(_hass: HomeAssistant, data: dict[str, Any]) -> dict[str, Any]:
    """Validate the user input allows us to connect."""
    _LOGGER.debug("Validating input for config flow")
    # Determine which auth method is being used
    cookies_json = data.get("cookies_json")
    email = data.get("email")
    password = data.get("password")
    _LOGGER.debug(
        "Auth method: has_email=%s, has_password=%s, has_cookies_json=%s",
        bool(email),
        bool(password),
        bool(cookies_json),
    )

    # Validate that either cookies or email/password are provided
    has_cookies = bool(cookies_json)
    has_email_password = bool(email and password)

    if not has_cookies and not has_email_password:
        raise InvalidAuth("Either cookies or email/password must be provided")

    # Get the constant cookies file path
    cookies_dir = Path(__file__).parent
    cookies_file_path = cookies_dir / COOKIES_FILE

    # Load cookies if provided via JSON
    cookies = None
    if cookies_json:
        _LOGGER.debug("Parsing cookies from JSON input")
        try:
            # Parse JSON string
            cookies = json.loads(cookies_json)
            if not isinstance(cookies, dict):
                raise ValueError("Cookies JSON must be an object")
            _LOGGER.debug("Parsed %d cookie(s) from JSON", len(cookies))
        except json.JSONDecodeError as err:
            _LOGGER.error("Failed to parse cookies JSON: %s", err)
            raise InvalidCookies(f"Invalid JSON in cookies: {err}") from err
    elif cookies_file_path.exists():
        # Try to load existing cookies file
        cookies = await _hass.async_add_executor_job(
            _load_cookies_sync, cookies_file_path
        )
        if cookies:
            _LOGGER.info("Loaded existing cookies from %s", cookies_file_path)

    async with aiohttp.ClientSession() as session:
        api = ServcoAPI(email, password, session, cookies=cookies)
        try:
            if cookies:
                # Test cookies by trying to fetch tank data
                _LOGGER.debug("Testing cookies by fetching tank data")
                await api.get_tank_data()
                _LOGGER.debug("Cookies validated successfully")
            else:
                # Test login and extract cookies from session
                _LOGGER.debug("Testing login with email/password")
                await api.login()
                # Extract cookies from the session after successful login
                cookies = extract_cookies_from_session(session)
                _LOGGER.info("Extracted cookies from login session")
                _LOGGER.debug("Extracted %d cookie(s)", len(cookies))
        except ServcoAuthenticationError as err:
            raise InvalidAuth from err
        except ServcoAPIError as err:
            raise CannotConnect from err

        # Save cookies to the constant file path
        try:
            await _hass.async_add_executor_job(
                _save_cookies_sync, cookies_file_path, cookies
            )
            _LOGGER.info("Saved cookies to %s", cookies_file_path)
        except Exception as err:
            _LOGGER.error("Failed to save cookies to file: %s", err)
            raise InvalidCookies(f"Failed to save cookies: {err}") from err

    # Return info that will be stored in the config entry
    # Store the constant cookies file path
    result = {"title": f"Servco ({email})" if email else "Servco (Cookie Auth)"}
    result["cookies_file"] = str(cookies_file_path)
    return result


class ConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Servco Oil & Propane."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Handle the initial step."""
        errors = {}

        if user_input is None:
            # Initial form - show all fields as optional
            return self.async_show_form(
                step_id="user",
                data_schema=get_data_schema(DEFAULT_SCAN_INTERVAL),
                description_placeholders={
                    "default_interval": str(DEFAULT_SCAN_INTERVAL),
                    "min_interval": str(MIN_SCAN_INTERVAL),
                },
            )

        # Determine which fields are provided to show appropriate errors
        has_cookies = bool(user_input.get("cookies_json"))
        has_email_password = bool(
            user_input.get("email") and user_input.get("password")
        )

        # Validate required fields
        if not has_cookies and not has_email_password:
            errors["base"] = "auth_required"
            if not user_input.get("email") and not user_input.get("password"):
                errors["email"] = "required_without_cookies"
                errors["password"] = "required_without_cookies"
            if not has_cookies:
                errors["cookies_json"] = "required_without_email_password"

        if errors:
            scan_interval = (
                user_input.get("scan_interval", DEFAULT_SCAN_INTERVAL)
                if user_input
                else DEFAULT_SCAN_INTERVAL
            )
            return self.async_show_form(
                step_id="user",
                data_schema=get_data_schema(scan_interval),
                errors=errors,
            )

        try:
            info = await validate_input(self.hass, user_input)
        except CannotConnect:
            errors["base"] = "cannot_connect"
        except InvalidAuth:
            errors["base"] = "invalid_auth"
        except InvalidCookies:
            errors["base"] = "invalid_cookies"
            errors["cookies_json"] = "invalid_json"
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

            # Update user_input with cookies_file (always set to constant path)
            user_input["cookies_file"] = info["cookies_file"]
            # Remove cookies_json since we saved it to a file
            user_input.pop("cookies_json", None)

            return self.async_create_entry(title=info["title"], data=user_input)

        # Preserve user input for scan_interval if provided, otherwise use default
        scan_interval = (
            user_input.get("scan_interval", DEFAULT_SCAN_INTERVAL)
            if user_input
            else DEFAULT_SCAN_INTERVAL
        )

        return self.async_show_form(
            step_id="user",
            data_schema=get_data_schema(scan_interval),
            errors=errors,
        )


class CannotConnect(HomeAssistantError):
    """Error to indicate we cannot connect."""


class InvalidAuth(HomeAssistantError):
    """Error to indicate there is invalid auth."""


class InvalidCookies(HomeAssistantError):
    """Error to indicate cookies are invalid."""
