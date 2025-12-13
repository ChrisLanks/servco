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
    try:
        coordinator: ServcoDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
        _LOGGER.info("Setting up sensors for entry: %s", entry.entry_id)
        _LOGGER.debug("Coordinator data type: %s", type(coordinator.data))
        _LOGGER.debug("Coordinator data: %s", coordinator.data)

        # Ensure we have fresh data - refresh if stale or missing
        try:
            if coordinator.is_data_stale():
                _LOGGER.info("Data is stale or missing, refreshing now")
                await coordinator.async_request_refresh()
            else:
                _LOGGER.debug("Data is fresh, using existing data")
        except Exception as err:
            _LOGGER.warning("Error checking data staleness, proceeding anyway: %s", err)

        # Get tanks from data
        tanks = []
        if coordinator.data and "tanks" in coordinator.data:
            tanks = coordinator.data["tanks"] or []
        _LOGGER.info(
            "Found %d tank(s) in coordinator data. Coordinator.data type: %s",
            len(tanks),
            type(coordinator.data),
        )

        # Always create at least one sensor
        # If we have tanks, create sensors for all of them
        # If no tanks yet, create a placeholder that will update when data arrives
        if not tanks:
            _LOGGER.warning(
                "No tank data available yet. Creating placeholder sensor that will update when data becomes available."
            )
            # Create one placeholder sensor - it will show as unavailable until data arrives
            # When data arrives, the sensor will automatically update via CoordinatorEntity
            entities = [ServcoTankSensor(coordinator, 0)]
        else:
            # Create sensors for each tank found
            entities = [
                ServcoTankSensor(coordinator, tank_index)
                for tank_index in range(len(tanks))
            ]
            _LOGGER.debug(
                "Creating sensors for tanks: %s",
                [t.get("type", "Unknown") for t in tanks],
            )

        try:
            async_add_entities(entities, update_before_add=True)
            _LOGGER.info(
                "Created %d tank sensor(s) with unique_ids: %s",
                len(entities),
                [e._attr_unique_id for e in entities],
            )
        except Exception as err:
            _LOGGER.error(
                "Error adding sensors: %s. Entities: %s",
                err,
                [e._attr_unique_id for e in entities],
                exc_info=True,
            )
            raise

        # If we created a placeholder and data becomes available later, the sensor will update automatically
        # CoordinatorEntity handles this - sensors update when coordinator.data changes
    except Exception as err:
        _LOGGER.error(
            "Error setting up sensors for entry %s: %s",
            entry.entry_id,
            err,
            exc_info=True,
        )
        raise


class ServcoTankSensor(CoordinatorEntity, SensorEntity):
    """Representation of a Servco tank sensor."""

    def __init__(
        self,
        coordinator: ServcoDataUpdateCoordinator,
        tank_index: int,
    ) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._tank_index = tank_index
        email = coordinator.api._email or "servco"
        self._attr_unique_id = f"{email}_tank_{tank_index}"
        # Name will be set from data when available
        self._attr_name = f"Servco Tank {tank_index + 1}"
        self._attr_native_unit_of_measurement = "gal"
        self._attr_icon = "mdi:gauge"
        self._attr_available = False  # Will be True when data is available

    @property
    def native_value(self) -> float | None:
        """Return the state of the sensor (estimated gallons remaining)."""
        data = self.coordinator.data
        if not data or "tanks" not in data:
            self._attr_available = False
            _LOGGER.debug("Sensor %s: No data available", self._attr_name)
            return None

        tanks = data["tanks"]
        if not tanks or self._tank_index >= len(tanks):
            self._attr_available = False
            _LOGGER.debug(
                "Sensor %s: Tank index %d out of range (tanks: %d)",
                self._attr_name,
                self._tank_index,
                len(tanks) if tanks else 0,
            )
            return None

        tank_data = tanks[self._tank_index]
        # Update name from data if available
        if tank_data.get("type"):
            self._attr_name = f"Servco {tank_data.get('type', 'Tank')}"
        self._attr_available = True
        gallons = tank_data.get("estimated_gallons")
        _LOGGER.debug(
            "Sensor %s (unique_id=%s): gallons=%s, percentage=%s, available=%s",
            self._attr_name,
            self._attr_unique_id,
            gallons,
            tank_data.get("percentage"),
            self._attr_available,
        )
        return gallons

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
