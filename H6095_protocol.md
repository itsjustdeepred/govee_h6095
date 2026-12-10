# Govee H6095 (Star Light Projector Nebula) — BLE / LAN-ptReal command specification

Derived from Govee Home 7.3.20 (`split_pact_h6092.apk` + `base.apk`), decompiled with androguard/DAD. The class names below refer to that app version.

H6095 identity in code: SKU string `"H6095"`, **goodsType = 323** (`com.govee.h6092.pact.Support.isH6095(int)`),
color pieces (zones) = **7** (`Support.getColorPieceSize(323)` / `getBulbStringMaxNum(323)`), brightness range 1–100
(`Support.getBrightnessRange()`). UI classes: `com.govee.h6092.newDetail.h6095.*` (registered by `H6095DetailConfig`).

Confidence legend: **C** = confirmed directly from code (byte positions traced); **I** = inferred (naming / UI
semantics / generic Govee convention); **V** = needs live verification.

---

## 0. Framing (all commands)

| Item | Value | Source | Conf |
|---|---|---|---|
| Packet length | 20 bytes, zero padded | `BleUtils$Companion.o(proType, cmd, bytes)` | C |
| Checksum | byte19 = XOR of bytes 0..18 | `BleUtils$Companion.u()` / `getBCC` | C |
| Write | `33 <cmd> <payload…>` | `AbsControllerNoEvent4Single.getProType()` (write → 0x33) | C |
| Read / query | `aa <cmd> <payload…>`; device answers with the same `aa <cmd> …` header | same (read → 0xAA = -86) | C |
| Device notify (unsolicited) | `ee <type> <17 data bytes> <xor>` | `AbsNotify.parse()` (`b()` = 0xEE = -18), `AbsNotifyParse.d()` passes bytes 2..18 | C |
| Multi-packet write | `a3 …` (see §0.1) | `AbsMultipleControllerV1.getProType()` = 0xA3 (-93) | C |
| Bulk "single read" (newer) | `ac 03 <n> <type1> … <typen>`; reply is multi-packet TLV list | `ControllerSingleRead` / `AbsController4BleSingleSendMultiBack` (proType 0xAC) | C (framing) / V |
| Payload max | 17 bytes after `33 <cmd>` (truncated otherwise) | `kt.ble.AbsController.q()` | C |
| Multi-byte integers | little-endian unless stated (`BleUtil.getSignedBytesFor2(x,false)` = lo,hi) | `BleUtil.getSignedBytesFor2/4` | C |
| LAN | Govee LAN `{"msg":{"cmd":"ptReal","data":{"command":[<base64 of each 20-byte packet>,…]}}}` carries exactly these packets, in order | `com.govee.h6092.iot.CmdPtReal`, `kt.iot.Cmd4PtReal` (cmd name `"ptReal"`) | C (app builds ptReal lists from the same BLE packets) |

### 0.1 Multi-packet (`a3`) framing — `MultipleControllerCommV1.makeSendBytesV1/V2`

```
first : a3 00 01 <totalPkts> <cmdType> <data[0..13]>            (14 data bytes)
middle: a3 <idx=01,02,…> <17 data bytes>
last  : a3 ff <remaining ≤17 data bytes, zero padded>
```
`totalPkts` counts first + middles + last (minimum 2: if data ≤ 14 bytes you still send `a3 ff 00…`).
Each packet has its own XOR checksum at byte 19. cmdType used on H6095: **0x40** = multi-zone colour strip (§2.3),
**0x58** = DIY/stack effect (§6), scene data (§5). **C**.

---

## 1. Power & brightness

| Function | Template (bytes 0..18) | Fields / range | Source | Conf |
|---|---|---|---|---|
| Power on/off | `33 01 VV` | VV 01 = on, 00 = off | `kt.general_controller.ControllerSwitch` (cmd 1), `VM4LightH6095.switchTrigger` | C (+ verified live) |
| Brightness (master) | `33 04 BB` | BB = 1..100 (percent, no scaling; `BrightnessConfig.b` returns value unchanged when range is 1..100) | `ControllerBrightness` (cmd 4), `BrightnessConfig$Companion.a`, `DelegateHeaderH6095.W0` | C |
| Read power | `aa 01` → reply `aa 01 VV …` | | `ControllerSwitch` read | C |
| Read brightness | `aa 04` → reply `aa 04 BB …` | | `ControllerBrightness` read | C |
| Brightness notify | `ee 20 BB …` | BB = brightness | `DefParser.makeBrightnessNotifyParser` (type 0x20) used in `VM4LightH6095.g4()` | C |

Examples
```
power on        33 01 01 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 33
power off       33 01 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 32
brightness 50%  33 04 32 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 05
brightness 100% 33 04 64 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 53
```

---

## 2. "Operate" mode (sub-mode 0x0C) — nebula, stars/laser and colour zones

On H6095 the normal (non-scene, non-DIY) state is mode `0x0C` (`BleProtocol.sub_mode_operate_V2`). All of the
light-layer controls AND the zone colours live under `33 05 0c …`. Built in
`com.govee.h6092.newDetail.h6095.OperateControllerBuild` and sent via `ControllerMode.n.e(extBytes)` =
`33 05 <extBytes>` (cmd 5 = mode). **C**

### 2.1 Layer / star settings — `33 05 0c 01 …` (`OperateControllerBuild.k(OperationInfoH6095)`)

| Byte | Field (OperationInfoH6095) | UI element (resource id) | Range | Conf |
|---|---|---|---|---|
| 0 | 0x33 | | | C |
| 1 | 0x05 (mode) | | | C |
| 2 | 0x0C (operate V2) | | | C |
| 3 | 0x01 (sub-type "layers") | | | C |
| 4 | nebula on/off (`a`) | `ivXinYunSwitch` (星云 "xing yun" = nebula) | 0/1 | C |
| 5 | nebula speed (`b`) | `tvXinYunSpeed` slider | 0..100 (`ViewBrightness` range {0,100}) | C |
| 6 | stars/laser on/off (`c`) | `ivLaserSwitch` | 0/1 | C |
| 7 | star (laser) brightness (`d`) | `laserBrightness` | 1..100 | C |
| 8 | "firefly" effect on/off (`e`) | `laserFireflySwitch` | 0/1 | C |
| 9 | firefly speed (`f`) | `laserFireflySpeed` | 0..100 | C |
| 10 | "blink" (twinkle) effect on/off (`g`) | `laserBlinkSwitch` | 0/1 | C |
| 11 | blink speed (`h`) | `laserBlinkSpeed` | 0..100 | C |
| 12..18 | 00 | | | C |

* The app always sends the **whole** struct (it copies current state, changes one field, resends) —
  `DelegateOperateH6095.B0/C0/D0/E0/F0/G0/u0/v0/w0/y0` → `b0()` → `DelegateViewModelH6095.C()`. So keep a local
  copy of the 8 fields (read them from `aa 34`, §11.1) and resend all. **C**
* Mapping firefly/blink to the app's English labels: "firefly" (萤火) is the drifting/"Orbit"-style star motion and
  "blink" (闪烁) is "Twinkle"; both can be on together ("Orbit+Twinkle"). Label mapping is **I** (field names are
  from code, marketing names not present in code).
* UI rule: the app refuses to turn the last remaining layer off (toast) — `w0()`/laser handler: laser can be switched
  off only while nebula is on and vice-versa. Sending both 0 is untested → **V** (use power-off instead).
* Speeds/brightness sliders are greyed when the corresponding effect switch is off, but the values are still sent.

Examples
```
nebula on speed 50, stars on 80%, firefly on spd 40, blink on spd 60:
  33 05 0c 01 01 32 01 50 01 28 01 3c 00 00 00 00 00 00 00 4d
stars only, 100% brightness, twinkle only (spd 70), nebula off:
  33 05 0c 01 00 32 01 64 00 28 01 46 00 00 00 00 00 00 00 03
nebula only (speed 30), stars off:
  33 05 0c 01 01 1e 00 50 00 00 00 00 00 00 00 00 00 00 00 74
```

### 2.2 Zone colour / zone brightness — single packet (`OperateControllerBuild.h()` / `f()`)

Zone mask = `BleUtils.makeSelectedTwoBytes(posSet, reverse=true)` → **2 bytes, bit i of byte0 = zone i (LSB = zone 0)**,
byte1 = zones 8..15 (always 0 here). All 7 zones = `7f 00`. **C**

| Function | Template | Fields | Source | Conf |
|---|---|---|---|---|
| Set colour of selected zones | `33 05 0c 02 01 RR GG BB MM MM` | RGB 0..255 each, MM MM = zone mask (lo, hi) | `OperateControllerBuild.h(color, boolean[])`, `ColorUtils.m()` (R,G,B order) | C |
| Set relative brightness of selected zones | `33 05 0c 02 02 PP MM MM` | PP = 0..100 % (UI `ViewBrightness` 0..100), mask as above | `OperateControllerBuild.f(bri, boolean[])` ← `DelegateViewModelH6095.F()` (`applyRelativeBrightness`) | C (range I) |
| Enter operate/colour mode only | `33 05 0c` | | `OperateControllerBuild.i/j` (appended after a multi-zone strip) | C |

* Whole-device colour = same packet with mask `7f 00` (`OperateControllerBuild.g(color, 7)` / `i()` when one colour).
* **No colour temperature / W channel** on H6095: the colour "normal function" flags for goodsType 323 are
  `{0,1,1,1,0}` (`color.Config.bI`), index 4 (Kelvin) = 0, so the Kelvin UI is hidden and `KelvinConfig` is not used. The
  zones are RGB + per-zone brightness; there is no separate W byte in any H6095 colour command. **C** (W channel absent
  in code).
* Zone numbering 0..6 vs. physical position: not determinable from code → **V**.

Examples
```
all 7 zones red         33 05 0c 02 01 ff 00 00 7f 00 00 00 00 00 00 00 00 00 00 b9
zone 3 (index 2) red    33 05 0c 02 01 ff 00 00 04 00 00 00 00 00 00 00 00 00 00 c2
zones 1 and 7 blue      33 05 0c 02 01 00 00 ff 41 00 00 00 00 00 00 00 00 00 00 87
zone 3 at 50 %          33 05 0c 02 02 32 04 00 00 00 00 00 00 00 00 00 00 00 00 0c
all zones 100 %         33 05 0c 02 02 64 7f 00 00 00 00 00 00 00 00 00 00 00 00 21
"set zone 3 to red at 50 %" = the two packets "zone 3 red" + "zone 3 at 50 %".
```

### 2.3 Multi-zone colour strip in one go — multi-packet cmd 0x40 (`MultiColorTemStripControllerNoEvent`)

Used when applying a palette / effect-square colour set with different colours per zone
(`OperateControllerBuild.i()`, `AbsMultipleControllerColorTemStrip.<init>`). Data:
```
<groupCount>
repeated groups:
  type 00 (RGB):        00 <n> RR GG BB <pos_1> … <pos_n>       positions are zone indexes 0..6
  type 01 (brightness): 01 <n> PP <pos_1> … <pos_n>             PP = 0..100
  type 02 (kelvin):     02 <n> <K lo> <K hi> RR GG BB <pos…>    (not used on H6095)
```
groupCount = number of distinct colours + number of distinct brightness values. Sent with
`a3` framing, cmdType **0x40**, followed by `33 05 0c` (`ControllerMode.e({0x0c})`). **C**

Example — zones 0-2 red, 3-6 blue, all 100 %:
```
a3 00 01 02 40 03 00 03 ff 00 00 00 01 02 00 04 00 00 ff e7
a3 ff 03 04 05 06 01 07 64 00 01 02 03 04 05 06 00 00 00 3d
33 05 0c 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 3a
```
Example — all zones green, 50 %:
```
a3 00 01 02 40 02 00 07 00 ff 00 00 01 02 03 04 05 06 01 1c
a3 ff 07 32 00 01 02 03 04 05 06 00 00 00 00 00 00 00 00 6e
33 05 0c 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 3a
```

### 2.4 Real-time colour preview (colour wheel drag) — optional
`ColorModeControllerConfig.r()` with goodsType-323 entry = 2 → 7-byte frame `a5 02 83 RR GG BB <xor>` sent through
`applyBleRealTimeController` (a separate real-time BLE path, not a 20-byte packet). Not usable over LAN ptReal; not needed
for normal control. **C** (bytes) / **V** (channel).

---

## 3. Stars / laser layer
Fully covered by §2.1 (on/off = byte 6, brightness = byte 7, firefly on/speed = bytes 8/9, blink on/speed =
bytes 10/11). There is no separate star-colour (laser is single colour in hardware). The DIY engine has its own star
block (§6 "JiGuang"). A setting "feast laser" (`33 30 07`, §10) controls the laser during DreamView/"feast"
(sync) mode. **C**

## 4. Nebula motion / speed / direction
* Operate mode: only **nebula on/off + speed** (§2.1 bytes 4/5). There is no direction field in `33 05 0c 01`. **C**
* Direction (`H6092H6095ViewSceneDirection`) and speed for **scenes** are covered in §5; direction for DIY effects
  is the `j` byte of the WenLi block (§6). **C**

---

## 5. Scenes (sub-mode 0x04)

| Function | Template | Fields | Source | Conf |
|---|---|---|---|---|
| Select scene | `33 05 04 CC cc MM mm` | `CC cc` = scene code, little-endian u16. `MM mm` = white-noise track bundled with the scene (u16 LE), 0 = none (only sent when the scene's sound toggle is on) | `com.govee.h6092.ble.SubModeScenes.getWriteBytes()` (`BleUtil.getSignedBytesFor2(x,false)` = LE), `BaseSceneViewMode.V2` | C |
| Read current mode | `aa 05 01` → `aa 05 04 CC cc MM mm …` (scene) / `aa 05 0a fe 00 …` (DIY) / `aa 05 0c …` (operate) | | `SubModeScenes.parse`, `Info4DetailH6095.T()` | C |

How the app applies a scene on H6095 (`scene.SceneViewModeH6095.e3`, `Support.createNewScenesMode`, `ScenesOp`):
* **sceneType ≠ 5 (built-in firmware effects)**: only `33 05 04 <code>` is sent → can be used fully offline. **C**
* **sceneType 5 ("layered" cloud scenes)**: the cloud `scenesParam` (base64) is decoded, its first byte (`0x50` tag)
  dropped, and the rest sent as `a3` multi-packet with cmdType **0x58** (same engine/format as DIY, §6), followed by
  `33 05 04 <code>`. To replay offline, capture/cache the scenesParam once (from the cloud scene list or a BLE/LAN
  sniff) and resend it. **C** (flow) / **V** (whether a type-5 code alone replays the last data).
* Scene codes are per-SKU cloud data (`ScenesM` / `CategoryV1$SceneV1.getSceneCode`); the code list is not in the APK.
  Known codes referenced by `newDetail.h6095.scene.ScenesMusicH6095` (scene → default white-noise track):
  19516→2, 19861→11, 19868→1, 19927→15, 19928→16 (I: table is shared with H6093-family code). Default scene in
  `SubModeScenes` ctor = 27.

Scene speed / direction (`ViewSceneSpeedH6095`, `ViewSceneDirectionH6095`, `SceneExtParamHelper`,
`KmpR1810Protocol.updateSpeed/updateDirection`): **no standalone command**. For type-5 scenes that carry a cloud JSON
(`speeds`, `defSpeedIndex`, `layers`, `directions`, `defDirIndex`) the app patches the per-layer speed bytes (6 raw
bytes per layer per speed index) / the flow-action direction byte inside the scene data and **re-sends the whole a3
0x58 payload + `33 05 04 code`**. Direction codes offered: 0, 1, 4, 3 (cw / ccw / left / right — same codes as DIY
direction, §6). Built-in scenes have no speed/direction. **C** (mechanism) / **V** (exact byte offsets need a captured
scene).

Examples
```
scene 27, no sound                 33 05 04 1b 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 29
scene 19516 (0x4c3c), sound off    33 05 04 3c 4c 00 00 00 00 00 00 00 00 00 00 00 00 00 00 42
scene 19516 + white noise track 2  33 05 04 3c 4c 02 00 00 00 00 00 00 00 00 00 00 00 00 00 40
read mode                          aa 05 01 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 ae
```

---

## 6. DIY / "stack" / advanced effects (sub-mode 0x0A)

Source: `newDetail.h6095.diy.H6095DiyParse.makeBleController/makeIotController`, `Pro4H6095Diy`,
`protocol.Layer/WenLi/JiGuang/Action4*/Color`, `ui.H6095StackView`. Generated entirely in the app — **no cloud needed**;
the 25 presets are hard-coded base64 in `H6095DiyParse` (static map, read by `n()`).

Apply = `a3` multi-packet, cmdType **0x58**, data below, then **`33 05 0a fe 00`** (DIY code fixed at 0x00FE, LE). **C**

### 6.1 Data (`Pro4H6095Diy.b()`, all u16 little-endian)
| Off | Field | Notes |
|---|---|---|
| 0-1 | totalLen | bytes after this field |
| 2 | mode | 00 in all presets |
| 3 | layerCount | presets use 1 |
| 4 | layerShowType | 00 |
| 5… | layers × layerCount | |

(Stored presets / cloud copies carry a leading `0x50` tag before totalLen; `toBytes()` does **not** send it. **C**/V)

**Layer** (`Layer.a()`): `u16 layerLen`, `a` (1 byte, default 1, I), `b` (u16, default 0, I),
`c` = layer enable: **0 = nebula+stars, 1 = nebula/RGB only (stars off), 2 = stars only (nebula off)**
(`H6095StackView.p()`), then a **WenLi** block and a 5-byte **JiGuang** block. **C**

**WenLi** (纹理 texture = nebula RGB zones):
| Bytes | Field | Notes |
|---|---|---|
| 1 | len | following bytes |
| 2 | zone mask | bit i = zone i, `7f 00` = all 7 |
| 1 | action | 1 = HuXi (breathe, 5 param bytes), 2 = ShanShuo (flash, 5), 3 = JianBian (gradient, 2), 4 = LiuDong (flow/jump, 8) |
| n | action params | HuXi `[style 0/1/2][param][briMin][briMax][flag]`; ShanShuo `[type][c][d0][d1][bool]`; JianBian `[b 0/1][c]`; LiuDong `[isFlow][dir/style][subStyle][jumpStyle][f][briType][h0][h1]` |
| 1 | colorType | 0 = RGB (3 B/colour), 1 = RGB+brightness (4 B, default bri 0xE6) |
| 1 | colorCount | 1..8 |
| 3/4 each | colours | R G B [bri] |
| 1 | i | brightness-change speed 0..100 |
| 1 | j | direction: 0 cw, 1 ccw, 3 right, 4 left, 5 back-and-forth |
| 1 | k | speed 0..100 (default 50) |

**JiGuang** (激光 laser = stars), 5 bytes `[b0 briMin][b1 briMax][c mode][d speed1][e speed2]`; c: 0 = Stars1 (uses d),
1 = Stars2 (uses e), 3 = Stars3 (d+e); speeds 0..100 (default 0x32). **C** (layout) / **I** (d/e ≈ firefly/blink).

Preset IDs: 1-3 Stars1-3, 4-9 Breathe1-6, 10-13 Flow1-4, 14-16 Jumping1-3, 17-18 Gradient1-2, 19 combined,
20-24 Advanced (Stars/Breathe/Flow/Jumping/Gradient), 25 advanced 8-colour. A "stack" = one layer with c=0 combining a
nebula WenLi and a star JiGuang (`H6095StackView.W()`).

### 6.2 Worked example — nebula-only breathe, red, all zones
Data (33 B): `1f 00 00 01 00 1a 00 01 00 00 01 10 7f 00 01 00 00 0a 64 00 00 01 ff 00 00 32 00 32 00 64 00 32 00`
```
a3 00 01 03 58 1f 00 00 01 00 1a 00 01 00 00 01 10 7f 00 92
a3 01 01 00 00 0a 64 00 00 01 ff 00 00 32 00 32 00 64 00 57
a3 ff 32 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 6e
33 05 0a fe 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 c2
```
Easiest path: take a preset from `H6095DiyParse`, strip the leading `0x50`, frame as above.
Read-back: only the mode (`aa 05 01` → `05 0a fe 00`); DIY content is not readable. **C**

---

## 7. Music mode
No on-device music mode for H6095: the Music tab is `DelegateOnlyMic` (phone microphone; the app computes colours and
streams them, e.g. `33 05 05 00 RR GG BB` — or `33 83 RR GG BB` depending on mic-mode version). Not useful for local
control; skip. `MusicModeH6093`/`value_sub_mode_music_*` belong to siblings. **C** (no device mode) / **V** (which mic packet).

---

## 8. White noise, volume, Bluetooth speaker

| Function | Template | Fields | Source | Conf |
|---|---|---|---|---|
| Play / pause | `33 31 PP TT` | PP 01 = play, 00 = pause; TT = track 1..18 | `VM4LightH6095.H6` (`controller_type_play_pause_voice` 0x31), `getCurCompleteCmd` resends `33 31 01 <track>` | C |
| Volume | `33 32 VV` | VV volume (0..100 I) | `VM4LightH6095.J6` (0x32 `controller_type_voice_volume`) | C / range I |
| White-noise function switch | `33 30 06 SS` (+ app then sends `33 31 01 TT`) | SS 0/1 | `VM4LightH6095.L6` | C |
| Light switch (lamp output while sound keeps playing) | `33 30 01 SS` | SS 0/1 (app toggles from status bit) | `VM4LightH6095.b6`, analytic "light switch on_off" | C |
| BT speaker pairing switch | `33 30 02 SS` | settings tag `tag_pair_status`, analytic `speaker_pairing_switch` | `SettingAcH6095.X4` | C (cmd) / I (meaning: speaker discoverable/enabled) |
| Pairing voice prompt | `33 30 03 SS` | `tag_pair_voice` | `SettingAcH6095.X4` | C / I |
| Disconnect BT audio source | `33 33` | no payload; sent after a confirm dialog naming the paired phone | `VM4LightH6095.M5` (`Controller4ExtBytes.d({0x33})`) | C / I |
| Preview (sleep/wake effect) | `33 27 T BB VC VV DL RR GG BB LS` | T 0 = sleep, 1 = wake; BB bri; VC track; VV volume; DL default-light flag; RGB; LS laser on | `VM4LightH6095.onEventPreviewEffect` (0x27) | C |

Tracks (`VoiceCategory.h()`, H6094/H6095; 0/255 = none): 1 Deep sea, 2 Night sky, 3 Lullaby, 4 Valley birds,
5 Insects & birds, 6 Drizzle, 7 Stream, 8 Waves, 9 Bonfire, 10 Raindrops, 11 Birdsong, 12 Breeze over water, 13 Wind,
14 Quiet, 15 Cheerful tune, 16 Silent night, 17 Clock ticking, 18 Train. **C** (list) / **V** (exact English names).

Sound is refused by the app while the projector is acting as a BT speaker (status flag x, toast) — `VM4LightH6095.H6/I5`.

Examples
```
play track 1 (deep sea)   33 31 01 01 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 02
pause (current track 5)   33 31 00 05 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 07
volume 50                 33 32 32 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 33
volume 100                33 32 64 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 65
white noise on            33 30 06 01 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 04
white noise off           33 30 06 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 05
light switch off          33 30 01 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 02
BT pairing switch on      33 30 02 01 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
disconnect BT audio       33 33 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
```

---

## 9. Timers, auto-off, sleep, wake-up, clock

### 9.1 Clock sync — `33 09 …` (`ControllerSyncTime$Companion.a`, sent before timer ops by `Compose4TimerSync`)
`33 09 HH MM SS WD 01 TZh TZm DD MO YYlo YYhi E0 E1 E2 E3`
WD = 1 Mon … 7 Sun (`Calendar.DAY_OF_WEEK-1`, Sunday→7); TZh/TZm = UTC offset hours / minutes (`TimeZoneUtil`);
E0..E3 = Unix seconds, LE. **C** (layout) / **I** (TZ sign handling).
```
2026-12-10 21:30:00 Thu, UTC+1:  33 09 15 1e 00 04 01 01 00 0a 0c ea 07 c8 0b 1b 6b 00 00 6d
```

### 9.2 Device schedule timers (4 slots) — cmd 0x23 (`ControllerNewTimer`, `NewTimerV1Controller`)
| Function | Template | Fields | Conf |
|---|---|---|---|
| Set slot | `33 23 II ET HH MM RR` | II slot 0..3; ET = bit7 enable, bit0 type (1 = turn ON, 0 = turn OFF) (`Timer.toEnableAndTypeByte`); HH 0..23; MM 0..59; RR repeat | C (I for type meaning) |
| Read all | `aa 23 ff` → `aa 23 ff [ET HH MM RR]×4` | | C |

Repeat byte (`NumUtil.getRepeat/getRepeatResult`): `00` = every day; otherwise bit7 = 1 and bits 0..6 = selected days
(bit i = i-th day of the app's week list); `80` = no day = one-shot. Day order (Mon-first vs Sun-first) **V**.
```
slot 0: ON at 07:30 every day   33 23 00 81 07 1e 00 00 00 00 00 00 00 00 00 00 00 00 00 88
slot 1: OFF at 23:00 once       33 23 01 80 17 00 80 00 00 00 00 00 00 00 00 00 00 00 00 06
slot 2: disabled                33 23 02 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 12
read all                        aa 23 ff 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 76
```

### 9.3 Auto-off — `33 30 05 …` (`SettingAcH6095.X4/n5/x5`)
`33 30 05 EN VO MIN [MIN]` — EN 0/1; VO = "also stop sound" flag (`AutoOffInfo.voiceStatus`); MIN = minutes
(dialog max 240, step 30 → 30..240). Toggle path sends MIN twice (`n5`), set path once (`x5`). Notify `ee 24 EN VO SET LEFT`
(`AutoOffInfo.parse`: turn, voice, setMinutes, leftMinutes). **C** / I (VO meaning).
```
auto-off on, 60 min, stop sound   33 30 05 01 01 3c 3c 00 00 00 00 00 00 00 00 00 00 00 00 06
auto-off 90 min, keep sound       33 30 05 01 00 5a 00 00 00 00 00 00 00 00 00 00 00 00 00 5d
```

### 9.4 Sleep (fall-asleep fade) — cmd 0x11 (`ControllerSleep$Companion.d`, H6093 layout = `TimerConfig` variant 4)
`33 11 EN SB CT CU OV VC VV DL RR GG BB LS`
EN enable; SB start brightness 1..100; CT total fade minutes ≤240; CU current/remaining minutes; OV sound on;
VC white-noise track; VV volume; DL "default light" flag; RGB colour; LS laser on. Read `aa 11` → same layout
(`SleepInfo.parseBytes4H6093`). Notify `ee 32 EN` (sleep on/off). **C** (layout) / I (DL semantics).
```
sleep: 80 %, 60 min, sound track 1 vol 30, orange, stars on
  33 11 01 50 3c 3c 01 01 1e 00 ff 78 00 01 00 00 00 00 00 eb
```

### 9.5 Wake-up (sunrise) — cmd 0x12 (`ControllerWakeUp$Companion.d`)
`33 12 EN EB HH MM RR WT OV VC VV DL RR GG BB LS`
EB end brightness ≤100; HH:MM wake time; RR repeat (as §9.2); WT fade-in minutes (min 10); others as sleep.
Read `aa 12` (`WakeUpInfo.parseBytesH6093`). **C**
```
wake 07:00 Mon-Fri (repeat 9f, V), 100 %, 15 min, track 7 vol 40, colour ffc864, stars off
  33 12 01 64 07 00 9f 0f 01 07 28 00 ff c8 64 00 00 00 00 ae
```

---

## 10. Other switches — cmd 0x30 "single set" (`SettingAcH6095.X4`, `BleProtocol.SINGLE_SET_*`)

| Sub | Function | Template | Status bit (aa 34 byte d0) | Conf |
|---|---|---|---|---|
| 01 | Light (lamp) switch | `33 30 01 SS` | d0 0x40 (`p`) | C |
| 02 | BT speaker pairing switch | `33 30 02 SS` | d0 0x10 (`r`) | C |
| 03 | Pairing voice prompt | `33 30 03 SS` | d0 0x08 (`s`) | C |
| 04 | Do-not-disturb | `33 30 04 SS` | d0 0x20 (`t`) | C (DND semantics I: indicator/beeps suppressed) |
| 05 | Auto-off | §9.3 | aa 34 d5..d7 | C |
| 06 | White-noise function | `33 30 06 SS` | | C |
| 07 | "Feast laser" (laser during DreamView sync) | `33 30 07 SS` | d0 0x02 (`v`) | C (meaning I) |
| 0x30 | Child lock (`SINGLE_SET_CHILDREN_SWITCH_H6093`) | `33 30 30 SS` | — | **not used by any H6095 UI** → V |

* **Gradual change** (`SINGLE_GRADUAL_CHANGE_4_WIFI_BLE` 0xA3 / `MSG_TYPE_READ_GRADUAL`): no H6095 caller; gradual map
  has no entry for 323 → not supported. **I**
* **Indicator light**: no separate command found; "light switch" (sub 01) is the lamp output. **I**
```
DND on          33 30 04 01 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 06
feast laser on  33 30 07 01 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 05
pair voice off  33 30 03 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
light sw on     33 30 01 01 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 03
```

---

## 11. Status queries & notifications

### 11.1 Full status — `aa 34` (`GET_NECESSARY_INFO`-style read, `Info4DetailH6095.O()/U()`)
Request `aa 34 00…00 9e`. Reply `aa 34 d0 … d16 <xor>` (17 data bytes, `BleUtil.parseValidBleBytes` strips header):

| Byte | Meaning | Conf |
|---|---|---|
| d0 | flags: 0x40 light switch, 0x20 DND, 0x10 BT pairing switch, 0x08 pairing voice, 0x04 `q` (local-sound flag passed to `LocalSoundM`, I), 0x02 feast laser | C (bits) |
| d1 | brightness 1..100 | C |
| d2 | 0x80 white noise playing, 0x40 BT-speaker audio active | C / I |
| d3 | current white-noise track (default 255 = none) | C |
| d4 | volume | C |
| d5 | auto-off: 0x80 enabled, 0x40 stop-sound flag | C |
| d6 | auto-off set minutes | C |
| d7 | auto-off remaining minutes | C |
| d8 | nebula on (1) | C |
| d9 | nebula speed | C |
| d10 | stars on | C |
| d11 | star brightness | C |
| d12 | firefly on | C |
| d13 | firefly speed | C |
| d14 | blink on | C |
| d15 | blink speed | C |
| d16 | unused | C |

(d8..d15 are exactly bytes 4..11 of `33 05 0c 01`, so read → modify → write is trivial.)

### 11.2 Other reads
| Read | Reply payload | Source | Conf |
|---|---|---|---|
| `aa 01` | power | ControllerSwitch | C |
| `aa 04` | brightness | ControllerBrightness | C |
| `aa 05 01` | mode: `0c` / `04 code(LE) music(LE)` / `0a fe 00` | `Info4DetailH6095.T`, `SubModeScenes.parse` | C |
| `aa a5 01`, `aa a5 02` | zone colours, group of 4: `<grp> [BRI R G B]×4` (grp 1 = zones 0-3, grp 2 = zones 4-6) | `Controller4ColorInfoByGroup.q(…,4)`, `OperationInfoH6095.m()` | C |
| `aa 23 ff` | 4 timers | §9.2 | C |
| `aa 11` / `aa 12` | sleep / wake | §9.4/9.5 | C |
| `aa 06` | BT name (string) | `Controller4ReadBluetoothName` (cmd 6) | C |
| `aa 03 …`(proto 0xAC) | bulk TLV read: request `ac 03 <n> <types…>`; H6095 asks for types `34 a5`; reply multi-packet, TLV `[type][len][data]` | `Compose4BaseInfoSingleRead`, `VM4LightH6095.y5` | C (framing) / V |
| versions | BLE soft version `aa 06` (cmd 6, empty payload; note same cmd byte as BT-name read — reply disambiguated by context), BLE hard version `aa 07 03`, Wi-Fi soft `aa 21`, Wi-Fi hard `aa 20`, Wi-Fi MAC `aa 14` | `ControllerSoftVersion/HardVersion/Wifi*`, `ControllerConfig.n` | C (cmd) / V |

```
read status        aa 34 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 9e
read zones 0-3     aa a5 01 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 0e
read zones 4-6     aa a5 02 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 0d
```

### 11.3 Unsolicited notifications (`ee`), registered in `VM4LightH6095.g4()`
| Packet | Meaning | Conf |
|---|---|---|
| `ee 20 BB` | brightness changed | C |
| `ee 24 EN VO SET LEFT` | auto-off state | C |
| `ee 30 xx P L` | P bit0 = power on/off (physical button), L bit0 = light switch | C (bytes) / I (xx) |
| `ee 31 SUB F TT` (SUB≠2) | F 0x80 playing, 0x40 BT-audio, 0x20 unknown; TT track | C |
| `ee 31 02 VV` | volume | C |
| `ee 32 EN` | sleep mode on/off | C |

### 11.4 What comes back over Wi-Fi
The cloud IoT status (`Info4DetailH6095.Q`) carries `op.command` = raw `aa 05/aa a5/aa 34/aa 23/aa 11/aa 12` packets,
so the device pushes the same byte layouts over its Wi-Fi stack. Whether the **LAN** `devStatus` reply or any LAN
message exposes these (vs. only `onOff/brightness/color`) is **V** — LAN `ptReal` is normally write-only. Plan on BLE
for full read-back, or poll LAN `devStatus` for power/brightness only.

---

## 12. H6095-specific notes & SKU gating

* Gating is by goodsType 323 (`Support.isH6095`), not string compare, except `OnlineMusicConfigH6095` / `Support.d`.
  H6095 shares code with H6094 (322, "water-wave" variant: `DelegateOperateH6095` swaps icons/labels, uses discrete
  `ViewPointSpeed` widgets when `isH6094`) and R1810 (333). Siblings H6092/H6093/H609D/H7070/H7071 use different
  operate/DIY formats (`H609dOperateModeController`, `MultipleOperateController` cmd 0x56, `DiyModeComposeController`) —
  **do not** use those for H6095.
* H6095-only: 7 colour pieces (`getColorPieceSize`), operate-mode zone commands `33 05 0c 02 01/02`, the DIY 0x58
  layer engine with WenLi/JiGuang, timer/sleep/wake H6093 layouts (case 4 of `TimerConfig`).
* Scene ext params (speed/direction) come from `H6095DetailConfig$addConfig$9` → `SceneViewModeH6095` +
  `DelegateSceneH6095` ext-param config.
* `controller_type_lamp_effect_change` (0x42) and `GET_OPERATE_INFO` (0x43): no H6095 caller found.

## 13. Live-verification checklist
1. Zone index ↔ physical position (mask bit 0..6).
2. Relative-brightness byte range (0..100 vs 1..100) and whether 0 blanks a zone.
3. Both layers off via `33 05 0c 01 00 xx 00 …` (app forbids it).
4. Firefly/blink ↔ app labels "Orbit"/"Twinkle".
5. Type-5 scene replay from cached data (first-byte `0x50` stripped) and whether code-only replays.
6. DIY payload accepted without the `0x50` tag; a3 multi-packets accepted through LAN `ptReal`.
7. Volume range; `33 30 02` (BT speaker) and `33 33` (disconnect) semantics.
8. Timer type bit (1 = ON?) and repeat-day bit order; time-zone sign in `33 09`.
9. Whether `ee`/`aa` replies are delivered over LAN (UDP 4002) at all.
10. Bulk read `ac 03 02 34 a5` reply layout.

## 14. Live verification (2026-12-10)

Method: packets sent over **LAN ptReal** (UDP 4003, one datagram may carry several packets), then the Govee Home
app was re-opened on the phone so it re-reads the state over BLE; the app showed exactly what was sent.
The app only refreshes on reconnect (leave the device page and re-enter).

| Item | Result |
|---|---|
| Zone colour `33 05 0c 02 01` + mask | OK. bit 0..5 = outer ring of the app wheel, clockwise starting top-left; bit 6 = centre |
| Zone brightness `33 05 0c 02 02` | OK, 0..100; 0 is accepted (app shows 0 %) |
| Layers `33 05 0c 01` | OK: nebula on/off + speed, stars on/off + brightness, firefly ("Lucciola") + speed, blink ("Luccichio") + speed |
| Both layers off | accepted by the device (the app UI forbids it) |
| Scenes | 69 scenes, all sceneType 5 except "White Light" (code 99). List + params from the public endpoint `https://app2.govee.com/appsku/v1/light-effect-libraries?sku=H6095` (the integration ships the names, codes and parameters in `custom_components/govee_h6095/scenes.json`). `a3 … 0x58` data (0x50 tag stripped) + `33 05 04 <code>` in one ptReal datagram: app shows the scene as active |
| White noise `33 31 01 07` / volume `33 32` | OK (track 7 = "Fiume"/Stream, volume 5 shown) |
| Auto-off `33 30 05 01 01 5a 5a` / off | OK (app: "si spegne dopo 1 ora 30 minuti") |
| Settings `33 30 03` (pairing sound), `33 30 04` ("Accensione silenziosa") | OK both directions |
| Timers `33 23` | OK. ET bit0: 1 = turn ON, 0 = turn OFF; bit7 = enabled. Repeat: `00` = every day, `80|bits` with bit0 = Monday, bit1 = Tuesday…; `80` = no repeat |
| LAN read-back | `devStatus` only reports onOff + brightness (+ last whole-device colour). `aa` reads over ptReal get no reply |
| BLE from Linux (bleak) | connects, but `aa` reads on 2b11 get no notification (probably needs the app's handshake). Not needed |
| Device IP | Plain DHCP: the address can change. The multicast scan reply carries a stable `device` id to find it again |

| Sleep `33 11` | OK. Values read back by the app (duration, stars, sound, track). With EN=1 and 10 min the app shows the countdown and the projector turns itself off at the end. **5 min is ignored** (app shows 10 min, disabled): minimum 10. During the fade `devStatus` keeps reporting the starting brightness |
| Wake-up `33 12` | Stored and read back by the app exactly (07:15 Mon-Fri = repeat `9f`, fade 20 min, end brightness 70 %, stars, custom colour). The actual morning trigger has not been watched |

Not verified live: DIY (`33 05 0a fe 00`, same 0x58 engine as scenes), BT-speaker
pairing switch, DreamView laser, clock sync `33 09`.

Tools: `h6095.py` (CLI + library, LAN only), `custom_components/govee_h6095` (Home Assistant integration),
and a phone running the Govee app, re-read over adb after each command.
