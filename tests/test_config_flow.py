"""Tests for config flow."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResult
from homeassistant.loader import Integration, Manifest

from custom_components.servco import DOMAIN
import custom_components.servco  # noqa: F401
from custom_components.servco.config_flow import (
    CannotConnect,
    ConfigFlow,
    InvalidAuth,
    InvalidCookies,
)
from custom_components.servco.const import DEFAULT_SCAN_INTERVAL, MIN_SCAN_INTERVAL


@pytest.fixture
def mock_validate_input():
    """Mock the validate_input function."""
    with patch("custom_components.servco.config_flow.validate_input") as mock:
        yield mock


@pytest.fixture(autouse=True)
async def register_integration(hass: HomeAssistant):
    """Register the servco integration for testing."""
    manifest_path = (
        Path(__file__).parent.parent / "custom_components" / "servco" / "manifest.json"
    )
    with open(manifest_path, encoding="utf-8") as f:
        manifest_data = json.load(f)

    # Create Manifest object from dict
    manifest = Manifest(manifest_data)

    integration = Integration(
        hass,
        "custom_components.servco",  # pkg_path must be the full module path
        Path(__file__).parent.parent / "custom_components" / "servco",
        manifest,
    )
    hass.data.setdefault("custom_components", {})[DOMAIN] = integration

    # The ConfigFlow class is already imported at the top and uses domain=DOMAIN
    # which should auto-register it. The integration module is also imported at the top
    # to ensure it's fully loaded, which may trigger config flow registration.

    yield


@pytest.fixture(autouse=True)
def mock_aiohttp_session():
    """Mock aiohttp.ClientSession to prevent unclosed session warnings."""
    from unittest.mock import AsyncMock, MagicMock

    # aiohttp is imported inside validate_input, so we need to patch it there
    with patch("aiohttp.ClientSession") as mock_session_class:
        # Create a mock session that properly closes
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_session.close = AsyncMock()
        mock_session.cookie_jar = MagicMock()
        mock_session.get = MagicMock()
        mock_session.post = MagicMock()
        # Make ClientSession() return the mock session
        mock_session_class.return_value = mock_session
        yield mock_session


async def test_form_user(hass: HomeAssistant, mock_validate_input) -> None:
    """Test we get the form."""
    mock_validate_input.return_value = {"title": "Servco (test@example.com)"}

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] == "form"
    assert result.get("errors") is None or result.get("errors") == {}


async def test_form_user_with_email_password(
    hass: HomeAssistant, mock_validate_input
) -> None:
    """Test form submission with email and password."""
    mock_validate_input.return_value = {"title": "Servco (test@example.com)"}

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "email": "test@example.com",
            "password": "testpass",
            "scan_interval": DEFAULT_SCAN_INTERVAL,
        },
    )
    await hass.async_block_till_done()

    assert result2["type"] == "create_entry"
    assert result2["title"] == "Servco (test@example.com)"
    assert result2["data"]["email"] == "test@example.com"
    assert result2["data"]["password"] == "testpass"
    assert result2["data"]["scan_interval"] == DEFAULT_SCAN_INTERVAL


async def test_form_invalid_auth(hass: HomeAssistant, mock_validate_input) -> None:
    """Test we handle invalid auth."""
    mock_validate_input.side_effect = InvalidAuth

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "email": "test@example.com",
            "password": "wrongpass",
        },
    )

    assert result2["type"] == "form"
    assert result2["errors"] == {"base": "invalid_auth"}


async def test_form_cannot_connect(hass: HomeAssistant, mock_validate_input) -> None:
    """Test we handle cannot connect error."""
    mock_validate_input.side_effect = CannotConnect

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "email": "test@example.com",
            "password": "testpass",
        },
    )

    assert result2["type"] == "form"
    assert result2["errors"] == {"base": "cannot_connect"}


async def test_form_invalid_cookies(hass: HomeAssistant, mock_validate_input) -> None:
    """Test we handle invalid cookies."""
    mock_validate_input.side_effect = InvalidCookies

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "cookies_json": "invalid json",
        },
    )

    assert result2["type"] == "form"
    assert result2["errors"] == {"base": "invalid_cookies"}


async def test_form_default_scan_interval(
    hass: HomeAssistant, mock_validate_input
) -> None:
    """Test that default scan interval is used when not provided."""
    mock_validate_input.return_value = {"title": "Servco (test@example.com)"}

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "email": "test@example.com",
            "password": "testpass",
            # scan_interval not provided
        },
    )
    await hass.async_block_till_done()

    assert result2["type"] == "create_entry"
    assert result2["data"]["scan_interval"] == DEFAULT_SCAN_INTERVAL
