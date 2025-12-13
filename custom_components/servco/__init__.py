"""The Servco Oil & Propane integration."""

from __future__ import annotations

import asyncio
import json
import logging
from pathlib import Path
from typing import Any

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant

from .api import ServcoAPI
from .const import COOKIES_FILE, DEFAULT_SCAN_INTERVAL, DOMAIN
from .coordinator import ServcoDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)

PLATFORMS: list[Platform] = [Platform.SENSOR]


def _load_cookies_sync(file_path: Path) -> dict[str, str] | None:
    """Synchronous helper to load cookies from file."""
    try:
        if not file_path.exists():
            _LOGGER.debug("Cookies file not found at %s", file_path)
            return None

        with open(file_path, "r", encoding="utf-8") as f:
            cookies = json.load(f)
        if isinstance(cookies, dict):
            _LOGGER.debug("Loaded cookies from %s", file_path)
            return cookies
        raise ValueError("Cookie file must contain a JSON object")
    except Exception as err:
        _LOGGER.error("Failed to load cookies from file %s: %s", file_path, err)
        return None


async def load_cookies_from_entry(
    entry: ConfigEntry, hass: HomeAssistant
) -> dict[str, str] | None:
    """Load cookies from the constant cookies file path."""
    # Get the cookies file path (constant location in integration directory)
    cookies_file = entry.data.get("cookies_file")
    if not cookies_file:
        # Fallback: try to find cookies file in integration directory
        integration_dir = Path(__file__).parent
        cookies_file = str(integration_dir / COOKIES_FILE)

    try:
        file_path = Path(cookies_file)
        if not file_path.is_absolute():
            # If relative, assume it's in the Home Assistant config directory
            file_path = Path(hass.config.config_dir) / file_path
        else:
            # Resolve absolute path to handle any symlinks
            file_path = file_path.resolve()

        # Run file I/O in executor to avoid blocking the event loop
        return await hass.async_add_executor_job(_load_cookies_sync, file_path)
    except Exception as err:
        _LOGGER.error("Failed to load cookies from file %s: %s", cookies_file, err)
        return None


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Servco from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    # Create aiohttp session
    session = aiohttp.ClientSession()

    # Load cookies if provided
    cookies = await load_cookies_from_entry(entry, hass)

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
    _LOGGER.debug(
        "Created coordinator: scan_interval=%s, email=%s, use_cookies=%s",
        scan_interval,
        entry.data.get("email"),
        bool(cookies),
    )

    # Store coordinator before setting up platforms so sensors can access it
    hass.data[DOMAIN][entry.entry_id] = coordinator

    # Always fetch initial data immediately on setup
    # This ensures we have data when sensors are created
    _LOGGER.info("Fetching initial data for integration setup")
    await coordinator.async_config_entry_first_refresh()
    _LOGGER.debug(
        "Initial data fetch complete: tanks=%s",
        len(coordinator.data.get("tanks", [])) if coordinator.data else 0,
    )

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
