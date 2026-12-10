"""Layer, sound and setting switches."""
from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import H6095ConfigEntry, protocol as p
from .const import ENABLE_FADES, TIMER_SLOTS
from .entity import H6095Entity
from .hub import H6095Hub

LAYERS = ("nebula", "stars", "firefly", "twinkle")
# key -> sub-command of 33 30
SETTINGS = {"bt_pairing": 2, "pair_voice": 3, "dnd": 4, "dreamview_laser": 7}


async def async_setup_entry(hass: HomeAssistant, entry: H6095ConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    hub = entry.runtime_data
    async_add_entities([*(LayerSwitch(hub, k) for k in LAYERS), SoundSwitch(hub),
                        *(SettingSwitch(hub, k, sub) for k, sub in SETTINGS.items()),
                        *(TimerSwitch(hub, i) for i in range(TIMER_SLOTS)),
                        *((FadeSwitch(hub, k) for k in ("sleep", "wake", "fade_sound", "fade_color"))
                          if ENABLE_FADES else ())])


class _Base(H6095Entity, SwitchEntity):
    # plain toggles: the state shown is the last one Home Assistant sent
    _attr_assumed_state = False

    def __init__(self, hub: H6095Hub, key: str) -> None:
        super().__init__(hub, key)
        self._key = key
        self._attr_translation_key = key

    @property
    def is_on(self) -> bool:
        return bool(self.hub.state[self._key])

    async def async_turn_on(self, **kw: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kw: Any) -> None:
        await self._set(False)

    async def _set(self, on: bool) -> None:
        raise NotImplementedError


class LayerSwitch(_Base):
    async def _set(self, on: bool) -> None:
        self.hub.state[self._key] = on
        self.hub.state["effect"] = None
        await self.hub.async_send(self.hub.layers_packet())


class SoundSwitch(_Base):
    def __init__(self, hub: H6095Hub) -> None:
        super().__init__(hub, "playing")

    async def _set(self, on: bool) -> None:
        self.hub.state["playing"] = on
        await self.hub.async_send(p.sound(on, self.hub.state["track"]))


class SettingSwitch(_Base):
    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, hub: H6095Hub, key: str, sub: int) -> None:
        super().__init__(hub, key)
        self._sub = sub

    async def _set(self, on: bool) -> None:
        self.hub.state[self._key] = on
        await self.hub.async_send(p.setting(self._sub, on))


class TimerSwitch(H6095Entity, SwitchEntity):
    """Enable/disable one of the 4 on-device timers."""

    # a plain toggle: the timer state is what Home Assistant last programmed
    _attr_assumed_state = False
    _attr_translation_key = "timer"

    def __init__(self, hub: H6095Hub, slot: int) -> None:
        super().__init__(hub, f"timer_{slot + 1}")
        self._slot = slot
        self._attr_translation_placeholders = {"n": str(slot + 1)}

    @property
    def is_on(self) -> bool:
        return bool(self.hub.state["timers"][self._slot]["enabled"])

    async def async_turn_on(self, **kw: Any) -> None:
        self.hub.state["timers"][self._slot]["enabled"] = True
        await self.hub.async_send(self.hub.timer_packets(self._slot))

    async def async_turn_off(self, **kw: Any) -> None:
        self.hub.state["timers"][self._slot]["enabled"] = False
        await self.hub.async_send(self.hub.timer_packets(self._slot))


class FadeSwitch(H6095Entity, SwitchEntity):
    """Sleep fade (starts now), wake-up fade (scheduled) and their two options."""

    _attr_assumed_state = False

    def __init__(self, hub: H6095Hub, key: str) -> None:
        super().__init__(hub, key)
        self._key = key
        self._attr_translation_key = key
        if key.startswith("fade_"):
            self._attr_entity_category = EntityCategory.CONFIG

    @property
    def is_on(self) -> bool:
        return bool(self.hub.state[self._key])

    async def _set(self, on: bool) -> None:
        s = self.hub.state
        s[self._key] = on
        if self._key == "sleep":
            out = (self.hub.power_on_if_needed() if on else []) + self.hub.sleep_packet()
        elif self._key == "wake":
            out = self.hub.wake_packet()
        else:  # options: resend whatever is armed
            out = self.hub.wake_packet() if s["wake"] else []
        if out:
            await self.hub.async_send(out)
        else:
            self.async_write_ha_state()

    async def async_turn_on(self, **kw: Any) -> None:
        await self._set(True)

    async def async_turn_off(self, **kw: Any) -> None:
        await self._set(False)
