"""The Servco Oil & Propane integration."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .api import ServcoAPI
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN
from .coordinator import ServcoDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR]


def load_cookies_from_entry(entry: ConfigEntry, hass: HomeAssistant) -> dict[str, str] | None:
    """Load cookies from config entry (either JSON string or file path)."""
    cookies_json = entry.data.get("cookies_json")
    cookies_file = entry.data.get("cookies_file")
    
    if cookies_file:
        # Load from file
        try:
            file_path = Path(cookies_file)
            if not file_path.is_absolute():
                # If relative, assume it's in the Home Assistant config directory
                file_path = Path(hass.config.config_dir) / file_path
            with open(file_path, "r", encoding="utf-8") as f:
                cookies = json.load(f)
            if isinstance(cookies, dict):
                return cookies
            raise ValueError("Cookie file must contain a JSON object")
        except Exception as err:
            _LOGGER.error("Failed to load cookies from file: %s", err)
            return None
    
    if cookies_json:
        # Parse JSON string
        try:
            cookies = json.loads(cookies_json)
            if isinstance(cookies, dict):
                return cookies
            raise ValueError("Cookies JSON must be an object")
        except json.JSONDecodeError as err:
            _LOGGER.error("Invalid JSON in cookies: %s", err)
            return None
    
    return None


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Servco from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    # Create aiohttp session
    session = aiohttp.ClientSession()

    # Load cookies if provided
    cookies = load_cookies_from_entry(entry, hass)

    # Create API client
    api = ServcoAPI(
        entry.data.get("email"),
        entry.data.get("password"),
        session,
        cookies=cookies,
    )

    # Get scan interval from config or use default
    scan_interval = entry.data.get("scan_interval", DEFAULT_SCAN_INTERVAL)

    # Create coordinator
    coordinator = ServcoDataUpdateCoordinator(hass, api, scan_interval)

    # Fetch initial data so we have data when entities are added
    await coordinator.async_config_entry_first_refresh()

    hass.data[DOMAIN][entry.entry_id] = coordinator

    # Set up platforms
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        coordinator: ServcoDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
        # Close the aiohttp session
        await coordinator.api._session.close()
        hass.data[DOMAIN].pop(entry.entry_id)

    return unload_ok

