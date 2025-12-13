"""Sensor platform for Servco Oil & Propane."""

from __future__ import annotations

import logging

from homeassistant.components.sensor import SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import ServcoDataUpdateCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Servco sensors from a config entry."""
    coordinator: ServcoDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]

    # Data should be available due to async_config_entry_first_refresh in __init__.py
    # But handle the case where it's not available yet
    if not coordinator.data or "tanks" not in coordinator.data:
        _LOGGER.warning("No tank data available during sensor setup, will retry on next update")
        # Create empty list for now - sensors will update when data becomes available
        async_add_entities([])
        return

    tanks = coordinator.data["tanks"]
    if not tanks:
        _LOGGER.warning("No tanks found in account data")
        async_add_entities([])
        return

    entities = [
        ServcoTankSensor(coordinator, tank_index, tank_data)
        for tank_index, tank_data in enumerate(tanks)
    ]
    
    async_add_entities(entities)
    _LOGGER.info("Created %d tank sensor(s)", len(entities))


class ServcoTankSensor(CoordinatorEntity, SensorEntity):
    """Representation of a Servco tank sensor."""

    def __init__(
        self,
        coordinator: ServcoDataUpdateCoordinator,
        tank_index: int,
        tank_data: dict,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._tank_index = tank_index
        self._tank_type = tank_data.get("type", "Tank")
        self._attr_unique_id = f"{coordinator.api._email}_tank_{tank_index}"
        self._attr_name = f"Servco {self._tank_type}"
        self._attr_native_unit_of_measurement = "gal"
        self._attr_icon = "mdi:gauge"

    @property
    def native_value(self) -> float | None:
        """Return the state of the sensor (estimated gallons remaining)."""
        data = self.coordinator.data
        if not data or "tanks" not in data:
            return None
        
        tanks = data["tanks"]
        if self._tank_index >= len(tanks):
            return None
        
        tank_data = tanks[self._tank_index]
        return tank_data.get("estimated_gallons")

    @property
    def extra_state_attributes(self) -> dict[str, str | float | None]:
        """Return additional state attributes."""
        data = self.coordinator.data
        if not data or "tanks" not in data:
            return {}
        
        tanks = data["tanks"]
        if self._tank_index >= len(tanks):
            return {}
        
        tank_data = tanks[self._tank_index]
        
        return {
            "location": tank_data.get("location"),
            "percentage_filled": tank_data.get("percentage"),
            "estimated_gallons_remaining": tank_data.get("estimated_gallons"),
            "estimated_next_delivery": tank_data.get("estimated_next_delivery"),
            "ownership": tank_data.get("ownership"),
            "last_delivery": tank_data.get("last_delivery"),
            "tank_size_gallons": tank_data.get("tank_size"),
            "tank_type": tank_data.get("type"),
            "price_per_gallon": tank_data.get("price_per_gallon"),
        }

