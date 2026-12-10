<div align="center">

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="custom_components/govee_h6095/brand/dark_logo.png">
  <img src="custom_components/govee_h6095/brand/logo.png" alt="Govee H6095 Local" width="420">
</picture>

# Govee H6095 Local for Home Assistant

[![GitHub Release][releases-shield]][releases]
[![License][license-shield]][license]
[![hacs][hacs-shield]][hacs]
[![Maintainer][maintainer-shield]][maintainer]

[![Open your Home Assistant instance and show the integrations page.][my-ha-badge]][my-ha]
[![Open your Home Assistant instance and show the add integration page.][add-integration-badge]][add-integration]

</div>

Local control of the Govee Star Light Projector (Nebula), model H6095, with every function of the Govee Home app. No Govee account, no cloud, no Bluetooth: Home Assistant talks to the projector over your LAN.

> **Note**: This is an independent interoperability project, not affiliated with or endorsed by Govee. The commands were worked out from the Govee Home Android app and checked on a real H6095 (firmware 1.00.08 / Wi-Fi 1.00.27).

## How It Works

Govee's LAN API officially offers on/off, brightness and a single colour. It also has a pass-through command, `ptReal`, that forwards to the device the same 20-byte packets the app sends over Bluetooth. This integration builds those packets itself, so the zones, the star layer, the scenes, the white noise and the timers all travel over UDP on the local network.

The protocol notes are in [H6095_protocol.md](H6095_protocol.md).

## Features

- Whole projector: power, brightness, colour
- The 7 nebula zones as separate lights, each with its own colour and brightness
- Nebula and star layers: on/off, nebula speed, star brightness, firefly and twinkle effects with their speeds
- 69 scenes, exposed as light effects. The scene data ships with the integration, nothing is downloaded at runtime
- White noise: play/pause, 18 tracks, volume
- The 4 on-device timers (time, turn on / turn off, repetition, enabled)
- Sleep fade (dims light and sound, then turns off) and wake-up fade (raises them up to a set time)
- Auto off, silent power-on, pairing sound, Bluetooth speaker pairing, DreamView laser
- The projector is found by its device id, so a new DHCP address is picked up on its own
- English and Italian translations

## Limits

The LAN API only reports power and brightness. Everything else is **assumed state**: Home Assistant shows the last value it sent. If you change something from the Govee app or with the button on the projector, Home Assistant will not notice. Switches are plain toggles that show the last command sent.

Not implemented: DIY effects and the music mode (which uses the phone microphone in the app). Any packet can still be sent with the `govee_h6095.send_raw` action.

### Other Govee Models

Only the H6095 is supported. Many other Govee lights with LAN Control accept the same `ptReal` pass-through, so the same approach would probably work for them too, with their own packet formats. I don't own any other Govee product, so I have no way to test them. If you have one and want to try, the CLI's `raw` command and the `send_raw` action are a good place to start, and reports are welcome.

## Installation

### HACS (Recommended)

1. Open HACS in Home Assistant
2. Click the three dots in the top right corner and select "Custom repositories"
3. Add this repository URL: `https://github.com/itsjustdeepred/govee_h6095`
4. Select category: "Integration" and click "Add"
5. Find "Govee H6095 Local" in the list and click "Download"
6. Restart Home Assistant
7. Go to Settings → Devices & Services → Add Integration and search for "Govee H6095 Local"

### Manual Installation

1. Download or clone this repository
2. Copy the `custom_components/govee_h6095` folder to your Home Assistant `custom_components` directory
3. Restart Home Assistant
4. Go to Settings → Devices & Services → Add Integration and search for "Govee H6095 Local"

## Configuration

### On the Projector

In the Govee Home app open the projector, tap the gear icon and turn on **LAN Control**. This is the only step that needs the app.

### Network Requirements

- Home Assistant sends to the projector on **UDP 4003** and listens on **UDP 4002**. Only one program per host can use port 4002: remove the built-in *Govee lights local* integration, or anything else using the Govee LAN API, before adding this one.
- Automatic discovery uses multicast (`239.255.255.250:4001`), so Home Assistant and the projector must be on the same network. With the projector on another VLAN, type its IP address during setup and allow UDP 4003 towards it and UDP 4002 back.
- Once set up, the projector no longer needs internet access. Tested with its internet access blocked at the firewall; leave it DNS and NTP if you use the on-device timers, which depend on its clock.

### Setup Steps

1. Go to Settings → Devices & Services → Add Integration and search for "Govee H6095 Local"
2. Leave the address empty to search the network, or type the projector's IP address
3. The projector is added as one device

## Entities

| Platform | Entities |
| -------- | -------- |
| `light` | The projector (power, brightness, colour of all zones, scenes as effects); Zone 1 to Zone 7 (colour and brightness) |
| `switch` | Nebula, Stars, Stars firefly, Stars twinkle, White noise, Timer 1 to 4, Sleep fade, Wake-up fade; configuration: Fades with white noise, Wake-up with custom colour, Silent power-on, Pairing sound, Bluetooth speaker pairing, DreamView laser |
| `number` | Nebula speed, Star brightness, Firefly speed, Twinkle speed, Volume, Auto off (minutes, 0 = disabled), Sleep fade duration (10 to 240 min), Wake-up fade duration, Wake-up brightness |
| `select` | White noise track; Timer 1 to 4 action and repetition; Wake-up repeat |
| `time` | Timer 1 to 4 time; Wake-up time |

Zones 1 to 6 are the outer ring of the colour wheel in the Govee app, clockwise from the top left. Zone 7 is the centre.

Picking a colour, or changing a layer setting, takes the projector out of a scene and back to manual mode.

### Actions

`govee_h6095.set_timer` programs a timer slot with any set of weekdays:

```yaml
action: govee_h6095.set_timer
data:
  slot: 3
  time: "21:30:00"
  action: "off"
  days: [mon, tue, wed, thu, fri]
```

`govee_h6095.send_raw` sends packets as hex strings; padding and checksum are added for you:

```yaml
action: govee_h6095.send_raw
data:
  packets:
    - "33 31 01 07"
```

## Command Line Tool

`h6095.py` in the repository root does the same from a shell, with no dependencies:

```
python3 h6095.py --ip 192.168.1.50 scene Aurora
python3 h6095.py --ip 192.168.1.50 zone 2 00ff00 50
python3 h6095.py --ip 192.168.1.50 layers --nebula 1 --nebula-speed 30 --stars 1 --star-bri 60
```

## What Has Been Tested

Checked on a real projector, by sending the command over the LAN and reading the result back in the Govee app: zone colours and brightness, nebula and star layers, firefly and twinkle, white noise and volume, auto off, silent power-on, pairing sound, the 4 timers.

Scenes: all 69 use the same data format and one of them was checked end to end. The sleep fade was checked too (it counts down in the app and turns the projector off); the wake-up settings are stored and read back correctly, but the morning trigger itself has not been watched. Bluetooth speaker pairing and the DreamView laser follow the same notes but have not been checked on the device.

## Troubleshooting

### Projector Not Found

- Check that LAN Control is on in the Govee Home app
- Check that nothing else on the Home Assistant host is using UDP port 4002
- If the projector is on another network, add it by IP address

### Entities Unavailable

The projector did not answer the status request for about a minute. Check its Wi-Fi connection and, across VLANs, that replies to UDP 4002 are allowed.

### Home Assistant Shows the Wrong State

See [Limits](#limits). Send the setting again from Home Assistant to bring the two back in line.

## Requirements

- Home Assistant 2025.8.0 or later
- A Govee H6095 on Wi-Fi with LAN Control enabled
- No extra Python packages

## Credits

- **[wez/govee2mqtt](https://github.com/wez/govee2mqtt)** and its documentation of the Govee LAN API and of `ptReal`
- Govee's public [LAN API guide](https://app-h5.govee.com/user-manual/wlan-guide)

Reverse engineering for interoperability is permitted by Art. 6 of Directive 2009/24/EC. Govee is a trademark of its owner.

## Support

For issues, feature requests, or contributions, please visit the [GitHub repository](https://github.com/itsjustdeepred/govee_h6095).

## License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.

[releases-shield]: https://img.shields.io/github/release/itsjustdeepred/govee_h6095.svg
[releases]: https://github.com/itsjustdeepred/govee_h6095/releases
[license-shield]: https://img.shields.io/github/license/itsjustdeepred/govee_h6095.svg?cacheSeconds=3600
[license]: https://github.com/itsjustdeepred/govee_h6095/blob/main/LICENSE
[hacs-shield]: https://img.shields.io/badge/HACS-Custom-orange.svg
[hacs]: https://hacs.xyz
[maintainer-shield]: https://img.shields.io/badge/maintainer-@itsjustdeepred-blue.svg
[maintainer]: https://github.com/itsjustdeepred
[my-ha-badge]: https://my.home-assistant.io/badges/integrations.svg
[my-ha]: https://my.home-assistant.io/redirect/integrations/
[add-integration-badge]: https://my.home-assistant.io/badges/config_flow_start.svg
[add-integration]: https://my.home-assistant.io/redirect/config_flow_start/?domain=govee_h6095
