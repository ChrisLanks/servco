"""Tests for integration setup."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from custom_components.servco import DOMAIN, async_setup_entry, async_unload_entry
from custom_components.servco.const import COOKIES_FILE, DEFAULT_SCAN_INTERVAL


@pytest.fixture
def mock_config_entry():
    """Create a mock config entry."""
    cookies_file_path = (
        Path(__file__).parent.parent / "custom_components" / "servco" / COOKIES_FILE
    )
    entry = MagicMock(spec=ConfigEntry)
    entry.data = {
        "email": "test@example.com",
        "password": "testpass",
        "scan_interval": DEFAULT_SCAN_INTERVAL,
        "cookies_file": str(cookies_file_path),
    }
    entry.entry_id = "test-entry-id"
    return entry


@pytest.fixture
def mock_coordinator():
    """Create a mock coordinator."""
    coordinator = AsyncMock()
    coordinator.api = MagicMock()
    coordinator.api._session = AsyncMock()
    coordinator.api._session.close = AsyncMock()
    coordinator.data = {"tanks": []}
    coordinator.async_config_entry_first_refresh = AsyncMock()
    return coordinator


@pytest.mark.asyncio
async def test_async_setup_entry(
    hass: HomeAssistant, mock_config_entry, mock_coordinator
):
    """Test async_setup_entry."""
    # Create a temporary cookies file for testing
    cookies_file_path = (
        Path(__file__).parent.parent / "custom_components" / "servco" / COOKIES_FILE
    )
    cookies_file_path.parent.mkdir(parents=True, exist_ok=True)
    test_cookies = {".AspNet.ApplicationCookie": "test-cookie-value"}
    with open(cookies_file_path, "w", encoding="utf-8") as f:
        json.dump(test_cookies, f)

    try:
        with patch(
            "custom_components.servco.aiohttp.ClientSession"
        ) as mock_session_class, patch(
            "custom_components.servco.ServcoDataUpdateCoordinator"
        ) as mock_coordinator_class, patch.object(
            hass.config_entries, "async_forward_entry_setups", new_callable=AsyncMock
        ) as mock_forward:
            mock_session = AsyncMock()
            # Ensure the session can be used as an async context manager
            mock_session.__aenter__ = AsyncMock(return_value=mock_session)
            mock_session.__aexit__ = AsyncMock(return_value=False)
            mock_session.close = AsyncMock()
            mock_session.cookie_jar = MagicMock()
            mock_session_class.return_value = mock_session
            mock_coordinator_class.return_value = mock_coordinator

            result = await async_setup_entry(hass, mock_config_entry)

            assert result is True
            assert DOMAIN in hass.data
            assert mock_config_entry.entry_id in hass.data[DOMAIN]
            mock_coordinator.async_config_entry_first_refresh.assert_called_once()
            mock_forward.assert_called_once()

            # Ensure session is not closed during setup (it's closed during unload)
            mock_session.close.assert_not_called()
    finally:
        # Clean up test cookies file
        if cookies_file_path.exists():
            cookies_file_path.unlink()


@pytest.mark.asyncio
async def test_async_unload_entry(
    hass: HomeAssistant, mock_config_entry, mock_coordinator
):
    """Test async_unload_entry."""
    hass.data[DOMAIN] = {mock_config_entry.entry_id: mock_coordinator}

    with patch.object(
        hass.config_entries, "async_unload_platforms", new_callable=AsyncMock
    ) as mock_unload:
        mock_unload.return_value = True

        result = await async_unload_entry(hass, mock_config_entry)

        assert result is True
        assert mock_config_entry.entry_id not in hass.data[DOMAIN]
        mock_coordinator.api._session.close.assert_called_once()
