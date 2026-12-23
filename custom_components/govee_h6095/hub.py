"""UDP transport + optimistic state for one Govee H6095."""
from __future__ import annotations

import asyncio
import base64
from datetime import timedelta
import json
import logging
import os
import socket
import time
from typing import Any, Callable

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_HOST
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import async_track_time_interval
from homeassistant.helpers.storage import Store

from . import protocol as p
from .const import CONF_DEVICE, DOMAIN, MCAST, PORT_CMD, PORT_LISTEN, PORT_SCAN, SKU, ZONES

_LOGGER = logging.getLogger(__name__)
POLL = timedelta(seconds=15)
STALE = 50  # seconds without a devStatus reply before the device is unavailable

DEFAULT_STATE: dict[str, Any] = {
    "on": False, "brightness": 100, "rgb": [255, 255, 255], "effect": None,
    "zones": [{"rgb": [255, 255, 255], "bri": 100} for _ in range(ZONES)],
    "nebula": True, "nebula_speed": 50, "stars": True, "star_brightness": 100,
    "firefly": False, "firefly_speed": 50, "twinkle": False, "twinkle_speed": 50,
    "playing": False, "track": 1, "volume": 20, "auto_off": 0,
    "timers": [{"enabled": False, "on": False, "hour": 0, "minute": 0, "repeat": "once"} for _ in range(4)],
    "sleep": False, "sleep_minutes": 30,
    "wake": False, "wake_hour": 7, "wake_minute": 0, "wake_repeat": "daily", "wake_fade": 10, "wake_brightness": 100,
    "fade_sound": False, "fade_color": False,
    "dnd": False, "pair_voice": True, "bt_pairing": False, "dreamview_laser": False,
}


def make_socket() -> socket.socket:
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(("", PORT_LISTEN))
    s.setblocking(False)
    return s


class _Proto(asyncio.DatagramProtocol):
    def __init__(self, cb: Callable[[bytes, tuple], None]) -> None:
        self._cb = cb

    def datagram_received(self, data: bytes, addr: tuple) -> None:
        self._cb(data, addr)

    def error_received(self, exc: Exception) -> None:
        _LOGGER.debug("UDP error: %s", exc)


async def async_discover(hass: HomeAssistant, host: str | None, timeout: float = 3.0) -> dict | None:
    """Find an H6095 (optionally at a given host). Returns the scan payload or None."""
    found: list[dict] = []
    alive: set[str] = set()

    def rx(data: bytes, addr: tuple) -> None:
        try:
            msg = json.loads(data)["msg"]
            cmd, d = msg["cmd"], msg["data"]
        except (ValueError, KeyError, TypeError):
            return
        if not isinstance(d, dict):
            return
        if cmd == "scan" and d.get("sku") == SKU:
            found.append(d)
        elif cmd == "devStatus":
            alive.add(addr[0])

    transport, _ = await hass.loop.create_datagram_endpoint(lambda: _Proto(rx), sock=make_socket())
    try:
        scan = json.dumps({"msg": {"cmd": "scan", "data": {"account_topic": "reserve"}}}).encode()
        for _ in range(3):
            transport.sendto(scan, (MCAST, PORT_SCAN))
            if host:
                transport.sendto(scan, (host, PORT_SCAN))
                transport.sendto(json.dumps({"msg": {"cmd": "devStatus", "data": {}}}).encode(), (host, PORT_CMD))
            await asyncio.sleep(timeout / 3)
    finally:
        transport.close()
    for d in found:
        if not host or d.get("ip") == host:
            return d
    if host and host in alive:
        return {"ip": host, "device": f"h6095-{host}", "sku": SKU}
    return None


class H6095Hub:
    """One projector: sends ptReal packets, polls devStatus, keeps assumed state."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.host: str = entry.data[CONF_HOST]
        self.device_id: str = entry.data[CONF_DEVICE]
        self.state: dict[str, Any] = json.loads(json.dumps(DEFAULT_STATE))
        self.scenes: dict[str, dict] = {}
        self._store: Store = Store(hass, 1, f"{DOMAIN}.{entry.entry_id}")
        self._listeners: set[Callable[[], None]] = set()
        self._transport: asyncio.DatagramTransport | None = None
        self._last_seen = float("-inf")
        self._shown_available = False  # what the entities were last told
        self._hold_until = 0.0  # ignore polled on/brightness right after a command
        self._unsub: Callable[[], None] | None = None

    # ------------------------------------------------------------ lifecycle
    async def async_start(self) -> None:
        saved = await self._store.async_load()
        if isinstance(saved, dict):
            for k, v in saved.items():
                if k in self.state:
                    self.state[k] = v
        self.scenes = await self.hass.async_add_executor_job(self._load_scenes)
        self._transport, _ = await self.hass.loop.create_datagram_endpoint(
            lambda: _Proto(self._rx), sock=make_socket())
        self._unsub = async_track_time_interval(self.hass, self._poll, POLL)
        self._query()
        for _ in range(10):
            if self.available:
                break
            await asyncio.sleep(0.2)

    async def async_stop(self) -> None:
        if self._unsub:
            self._unsub()
        if self._transport:
            self._transport.close()
            self._transport = None  # a query may still be scheduled
        await self._store.async_save(self.state)

    @staticmethod
    def _load_scenes() -> dict[str, dict]:
        path = os.path.join(os.path.dirname(__file__), "scenes.json")
        with open(path, encoding="utf-8") as f:
            return {s["name"]: s for s in json.load(f)}

    # ------------------------------------------------------------ transport
    @property
    def available(self) -> bool:
        return time.monotonic() - self._last_seen < STALE

    def _query(self) -> None:
        if self._transport:
            self._transport.sendto(json.dumps({"msg": {"cmd": "devStatus", "data": {}}}).encode(),
                                   (self.host, PORT_CMD))

    @callback
    def _poll(self, _now=None) -> None:
        self._query()
        if not self.available:
            # device may have a new DHCP lease: look for it by id
            if self._transport:
                self._transport.sendto(
                    json.dumps({"msg": {"cmd": "scan", "data": {"account_topic": "reserve"}}}).encode(),
                    (MCAST, PORT_SCAN))
            if self._shown_available:
                self._notify()

    @callback
    def _rx(self, data: bytes, addr: tuple) -> None:
        try:
            msg = json.loads(data)["msg"]
            cmd, d = msg["cmd"], msg["data"]
        except (ValueError, KeyError, TypeError):
            return
        if not isinstance(d, dict):
            return
        if cmd == "scan":
            if d.get("device") == self.device_id and d.get("ip") and d["ip"] != self.host:
                _LOGGER.info("H6095 moved from %s to %s", self.host, d["ip"])
                self.host = d["ip"]
                self.hass.config_entries.async_update_entry(
                    self.entry, data={**self.entry.data, CONF_HOST: self.host})
                self._query()
            return
        if cmd != "devStatus" or addr[0] != self.host:
            return
        self._last_seen = time.monotonic()
        changed = not self._shown_available
        if time.monotonic() >= self._hold_until:
            on = bool(d.get("onOff"))
            bri = int(d.get("brightness") or self.state["brightness"])
            if on != self.state["on"] or bri != self.state["brightness"]:
                self.state["on"] = on
                if not on:
                    self.state["sleep"] = False  # a finished fade ends with the projector off
                elif not self.state["sleep"]:
                    self.state["brightness"] = bri  # while fading, keep the brightness the user chose
                changed = True
        if changed:
            self._notify()

    async def async_send(self, packets: list[bytes]) -> None:
        """Send packets (one ptReal datagram), then publish the assumed state."""
        if not packets or not self._transport:
            return
        msg = {"msg": {"cmd": "ptReal", "data": {"command": [base64.b64encode(x).decode() for x in packets]}}}
        self._transport.sendto(json.dumps(msg).encode(), (self.host, PORT_CMD))
        self._hold_until = time.monotonic() + 3
        self._store.async_delay_save(lambda: self.state, 5)
        self._notify()
        self.hass.loop.call_later(3.2, self._query)

    # ------------------------------------------------------------ listeners
    @callback
    def add_listener(self, cb: Callable[[], None]) -> Callable[[], None]:
        self._listeners.add(cb)
        return lambda: self._listeners.discard(cb)

    @callback
    def _notify(self) -> None:
        self._shown_available = self.available
        for cb in list(self._listeners):
            cb()

    # ------------------------------------------------------------ helpers
    def layers_packet(self) -> list[bytes]:
        s = self.state
        return p.layers(s["nebula"], s["nebula_speed"], s["stars"], s["star_brightness"],
                        s["firefly"], s["firefly_speed"], s["twinkle"], s["twinkle_speed"])

    def timer_packets(self, slot: int) -> list[bytes]:
        """The whole timer slot (the device has no per-field command)."""
        from .const import REPEATS
        t = self.state["timers"][slot]
        days = t.get("days") if t["repeat"] == "custom" else REPEATS[t["repeat"]]
        return p.timer(slot, t["enabled"], t["on"], t["hour"], t["minute"], days)

    def sleep_packet(self) -> list[bytes]:
        s = self.state
        return p.sleep(s["sleep"], s["brightness"], s["sleep_minutes"], s["fade_sound"], s["track"],
                       s["volume"], True, s["rgb"], s["stars"])

    def wake_packet(self) -> list[bytes]:
        from .const import REPEATS
        s = self.state
        return p.wake(s["wake"], s["wake_brightness"], s["wake_hour"], s["wake_minute"], REPEATS.get(s["wake_repeat"]),
                      s["wake_fade"], s["fade_sound"], s["track"], s["volume"], not s["fade_color"],
                      s["rgb"], s["stars"])

    def power_on_if_needed(self) -> list[bytes]:
        if self.state["on"]:
            return []
        self.state["on"] = True
        return p.power(True)
