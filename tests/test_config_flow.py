"""Tests for config flow."""

from __future__ import annotations

import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.loader import Integration, Manifest

from custom_components.servco import DOMAIN
import custom_components.servco  # noqa: F401  # pylint: disable=unused-import, W0611
from custom_components.servco.config_flow import (
    CannotConnect,
    InvalidAuth,
    InvalidCookies,
)
from custom_components.servco.const import (
    COOKIES_FILE,
    DEFAULT_SCAN_INTERVAL,
)


@pytest.fixture
def mock_validate_input():
    """Mock the validate_input function."""
    with patch(
        "custom_components.servco.config_flow.validate_input", new_callable=AsyncMock
    ) as mock:
        # Configure the mock to return the return_value when awaited
        def configure_mock_return(value):
            """Configure mock to return value when called."""

            async def async_return(*args, **kwargs):
                return value

            mock.side_effect = async_return
            mock.return_value = value

        mock.configure_mock = configure_mock_return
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
    # aiohttp is imported inside validate_input, so we need to patch it there
    with patch("aiohttp.ClientSession") as mock_session_class:
        # Create a mock session that properly closes
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_session.close = AsyncMock()
        mock_session.cookie_jar = MagicMock()
        mock_session.cookie_jar.__iter__ = MagicMock(return_value=iter([]))

        # Create mock responses with proper status codes
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.headers = MagicMock()
        mock_response.headers.get = MagicMock(return_value="")
        mock_response.headers.__getitem__ = MagicMock(return_value="")
        mock_response.headers.__iter__ = MagicMock(return_value=iter([]))
        mock_response.cookies = MagicMock()
        mock_response.text = AsyncMock(return_value="<html></html>")

        # Set up context managers for get/post
        mock_get_context = MagicMock()
        mock_get_context.__aenter__ = AsyncMock(return_value=mock_response)
        mock_get_context.__aexit__ = AsyncMock(return_value=False)
        mock_session.get = MagicMock(return_value=mock_get_context)

        mock_post_context = MagicMock()
        mock_post_context.__aenter__ = AsyncMock(return_value=mock_response)
        mock_post_context.__aexit__ = AsyncMock(return_value=False)
        mock_session.post = MagicMock(return_value=mock_post_context)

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
    # Verify description is shown
    assert "description" in result or "description_placeholders" in result


async def test_form_user_with_email_password(
    hass: HomeAssistant, mock_validate_input
) -> None:
    """Test form submission with email and password."""
    # Mock cookies file path
    cookies_file_path = (
        Path(__file__).parent.parent / "custom_components" / "servco" / COOKIES_FILE
    )
    mock_validate_input.return_value = {
        "title": "Servco (test@example.com)",
        "cookies_file": str(cookies_file_path),
    }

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
    assert "cookies_file" in result2["data"]
    assert "cookies_json" not in result2["data"]  # Should be removed after saving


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


async def test_form_auth_required(hass: HomeAssistant, mock_validate_input) -> None:
    """Test we handle missing auth (neither email/password nor cookies)."""
    # validate_input should not be called if auth is missing
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            # Neither email/password nor cookies provided
        },
    )

    assert result2["type"] == "form"
    assert result2["errors"]["base"] == "auth_required"
    # Should have field-level errors indicating what's required
    assert "email" in result2["errors"] or "cookies_json" in result2["errors"]
    # validate_input should not have been called
    mock_validate_input.assert_not_called()


async def test_form_with_cookies_json(hass: HomeAssistant, mock_validate_input) -> None:
    """Test form submission with cookies JSON."""
    cookies_file_path = (
        Path(__file__).parent.parent / "custom_components" / "servco" / COOKIES_FILE
    )
    mock_validate_input.return_value = {
        "title": "Servco (Cookie Auth)",
        "cookies_file": str(cookies_file_path),
    }

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )

    result2 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "cookies_json": '{"__RequestVerificationToken": "test-token"}',
            "scan_interval": DEFAULT_SCAN_INTERVAL,
        },
    )
    await hass.async_block_till_done()

    assert result2["type"] == "create_entry"
    assert result2["title"] == "Servco (Cookie Auth)"
    assert "cookies_file" in result2["data"]
    assert "cookies_json" not in result2["data"]  # Should be removed after saving
    assert result2["data"]["scan_interval"] == DEFAULT_SCAN_INTERVAL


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
    assert result2["errors"] == {
        "base": "invalid_cookies",
        "cookies_json": "invalid_json",
    }


async def test_form_default_scan_interval(
    hass: HomeAssistant, mock_validate_input
) -> None:
    """Test that default scan interval is used when not provided."""
    cookies_file_path = (
        Path(__file__).parent.parent / "custom_components" / "servco" / COOKIES_FILE
    )
    mock_validate_input.return_value = {
        "title": "Servco (test@example.com)",
        "cookies_file": str(cookies_file_path),
    }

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
    assert "cookies_file" in result2["data"]
