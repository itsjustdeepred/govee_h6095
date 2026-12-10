"""White-noise track."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import H6095ConfigEntry, protocol as p
from .const import ENABLE_FADES, REPEATS, TIMER_SLOTS, TRACKS
from .entity import H6095Entity


async def async_setup_entry(hass: HomeAssistant, entry: H6095ConfigEntry,
                            async_add_entities: AddConfigEntryEntitiesCallback) -> None:
    hub = entry.runtime_data
    async_add_entities([TrackSelect(hub, "track"),
                        *(TimerSelect(hub, i, "action") for i in range(TIMER_SLOTS)),
                        *(TimerSelect(hub, i, "repeat") for i in range(TIMER_SLOTS)),
                        *([WakeRepeat(hub, "wake_repeat")] if ENABLE_FADES else [])])


class TrackSelect(H6095Entity, SelectEntity):
    """Selecting a track also starts playing it."""

    _attr_assumed_state = True
    _attr_translation_key = "track"
    _attr_options = TRACKS

    @property
    def current_option(self) -> str | None:
        t = self.hub.state["track"]
        return TRACKS[t - 1] if 1 <= t <= len(TRACKS) else None

    async def async_select_option(self, option: str) -> None:
        t = TRACKS.index(option) + 1
        self.hub.state["track"], self.hub.state["playing"] = t, True
        await self.hub.async_send(p.sound(True, t))


class TimerSelect(H6095Entity, SelectEntity):
    """Action (turn on / turn off) or repetition of one on-device timer."""

    _attr_assumed_state = True

    def __init__(self, hub, slot: int, kind: str) -> None:
        super().__init__(hub, f"timer_{slot + 1}_{kind}")
        self._slot, self._kind = slot, kind
        self._attr_translation_key = f"timer_{kind}"
        self._attr_translation_placeholders = {"n": str(slot + 1)}
        self._attr_options = ["on", "off"] if kind == "action" else [*REPEATS, "custom"]

    @property
    def current_option(self) -> str | None:
        t = self.hub.state["timers"][self._slot]
        return ("on" if t["on"] else "off") if self._kind == "action" else t["repeat"]

    async def async_select_option(self, option: str) -> None:
        t = self.hub.state["timers"][self._slot]
        if self._kind == "action":
            t["on"] = option == "on"
        elif option == "custom":
            return  # custom day sets come from the set_timer service
        else:
            t["repeat"] = option
        await self.hub.async_send(self.hub.timer_packets(self._slot))


class WakeRepeat(H6095Entity, SelectEntity):
    _attr_assumed_state = True
    _attr_translation_key = "wake_repeat"
    _attr_options = list(REPEATS)

    @property
    def current_option(self) -> str | None:
        return self.hub.state["wake_repeat"]

    async def async_select_option(self, option: str) -> None:
        self.hub.state["wake_repeat"] = option
        await self.hub.async_send(self.hub.wake_packet())
