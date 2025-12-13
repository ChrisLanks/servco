"""Data update coordinator for Servco Oil & Propane."""

from __future__ import annotations

import logging
from datetime import timedelta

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
        try:
            # Refresh login if needed (maintain session)
            # The API will handle re-authentication if session expired
            tank_data = await self.api.get_tank_data()
            return tank_data
        except ServcoAPIError as err:
            raise UpdateFailed(f"Error communicating with API: {err}") from err

