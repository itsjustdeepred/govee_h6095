"""Config flow: optional IP, otherwise LAN discovery."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST

from .const import CONF_DEVICE, DOMAIN
from .hub import async_discover


class H6095ConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            host = (user_input.get(CONF_HOST) or "").strip() or None
            try:
                info = await async_discover(self.hass, host)
            except OSError:
                info = None
                errors["base"] = "port_in_use"
            if info:
                await self.async_set_unique_id(info["device"])
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title="Star Light Projector",
                    data={CONF_HOST: info["ip"], CONF_DEVICE: info["device"],
                          "wifiVersionSoft": info.get("wifiVersionSoft"),
                          "bleVersionSoft": info.get("bleVersionSoft")},
                )
            errors.setdefault("base", "cannot_connect")
        return self.async_show_form(
            step_id="user", data_schema=vol.Schema({vol.Optional(CONF_HOST): str}), errors=errors)
