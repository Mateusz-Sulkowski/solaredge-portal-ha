"""DataUpdateCoordinator for SolarEdge Portal."""
from __future__ import annotations

import logging
from datetime import timedelta
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .api import AuthError, ConnectionFailed, SolarEdgePortalClient
from .const import (
    ALERTS_PATH, COMM_PATH, DEFAULT_SCAN_INTERVAL, DOMAIN, ENERGY_PATH, EQUIPMENT_PATH, LIVE_POWER_PATH,
)
from .parser import (
    ParseError, energy_by_day_kwh, energy_total_kwh, parse_alerts, parse_equipment,
    parse_live_power, parse_status,
)

_LOGGER = logging.getLogger(__name__)


class SolarEdgePortalCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, client: SolarEdgePortalClient, site_id: str) -> None:
        super().__init__(hass, _LOGGER, name=DOMAIN, update_interval=DEFAULT_SCAN_INTERVAL, config_entry=entry)
        self.client = client
        self.site_id = site_id

    async def _step(self, data: dict[str, Any], label: str, path: str, fn) -> None:
        """Fetch + parse one endpoint; a failure only drops that group of sensors."""
        raw = await self.client.async_get(path)
        if raw is None:
            return
        try:
            fn(data, raw)
        except ParseError as err:
            _LOGGER.error("%s (%s)", err, label)

    async def _async_update_data(self) -> dict[str, Any]:
        sid = self.site_id
        today = dt_util.now().date()
        d = lambda x: x.isoformat()  # noqa: E731
        energy = lambda unit, a, b: ENERGY_PATH.format(site_id=sid, unit=unit, start=a, end=b)  # noqa: E731
        data: dict[str, Any] = {}

        def daily(data: dict, raw: Any) -> None:
            by_day = energy_by_day_kwh(raw)
            data["energy_today_kwh"] = by_day.get(d(today), 0.0)
            if d(today - timedelta(days=1)) in by_day:
                data["energy_yesterday_kwh"] = by_day[d(today - timedelta(days=1))]

        def total(key: str):
            return lambda data, raw: data.__setitem__(key, energy_total_kwh(raw))

        try:
            await self._step(data, "live-power", LIVE_POWER_PATH.format(site_id=sid), lambda x, r: x.update(parse_live_power(r)))
            await self._step(data, "communication", COMM_PATH.format(site_id=sid), lambda x, r: x.update(parse_status(r)))
            await self._step(data, "alerts", ALERTS_PATH.format(site_id=sid), lambda x, r: x.update(parse_alerts(r)))
            await self._step(data, "energy daily", energy("days", d(today - timedelta(days=1)), d(today)), daily)
            await self._step(data, "energy month", energy("days", d(today.replace(day=1)), d(today)), total("energy_month_kwh"))
            await self._step(data, "energy year", energy("months", d(today.replace(month=1, day=1)), d(today)), total("energy_year_kwh"))
            await self._step(data, "energy lifetime", energy("years", "2000-01-01", d(today)), total("energy_lifetime_kwh"))
            await self._step(data, "equipment", EQUIPMENT_PATH.format(site_id=sid), lambda x, r: x.update(parse_equipment(r)))
        except AuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except ConnectionFailed as err:
            raise UpdateFailed(f"Błąd połączenia z portalem: {err}") from err

        if not data:
            raise UpdateFailed("Portal nie zwrócił żadnych danych (portal zmienił format?)")
        return data
