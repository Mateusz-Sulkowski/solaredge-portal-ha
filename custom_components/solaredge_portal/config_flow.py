"""Config flow for SolarEdge Portal."""
from __future__ import annotations

from typing import Any

import aiohttp
import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers.selector import TextSelector, TextSelectorConfig, TextSelectorType

from .api import AuthError, ConnectionFailed, SolarEdgePortalClient
from .const import CONF_SITE_ID, DOMAIN

PASSWORD_SELECTOR = TextSelector(
    TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="current-password")
)


class SolarEdgePortalConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._user: str = ""
        self._pass: str = ""
        self._sites: list[dict[str, str]] = []

    async def _login_and_list(self) -> list[dict[str, str]]:
        async with aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar()) as session:
            client = SolarEdgePortalClient(session, self._user, self._pass)
            await client.async_login()
            return await client.async_list_sites()

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._user, self._pass = user_input[CONF_USERNAME], user_input[CONF_PASSWORD]
            try:
                self._sites = await self._login_and_list()
            except AuthError:
                errors["base"] = "invalid_auth"
            except ConnectionFailed:
                errors["base"] = "cannot_connect"
            else:
                if len(self._sites) == 1:
                    return await self._create(self._sites[0])
                if self._sites:
                    return await self.async_step_site()
                return await self.async_step_manual()  # empty/unreadable list -> manual entry
        schema = vol.Schema({vol.Required(CONF_USERNAME): str, vol.Required(CONF_PASSWORD): PASSWORD_SELECTOR})
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_site(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            site = next(s for s in self._sites if s["id"] == user_input[CONF_SITE_ID])
            return await self._create(site)
        options = {s["id"]: f'{s["name"]} ({s["id"]})' for s in self._sites}
        return self.async_show_form(step_id="site", data_schema=vol.Schema({vol.Required(CONF_SITE_ID): vol.In(options)}))

    async def async_step_manual(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            site_id = user_input[CONF_SITE_ID].strip()
            if site_id.isdigit():
                return await self._create({"id": site_id, "name": site_id})
            errors[CONF_SITE_ID] = "invalid_site_id"
        return self.async_show_form(
            step_id="manual", data_schema=vol.Schema({vol.Required(CONF_SITE_ID): str}), errors=errors
        )

    async def _create(self, site: dict[str, str]) -> ConfigFlowResult:
        await self.async_set_unique_id(site["id"])
        self._abort_if_unique_id_configured()
        return self.async_create_entry(
            title=f'SolarEdge {site["name"]}',
            data={CONF_USERNAME: self._user, CONF_PASSWORD: self._pass, CONF_SITE_ID: site["id"]},
        )

    async def async_step_reauth(self, entry_data: dict[str, Any]) -> ConfigFlowResult:
        self._user = entry_data[CONF_USERNAME]
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            self._pass = user_input[CONF_PASSWORD]
            try:
                async with aiohttp.ClientSession(cookie_jar=aiohttp.CookieJar()) as s:
                    await SolarEdgePortalClient(s, self._user, self._pass).async_login()
            except AuthError:
                errors["base"] = "invalid_auth"
            except ConnectionFailed:
                errors["base"] = "cannot_connect"
            else:
                return self.async_update_reload_and_abort(entry, data_updates={CONF_PASSWORD: self._pass})
        return self.async_show_form(
            step_id="reauth_confirm", data_schema=vol.Schema({vol.Required(CONF_PASSWORD): PASSWORD_SELECTOR}), errors=errors
        )
