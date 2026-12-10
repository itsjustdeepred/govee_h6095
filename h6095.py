#!/usr/bin/env python3
"""Govee H6095 (Star Light Projector Nebula) - 100% local control over the LAN API (ptReal).

Every function of the Govee Home app is a 20-byte BLE packet; the LAN API command "ptReal"
(UDP 4003) forwards those packets to the device, so no cloud and no Bluetooth are needed.
Protocol notes: H6095_protocol.md.  Scene data: custom_components/govee_h6095/scenes.json.

CLI examples
  h6095.py --ip 192.168.1.50 on | off | status      (or set H6095_IP)
  h6095.py brightness 60
  h6095.py color ff8000                 # all 7 zones
  h6095.py zone 0 ff0000 [bri]          # zone 0..5 = outer ring clockwise from top-left, 6 = centre
  h6095.py zones ff0000 ff8000 ffff00 00ff00 00ffff 0000ff ff00ff
  h6095.py layers --nebula 1 --nebula-speed 30 --stars 1 --star-bri 60 --firefly 1 --firefly-speed 25 --blink 1 --blink-speed 70
  h6095.py scene Aurora | scenes
  h6095.py sound 7 | sound off | volume 20
  h6095.py autooff 90 | autooff off
"""
import argparse, base64, json, os, socket, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
ZONES = 7
ALL = (1 << ZONES) - 1
TRACKS = {1: "Deep sea", 2: "Night sky", 3: "Lullaby", 4: "Valley birds", 5: "Insects & birds",
          6: "Drizzle", 7: "Stream", 8: "Waves", 9: "Bonfire", 10: "Raindrops", 11: "Birdsong",
          12: "Breeze over water", 13: "Wind", 14: "Quiet", 15: "Cheerful tune", 16: "Silent night",
          17: "Clock ticking", 18: "Train"}


# ---------------------------------------------------------------- packets
def pkt(*b):
    """20-byte packet: payload, zero padding, XOR checksum."""
    b = bytes(b)[:19]
    b = b + bytes(19 - len(b))
    x = 0
    for c in b:
        x ^= c
    return b + bytes([x])


def multi(cmd_type, data):
    """a3 multi-packet framing (first: 14 data bytes, then 17 per packet, last = a3 ff)."""
    data = bytes(data)
    first, rest = data[:14], data[14:]
    chunks = [rest[i:i + 17] for i in range(0, len(rest), 17)] or [b""]
    total = 1 + len(chunks)
    out = [pkt(0xA3, 0x00, 0x01, total, cmd_type, *first)]
    for i, c in enumerate(chunks[:-1], 1):
        out.append(pkt(0xA3, i, *c))
    out.append(pkt(0xA3, 0xFF, *chunks[-1]))
    return out


def rgb(h):
    if isinstance(h, (tuple, list)):
        return tuple(h)
    h = h.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def p_power(on):            return [pkt(0x33, 0x01, 1 if on else 0)]
def p_brightness(v):        return [pkt(0x33, 0x04, max(1, min(100, int(v))))]
def p_color(c, mask=ALL):   r, g, b = rgb(c); return [pkt(0x33, 0x05, 0x0C, 0x02, 0x01, r, g, b, mask & 0xFF, mask >> 8)]
def p_zone_bri(v, mask=ALL): return [pkt(0x33, 0x05, 0x0C, 0x02, 0x02, max(0, min(100, int(v))), mask & 0xFF, mask >> 8)]


def p_layers(nebula=1, nebula_speed=50, stars=1, star_bri=100, firefly=0, firefly_speed=50,
             blink=0, blink_speed=50):
    """Whole layer struct is always sent (the device has no per-field command)."""
    return [pkt(0x33, 0x05, 0x0C, 0x01, int(bool(nebula)), int(nebula_speed), int(bool(stars)),
                max(1, int(star_bri)), int(bool(firefly)), int(firefly_speed), int(bool(blink)),
                int(blink_speed))]


def p_effect(raw, code=None):
    """raw = cloud scenceParam / DIY preset bytes (leading 0x50 tag is dropped).
    code = scene code (mode 04) or None for DIY (mode 0a, code 0x00fe)."""
    if raw[:1] == b"\x50":
        raw = raw[1:]
    out = multi(0x58, raw)
    if code is None:
        out.append(pkt(0x33, 0x05, 0x0A, 0xFE, 0x00))
    else:
        out.append(pkt(0x33, 0x05, 0x04, code & 0xFF, code >> 8))
    return out


def p_sound(track=None, play=True): return [pkt(0x33, 0x31, 1 if play else 0, track or 0)]
def p_volume(v):            return [pkt(0x33, 0x32, max(0, min(100, int(v))))]
def p_autooff(minutes, stop_sound=True):
    if not minutes:
        return [pkt(0x33, 0x30, 0x05, 0, 0, 0, 0)]
    return [pkt(0x33, 0x30, 0x05, 1, 1 if stop_sound else 0, int(minutes), int(minutes))]
def p_setting(sub, on):     return [pkt(0x33, 0x30, sub, 1 if on else 0)]
SETTINGS = {"light": 1, "bt_pairing": 2, "pair_voice": 3, "dnd": 4, "white_noise": 6, "dreamview_laser": 7}


# ---------------------------------------------------------------- scenes
def load_scenes(path=None):
    """Scene list shipped with the integration: name -> {category, code, param}."""
    path = path or os.path.join(HERE, "custom_components", "govee_h6095", "scenes.json")
    with open(path, encoding="utf-8") as f:
        return {s["name"]: s for s in json.load(f)}


def p_scene(name, scenes=None):
    scenes = scenes or load_scenes()
    key = next((k for k in scenes if k.lower() == name.lower()), None)
    if key is None:
        raise KeyError(name)
    s = scenes[key]
    if s["param"]:
        return p_effect(base64.b64decode(s["param"]), s["code"])
    return [pkt(0x33, 0x05, 0x04, s["code"] & 0xFF, s["code"] >> 8)]


# ---------------------------------------------------------------- transport
class H6095:
    def __init__(self, ip, gap=0.05):
        self.ip, self.gap = ip, gap
        self.s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def send(self, packets):
        """One ptReal datagram carrying all packets, in order."""
        msg = {"msg": {"cmd": "ptReal", "data": {"command": [base64.b64encode(p).decode() for p in packets]}}}
        self.s.sendto(json.dumps(msg).encode(), (self.ip, 4003))
        time.sleep(self.gap)

    def status(self, timeout=2):
        r = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        r.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        r.bind(("", 4002)); r.settimeout(timeout)
        self.s.sendto(json.dumps({"msg": {"cmd": "devStatus", "data": {}}}).encode(), (self.ip, 4003))
        try:
            return json.loads(r.recvfrom(4096)[0])["msg"]["data"]
        except socket.timeout:
            return None
        finally:
            r.close()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ip", default=os.environ.get("H6095_IP"), required=not os.environ.get("H6095_IP"))
    ap.add_argument("--dry", action="store_true", help="print packets, send nothing")
    ap.add_argument("cmd"); ap.add_argument("args", nargs=argparse.REMAINDER)
    a = ap.parse_args(); c, x = a.cmd, a.args
    dev = H6095(a.ip)
    if c == "status":
        print(json.dumps(dev.status())); return
    if c == "scenes":
        for k, v in load_scenes().items(): print(f'{v["category"]:10} {v["code"]:6} {k}')
        return
    if c == "on": p = p_power(1)
    elif c == "off": p = p_power(0)
    elif c == "brightness": p = p_brightness(x[0])
    elif c == "color": p = p_color(x[0])
    elif c == "zone":
        m = 1 << int(x[0]); p = p_color(x[1], m) + (p_zone_bri(x[2], m) if len(x) > 2 else [])
    elif c == "zones":
        p = [q for i, col in enumerate(x[:ZONES]) for q in p_color(col, 1 << i)]
    elif c == "zonebri": p = p_zone_bri(x[0], (1 << int(x[1])) if len(x) > 1 else ALL)
    elif c == "layers":
        lp = argparse.ArgumentParser()
        for k, d in (("nebula", 1), ("nebula-speed", 50), ("stars", 1), ("star-bri", 100),
                     ("firefly", 0), ("firefly-speed", 50), ("blink", 0), ("blink-speed", 50)):
            lp.add_argument("--" + k, type=int, default=d)
        p = p_layers(**vars(lp.parse_args(x)))
    elif c == "scene": p = p_scene(" ".join(x))
    elif c == "diy": p = p_effect(base64.b64decode(x[0]))
    elif c == "sound": p = p_sound(play=False) if x[0] == "off" else p_sound(int(x[0]))
    elif c == "volume": p = p_volume(x[0])
    elif c == "autooff": p = p_autooff(0 if x[0] == "off" else int(x[0]))
    elif c in SETTINGS: p = p_setting(SETTINGS[c], x[0] in ("1", "on"))
    elif c == "raw": p = [pkt(*bytes.fromhex(h)) for h in x]
    else: ap.error("unknown command " + c)
    for q in p: print(q.hex(" "))
    if not a.dry: dev.send(p)


if __name__ == "__main__":
    main()
