"""Main light (all zones, scenes) and the 7 nebula zones."""
from __future__ import annotations

from typing import Any

from homeassistant.components.light import (
    ATTR_BRIGHTNESS, ATTR_EFFECT, ATTR_RGB_COLOR, ColorMode, LightEntity, LightEntityFeature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import H6095ConfigEntry, protocol as p
from .const import ZONES
from .entity import H6095Entity
from .hub import H6095Hub


async def async_setup_entry(hass: HomeAssistant, entry: H6095ConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    hub = entry.runtime_data
    async_add_entities([MainLight(hub), *(ZoneLight(hub, i) for i in range(ZONES))])


def _to_pct(b: int) -> int:
    return max(1, min(100, round(b * 100 / 255)))


def _to_255(pct: int) -> int:
    return max(0, min(255, round(pct * 255 / 100)))


class MainLight(H6095Entity, LightEntity):
    _attr_name = None
    _attr_color_mode = ColorMode.RGB
    _attr_supported_color_modes = {ColorMode.RGB}
    _attr_supported_features = LightEntityFeature.EFFECT
    _attr_assumed_state = True

    def __init__(self, hub: H6095Hub) -> None:
        super().__init__(hub, "light")
        self._attr_effect_list = list(hub.scenes)

    @property
    def is_on(self) -> bool:
        return self.hub.state["on"]

    @property
    def brightness(self) -> int:
        return _to_255(self.hub.state["brightness"])

    @property
    def rgb_color(self) -> tuple[int, int, int]:
        return tuple(self.hub.state["rgb"])

    @property
    def effect(self) -> str | None:
        return self.hub.state["effect"]

    async def async_turn_on(self, **kw: Any) -> None:
        s = self.hub.state
        out = self.hub.power_on_if_needed()
        if ATTR_BRIGHTNESS in kw:
            s["brightness"] = _to_pct(kw[ATTR_BRIGHTNESS])
            out += p.brightness(s["brightness"])
        if ATTR_RGB_COLOR in kw:
            rgb = list(kw[ATTR_RGB_COLOR])
            s["rgb"], s["effect"] = rgb, None
            for z in s["zones"]:
                z["rgb"] = list(rgb)
            out += p.color(rgb)
        if ATTR_EFFECT in kw and kw[ATTR_EFFECT] in self.hub.scenes:
            sc = self.hub.scenes[kw[ATTR_EFFECT]]
            s["effect"] = kw[ATTR_EFFECT]
            out += p.effect(sc["param"], sc["code"])
        await self.hub.async_send(out or p.power(True))

    async def async_turn_off(self, **kw: Any) -> None:
        self.hub.state["on"] = False
        self.hub.state["sleep"] = False
        await self.hub.async_send(p.power(False))


class ZoneLight(H6095Entity, LightEntity):
    """One of the 7 nebula colour zones (1-6 outer ring clockwise, 7 centre)."""

    _attr_translation_key = "zone"
    _attr_color_mode = ColorMode.RGB
    _attr_supported_color_modes = {ColorMode.RGB}
    _attr_assumed_state = True

    def __init__(self, hub: H6095Hub, idx: int) -> None:
        super().__init__(hub, f"zone_{idx + 1}")
        self._idx = idx
        self._mask = 1 << idx
        self._attr_translation_placeholders = {"n": str(idx + 1)}

    @property
    def _z(self) -> dict:
        return self.hub.state["zones"][self._idx]

    @property
    def is_on(self) -> bool:
        return self.hub.state["on"] and self._z["bri"] > 0

    @property
    def brightness(self) -> int:
        return _to_255(self._z["bri"])

    @property
    def rgb_color(self) -> tuple[int, int, int]:
        return tuple(self._z["rgb"])

    async def async_turn_on(self, **kw: Any) -> None:
        s, z = self.hub.state, self._z
        out = self.hub.power_on_if_needed()
        if ATTR_RGB_COLOR in kw:
            z["rgb"] = list(kw[ATTR_RGB_COLOR])
        # always (re)send the colour: it also brings the device back from a scene to manual mode
        out += p.color(z["rgb"], self._mask)
        s["effect"] = None
        if ATTR_BRIGHTNESS in kw:
            z["bri"] = _to_pct(kw[ATTR_BRIGHTNESS])
            out += p.zone_brightness(z["bri"], self._mask)
        elif z["bri"] == 0:
            z["bri"] = 100
            out += p.zone_brightness(100, self._mask)
        await self.hub.async_send(out)

    async def async_turn_off(self, **kw: Any) -> None:
        self._z["bri"] = 0
        await self.hub.async_send(p.zone_brightness(0, self._mask))
