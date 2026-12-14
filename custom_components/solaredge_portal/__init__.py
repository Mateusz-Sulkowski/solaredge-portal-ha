"""SolarEdge Portal (unofficial) integration."""
from __future__ import annotations

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant

from .api import SolarEdgePortalClient
from .const import CONF_SITE_ID, DOMAIN, PLATFORMS
from .coordinator import SolarEdgePortalCoordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    # Dedicated session with its own cookie jar (portal cookies stay separate from the rest of HA)
    session = aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar())
    try:
        client = SolarEdgePortalClient(session, entry.data[CONF_USERNAME], entry.data[CONF_PASSWORD])
        coordinator = SolarEdgePortalCoordinator(hass, entry, client, entry.data[CONF_SITE_ID])
        await coordinator.async_config_entry_first_refresh()
        hass.data.setdefault(DOMAIN, {})[entry.entry_id] = (coordinator, session)
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except BaseException:
        # Failed setup is retried by HA: do not leave the session (and entry data) behind
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
        await session.close()
        raise
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        _, session = hass.data[DOMAIN].pop(entry.entry_id)
        await session.close()
    return ok
