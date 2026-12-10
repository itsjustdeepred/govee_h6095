"""Speeds, star brightness, volume, auto-off."""
from __future__ import annotations

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import PERCENTAGE, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import H6095ConfigEntry, protocol as p
from .const import ENABLE_FADES
from .entity import H6095Entity
from .hub import H6095Hub

# key: (min, max, step, kind)
NUMBERS = {
    "nebula_speed": (0, 100, 1, "layer"),
    "star_brightness": (1, 100, 1, "layer"),
    "firefly_speed": (0, 100, 1, "layer"),
    "twinkle_speed": (0, 100, 1, "layer"),
    "volume": (0, 100, 1, "volume"),
    "auto_off": (0, 240, 30, "auto_off"),
    "sleep_minutes": (10, 240, 5, "sleep"),
    "wake_fade": (10, 60, 5, "wake"),
    "wake_brightness": (1, 100, 1, "wake_pct"),
}


async def async_setup_entry(hass: HomeAssistant, entry: H6095ConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    async_add_entities(H6095Number(entry.runtime_data, k, *v) for k, v in NUMBERS.items()
                       if ENABLE_FADES or v[3] not in ("sleep", "wake", "wake_pct"))


class H6095Number(H6095Entity, NumberEntity):
    _attr_assumed_state = True
    _attr_mode = NumberMode.SLIDER

    def __init__(self, hub: H6095Hub, key: str, lo: int, hi: int, step: int, kind: str) -> None:
        super().__init__(hub, key)
        self._key, self._kind = key, kind
        self._attr_translation_key = key
        self._attr_native_min_value, self._attr_native_max_value, self._attr_native_step = lo, hi, step
        if kind in ("sleep", "wake"):
            self._attr_native_unit_of_measurement = UnitOfTime.MINUTES
        elif kind == "auto_off":
            self._attr_native_unit_of_measurement = UnitOfTime.MINUTES
            self._attr_entity_category = EntityCategory.CONFIG
        else:
            self._attr_native_unit_of_measurement = PERCENTAGE

    @property
    def native_value(self) -> float:
        return self.hub.state[self._key]

    async def async_set_native_value(self, value: float) -> None:
        v = int(value)
        self.hub.state[self._key] = v
        if self._kind == "layer":
            self.hub.state["effect"] = None
            out = self.hub.layers_packet()
        elif self._kind == "volume":
            out = p.volume(v)
        elif self._kind == "sleep":
            out = self.hub.sleep_packet()
        elif self._kind in ("wake", "wake_pct"):
            out = self.hub.wake_packet()
        else:
            out = p.auto_off(v)
        await self.hub.async_send(out)
