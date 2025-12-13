"""Tests for sensor platform."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock

import pytest
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from custom_components.servco.coordinator import ServcoDataUpdateCoordinator
from custom_components.servco.sensor import ServcoTankSensor, async_setup_entry


@pytest.fixture
def mock_coordinator():
    """Create a mock coordinator."""
    coordinator = MagicMock(spec=ServcoDataUpdateCoordinator)
    coordinator.api = MagicMock()
    coordinator.api._email = "test@example.com"
    coordinator.data = {
        "tanks": [
            {
                "type": "Oil Tank",
                "tank_size": 275,
                "location": "123 Test St, City, ST 12345",
                "percentage": 93.0,
                "estimated_gallons": 231.0,
                "estimated_next_delivery": "1/19/2026",
                "ownership": "Customer Owned",
                "last_delivery": "12/8/2025",
            }
        ]
    }
    return coordinator


@pytest.mark.asyncio
async def test_async_setup_entry(hass: HomeAssistant, mock_coordinator):
    """Test sensor setup."""
    mock_coordinator.is_data_stale = MagicMock(return_value=False)
    hass.data = {"servco": {"test-entry-id": mock_coordinator}}

    entry = MagicMock(spec=ConfigEntry)
    entry.entry_id = "test-entry-id"

    async_add_entities = MagicMock()
    async_add_entities.return_value = None

    await async_setup_entry(hass, entry, async_add_entities)

    async_add_entities.assert_called_once()
    assert len(async_add_entities.call_args[0][0]) == 1


@pytest.mark.asyncio
async def test_async_setup_entry_no_data(hass: HomeAssistant, mock_coordinator):
    """Test sensor setup when no data is available."""
    mock_coordinator.data = None
    mock_coordinator.is_data_stale = MagicMock(return_value=True)
    mock_coordinator.async_request_refresh = AsyncMock(return_value=None)
    hass.data = {"servco": {"test-entry-id": mock_coordinator}}

    entry = MagicMock(spec=ConfigEntry)
    entry.entry_id = "test-entry-id"

    async_add_entities = MagicMock()
    async_add_entities.return_value = None

    await async_setup_entry(hass, entry, async_add_entities)

    # Now we create a placeholder sensor when no data is available
    async_add_entities.assert_called_once()
    assert len(async_add_entities.call_args[0][0]) == 1


def test_sensor_native_value(mock_coordinator):
    """Test sensor native value."""
    sensor = ServcoTankSensor(mock_coordinator, 0)

    assert sensor.native_value == 231.0
    assert sensor.native_unit_of_measurement == "gal"


def test_sensor_attributes(mock_coordinator):
    """Test sensor attributes."""
    sensor = ServcoTankSensor(mock_coordinator, 0)

    attrs = sensor.extra_state_attributes

    assert attrs["location"] == "123 Test St, City, ST 12345"
    assert attrs["percentage_filled"] == 93.0
    assert attrs["estimated_gallons_remaining"] == 231.0
    assert attrs["estimated_next_delivery"] == "1/19/2026"
    assert attrs["ownership"] == "Customer Owned"
    assert attrs["last_delivery"] == "12/8/2025"
    assert attrs["tank_size_gallons"] == 275
    assert attrs["tank_type"] == "Oil Tank"
