"""Pytest configuration and fixtures."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from homeassistant.core import HomeAssistant

# pytest-homeassistant-custom-component provides the 'hass' fixture automatically
# The integration needs to be in the custom_components directory for it to be found


@pytest.fixture
def mock_hass():
    """Create a mock Home Assistant instance."""
    hass = MagicMock(spec=HomeAssistant)
    hass.data = {}
    hass.config.config_dir = "/config"
    return hass


@pytest.fixture
def mock_session():
    """Create a mock aiohttp session."""
    session = AsyncMock()
    session.cookie_jar = MagicMock()
    return session


@pytest.fixture
def mock_api(mock_session):
    """Create a mock ServcoAPI instance."""
    from custom_components.servco.api import ServcoAPI

    api = ServcoAPI(
        email="test@example.com",
        password="testpass",
        session=mock_session,
    )
    return api
