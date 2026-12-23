"""Govee H6095 Star Light Projector - fully local control over the LAN API (ptReal)."""
from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ConfigEntryNotReady, ServiceValidationError
import homeassistant.helpers.config_validation as cv

from . import protocol as p
from .const import DOMAIN, PORT_LISTEN, REPEATS
from .hub import H6095Hub

PLATFORMS = [Platform.LIGHT, Platform.NUMBER, Platform.SELECT, Platform.SWITCH, Platform.TIME]

type H6095ConfigEntry = ConfigEntry[H6095Hub]

SEND_RAW = vol.Schema({vol.Required("packets"): vol.All(cv.ensure_list, [cv.string])})
SET_TIMER = vol.Schema({
    vol.Required("slot"): vol.All(vol.Coerce(int), vol.Range(min=1, max=4)),
    vol.Optional("enabled", default=True): cv.boolean,
    vol.Optional("action", default="on"): vol.In(["on", "off"]),
    vol.Required("time"): cv.time,
    vol.Optional("days"): vol.All(cv.ensure_list, [vol.In(["mon", "tue", "wed", "thu", "fri", "sat", "sun"])]),
})
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]


def _hubs(hass: HomeAssistant) -> list[H6095Hub]:
    hubs = [e.runtime_data for e in hass.config_entries.async_loaded_entries(DOMAIN)]
    if not hubs:
        raise ServiceValidationError("Govee H6095 is not loaded")
    return hubs


async def async_setup_entry(hass: HomeAssistant, entry: H6095ConfigEntry) -> bool:
    hub = H6095Hub(hass, entry)
    try:
        await hub.async_start()
    except OSError as err:
        raise ConfigEntryNotReady(f"Cannot listen on UDP port {PORT_LISTEN}: {err}") from err
    entry.runtime_data = hub
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    async def send_raw(call: ServiceCall) -> None:
        try:
            packets = [p.pkt(*bytes.fromhex(h)) for h in call.data["packets"]]
        except ValueError as err:
            raise ServiceValidationError(f"Invalid hex packet: {err}") from err
        for hub_ in _hubs(hass):
            await hub_.async_send(packets)

    async def set_timer(call: ServiceCall) -> None:
        d = call.data
        days = [DAYS.index(x) for x in d["days"]] if "days" in d else None
        packets = p.timer(
            d["slot"] - 1, d["enabled"], d["action"] == "on", d["time"].hour, d["time"].minute, days)
        rep = "daily" if days is None or len(set(days)) == 7 else next(
            (k for k, v in REPEATS.items() if v is not None and v == sorted(set(days))), "custom")
        for hub_ in _hubs(hass):
            hub_.state["timers"][d["slot"] - 1] = {
                "enabled": d["enabled"], "on": d["action"] == "on", "hour": d["time"].hour,
                "minute": d["time"].minute, "repeat": rep, "days": days}
            await hub_.async_send(packets)

    if not hass.services.has_service(DOMAIN, "send_raw"):
        hass.services.async_register(DOMAIN, "send_raw", send_raw, schema=SEND_RAW)
        hass.services.async_register(DOMAIN, "set_timer", set_timer, schema=SET_TIMER)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: H6095ConfigEntry) -> bool:
    ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if ok:
        await entry.runtime_data.async_stop()
        hass.services.async_remove(DOMAIN, "send_raw")
        hass.services.async_remove(DOMAIN, "set_timer")
    return ok
