"""Packet builders for the Govee H6095 (20-byte BLE packets carried by LAN ptReal)."""
from __future__ import annotations

import base64

ALL = 0x7F


def pkt(*b: int) -> bytes:
    """20-byte packet: payload, zero padding, XOR checksum."""
    raw = bytes(b)[:19]
    raw += bytes(19 - len(raw))
    x = 0
    for c in raw:
        x ^= c
    return raw + bytes([x])


def multi(cmd_type: int, data: bytes) -> list[bytes]:
    """a3 multi-packet framing: 14 data bytes first, 17 per following packet, last is a3 ff."""
    first, rest = data[:14], data[14:]
    chunks = [rest[i:i + 17] for i in range(0, len(rest), 17)] or [b""]
    out = [pkt(0xA3, 0x00, 0x01, 1 + len(chunks), cmd_type, *first)]
    for i, c in enumerate(chunks[:-1], 1):
        out.append(pkt(0xA3, i, *c))
    out.append(pkt(0xA3, 0xFF, *chunks[-1]))
    return out


def _pct(v, lo=0) -> int:
    return max(lo, min(100, int(round(v))))


def power(on: bool) -> list[bytes]:
    return [pkt(0x33, 0x01, 1 if on else 0)]


def brightness(v) -> list[bytes]:
    return [pkt(0x33, 0x04, _pct(v, 1))]


def color(rgb, mask: int = ALL) -> list[bytes]:
    r, g, b = (int(x) & 0xFF for x in rgb)
    return [pkt(0x33, 0x05, 0x0C, 0x02, 0x01, r, g, b, mask & 0xFF, mask >> 8)]


def zone_brightness(v, mask: int = ALL) -> list[bytes]:
    return [pkt(0x33, 0x05, 0x0C, 0x02, 0x02, _pct(v), mask & 0xFF, mask >> 8)]


def layers(nebula, nebula_speed, stars, star_brightness, firefly, firefly_speed, twinkle,
           twinkle_speed) -> list[bytes]:
    """The device only accepts the whole layer struct."""
    return [pkt(0x33, 0x05, 0x0C, 0x01, int(bool(nebula)), _pct(nebula_speed), int(bool(stars)),
                _pct(star_brightness, 1), int(bool(firefly)), _pct(firefly_speed),
                int(bool(twinkle)), _pct(twinkle_speed))]


def effect(param_b64: str, code: int | None) -> list[bytes]:
    """Scene (code given) or DIY effect (code None) from its base64 parameter blob."""
    out: list[bytes] = []
    if param_b64:
        raw = base64.b64decode(param_b64)
        if raw[:1] == b"\x50":
            raw = raw[1:]
        out = multi(0x58, raw)
    if code is None:
        out.append(pkt(0x33, 0x05, 0x0A, 0xFE, 0x00))
    else:
        out.append(pkt(0x33, 0x05, 0x04, code & 0xFF, code >> 8))
    return out


def sound(play: bool, track: int) -> list[bytes]:
    return [pkt(0x33, 0x31, 1 if play else 0, track)]


def volume(v) -> list[bytes]:
    return [pkt(0x33, 0x32, _pct(v))]


def auto_off(minutes: int, stop_sound: bool = True) -> list[bytes]:
    if minutes <= 0:
        return [pkt(0x33, 0x30, 0x05, 0, 0, 0, 0)]
    m = max(1, min(240, int(minutes)))
    return [pkt(0x33, 0x30, 0x05, 1, 1 if stop_sound else 0, m, m)]


def setting(sub: int, on: bool) -> list[bytes]:
    return [pkt(0x33, 0x30, sub, 1 if on else 0)]


def timer(slot: int, enabled: bool, turn_on: bool, hour: int, minute: int, days: list[int] | None) -> list[bytes]:
    """slot 0..3; days: None/empty-all = every day, [] with once -> use repeat 0x80; 0 = Monday."""
    et = (0x80 if enabled else 0) | (1 if turn_on else 0)
    return [pkt(0x33, 0x23, slot & 3, et, hour % 24, minute % 60, repeat_byte(days))]


def repeat_byte(days: list[int] | None) -> int:
    """None or all 7 days = every day (00); otherwise bit7 + one bit per day, bit0 = Monday; [] = once (80)."""
    if days is None or len(set(days)) == 7:
        return 0x00
    rep = 0x80
    for d in days:
        rep |= 1 << (int(d) % 7)
    return rep


def sleep(enabled: bool, start_brightness, minutes: int, sound: bool, track: int, vol, default_light: bool,
          rgb, stars: bool) -> list[bytes]:
    """Fall-asleep fade: dims light and white noise over `minutes`, then turns the projector off."""
    m = max(10, min(240, int(minutes)))  # the projector ignores a sleep shorter than 10 min
    r, g, b = (int(x) & 0xFF for x in rgb)
    return [pkt(0x33, 0x11, int(bool(enabled)), _pct(start_brightness, 1), m, m, int(bool(sound)), track,
                _pct(vol), int(bool(default_light)), r, g, b, int(bool(stars)))]


def wake(enabled: bool, end_brightness, hour: int, minute: int, days: list[int] | None, fade_minutes: int,
         sound: bool, track: int, vol, default_light: bool, rgb, stars: bool) -> list[bytes]:
    """Wake-up fade: light and white noise rise during `fade_minutes` and peak at hour:minute."""
    r, g, b = (int(x) & 0xFF for x in rgb)
    return [pkt(0x33, 0x12, int(bool(enabled)), _pct(end_brightness, 1), hour % 24, minute % 60,
                repeat_byte(days), max(10, min(60, int(fade_minutes))), int(bool(sound)), track, _pct(vol),
                int(bool(default_light)), r, g, b, int(bool(stars)))]


def clock(now) -> list[bytes]:
    """Clock sync as built by the app (not sent automatically: the projector keeps time over NTP)."""
    off = now.utcoffset()
    mins = int(off.total_seconds() // 60) if off else 0
    ts = int(now.timestamp())
    return [pkt(0x33, 0x09, now.hour, now.minute, now.second, now.isoweekday(), 0x01,
                (mins // 60) & 0xFF, mins % 60, now.day, now.month, now.year & 0xFF, now.year >> 8,
                ts & 0xFF, (ts >> 8) & 0xFF, (ts >> 16) & 0xFF, (ts >> 24) & 0xFF)]
