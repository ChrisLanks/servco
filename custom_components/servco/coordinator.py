"""Data update coordinator for Servco Oil & Propane."""

from __future__ import annotations

import logging
from datetime import datetime, timedelta

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import ServcoAPI, ServcoAPIError
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


class ServcoDataUpdateCoordinator(DataUpdateCoordinator):
    """Class to manage fetching Servco data."""

    def __init__(
        self,
        hass: HomeAssistant,
        api: ServcoAPI,
        scan_interval: int = DEFAULT_SCAN_INTERVAL,
    ) -> None:
        """Initialize."""
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=scan_interval),
        )
        self.api = api

    async def _async_update_data(self) -> dict:
        """Update data via library."""
        _LOGGER.debug(
            "Starting data update (scan_interval=%s seconds)",
            self.update_interval.total_seconds(),
        )
        try:
            # Refresh login if needed (maintain session)
            # The API will handle re-authentication if session expired
            tank_data = await self.api.get_tank_data()
            tank_count = len(tank_data.get("tanks", []))
            _LOGGER.debug(
                "Successfully fetched tank data: %s tanks found",
                tank_count,
            )
            if tank_count > 0:
                _LOGGER.debug(
                    "Tank details: %s",
                    [
                        {
                            "type": t.get("type"),
                            "gallons": t.get("estimated_gallons"),
                            "percentage": t.get("percentage"),
                        }
                        for t in tank_data.get("tanks", [])
                    ],
                )
            return tank_data
        except ServcoAPIError as err:
            _LOGGER.error("API error during data update: %s", err, exc_info=True)
            raise UpdateFailed(f"Error communicating with API: {err}") from err
        except Exception as err:
            _LOGGER.error("Unexpected error during data update: %s", err, exc_info=True)
            raise

    def is_data_stale(self) -> bool:
        """Check if data is stale based on scan interval."""
        if self.data is None:
            _LOGGER.debug("Data is stale: no data available")
            return True
        if self.last_update_success is False:
            _LOGGER.debug("Data is stale: last update failed")
            return True
        # last_update_time may not exist before first update
        last_update_time = getattr(self, "last_update_time", None)
        if last_update_time is None:
            _LOGGER.debug("Data is stale: no update time available")
            return True
        # Check if last update was more than scan_interval ago
        now = (
            datetime.now(last_update_time.tzinfo)
            if last_update_time.tzinfo
            else datetime.now()
        )
        time_since_update = now - last_update_time
        is_stale = time_since_update >= self.update_interval
        _LOGGER.debug(
            "Data staleness check: last_update=%s, time_since=%s, interval=%s, is_stale=%s",
            last_update_time,
            time_since_update,
            self.update_interval,
            is_stale,
        )
        return is_stale
