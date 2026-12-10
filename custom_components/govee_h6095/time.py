"""Time of day of the 4 on-device timers."""
from __future__ import annotations

from datetime import time

from homeassistant.components.time import TimeEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import H6095ConfigEntry
from .const import ENABLE_FADES, TIMER_SLOTS
from .entity import H6095Entity
from .hub import H6095Hub


async def async_setup_entry(hass: HomeAssistant, entry: H6095ConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    hub = entry.runtime_data
    async_add_entities([*(TimerTime(hub, i) for i in range(TIMER_SLOTS)), *([WakeTime(hub, "wake_time")] if ENABLE_FADES else [])])


class TimerTime(H6095Entity, TimeEntity):
    _attr_assumed_state = True
    _attr_translation_key = "timer_time"

    def __init__(self, hub: H6095Hub, slot: int) -> None:
        super().__init__(hub, f"timer_{slot + 1}_time")
        self._slot = slot
        self._attr_translation_placeholders = {"n": str(slot + 1)}

    @property
    def native_value(self) -> time:
        t = self.hub.state["timers"][self._slot]
        return time(t["hour"], t["minute"])

    async def async_set_value(self, value: time) -> None:
        t = self.hub.state["timers"][self._slot]
        t["hour"], t["minute"] = value.hour, value.minute
        await self.hub.async_send(self.hub.timer_packets(self._slot))


class WakeTime(H6095Entity, TimeEntity):
    """Time at which the wake-up fade reaches full brightness."""

    _attr_assumed_state = True
    _attr_translation_key = "wake_time"

    @property
    def native_value(self) -> time:
        return time(self.hub.state["wake_hour"], self.hub.state["wake_minute"])

    async def async_set_value(self, value: time) -> None:
        self.hub.state["wake_hour"], self.hub.state["wake_minute"] = value.hour, value.minute
        await self.hub.async_send(self.hub.wake_packet())
