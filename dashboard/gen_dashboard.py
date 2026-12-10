#!/usr/bin/env python3
"""Build the Lovelace config for the H6095 dashboard -> dashboard.json (native cards only)."""
import json, os
P = "star_light_projector"
scenes = json.load(open(os.path.join(os.path.dirname(__file__), "../custom_components/govee_h6095/scenes.json")))
CAT = {"Natural": ("Natura", "mdi:pine-tree"), "Sleep": ("Riposo", "mdi:sleep"), "Universe": ("Universo", "mdi:creation"),
       "Festival": ("Festa", "mdi:party-popper"), "Life": ("Vita", "mdi:sofa"), "Emotion": ("Emozioni", "mdi:heart")}

def heading(t, icon): return {"type": "heading", "heading": t, "icon": icon, "heading_style": "title"}
def ent(e, name, icon=None):
    d = {"entity": e, "name": name}
    if icon: d["icon"] = icon
    return d
def light_tile(e, name, cols, icon=None):
    d = {"type": "tile", "entity": e, "name": name, "features": [{"type": "light-brightness"}],
         "tap_action": {"action": "more-info"}, "icon_tap_action": {"action": "toggle"},
         "grid_options": {"columns": cols}}
    if icon: d["icon"] = icon
    return d

sections = []
sections.append({"type": "grid", "cards": [
    heading("Proiettore", "mdi:star-shooting"),
    light_tile(f"light.{P}", "Tutte le zone", 12, "mdi:star-shooting"),
    {"type": "entities", "state_color": True, "entities": [
        ent(f"switch.{P}_nebula", "Nebulosa", "mdi:weather-fog"),
        ent(f"number.{P}_nebula_speed", "Velocità nebulosa", "mdi:speedometer"),
        ent(f"switch.{P}_stars", "Stelle", "mdi:star-four-points"),
        ent(f"number.{P}_star_brightness", "Luminosità stelle", "mdi:brightness-6"),
        ent(f"switch.{P}_stars_firefly", "Lucciola", "mdi:bee"),
        ent(f"number.{P}_firefly_speed", "Velocità lucciola", "mdi:speedometer"),
        ent(f"switch.{P}_stars_twinkle", "Luccichio", "mdi:shimmer"),
        ent(f"number.{P}_twinkle_speed", "Velocità luccichio", "mdi:speedometer"),
    ]},
]})
ZN = ["Zona 1 · alto sx", "Zona 2 · alto", "Zona 3 · alto dx", "Zona 4 · basso dx", "Zona 5 · basso", "Zona 6 · basso sx", "Zona 7 · centro"]
sections.append({"type": "grid", "cards": [
    heading("Zone nebulosa", "mdi:chart-donut-variant"),
    *[light_tile(f"light.{P}_zone_{i+1}", ZN[i], 12 if i == 6 else 6, "mdi:circle-slice-1" if i < 6 else "mdi:circle") for i in range(7)],
    {"type": "markdown", "content": "Tocca una zona per scegliere il colore. Le zone 1–6 sono l'anello dell'app Govee in senso orario da in alto a sinistra, la 7 è il centro."},
]})
sections.append({"type": "grid", "cards": [
    heading("Suono", "mdi:music-note"),
    {"type": "entities", "state_color": True, "entities": [
        ent(f"switch.{P}_white_noise", "Rumore bianco", "mdi:waveform"),
        ent(f"select.{P}_white_noise_track", "Traccia", "mdi:playlist-music"),
        ent(f"number.{P}_volume", "Volume", "mdi:volume-high"),
    ]},
    heading("Impostazioni", "mdi:cog"),
    {"type": "entities", "state_color": True, "entities": [
        ent(f"number.{P}_auto_off", "Spegnimento automatico (0 = mai)", "mdi:timer-off-outline"),
        ent(f"switch.{P}_silent_power_on", "Accensione silenziosa", "mdi:bell-off"),
        ent(f"switch.{P}_pairing_sound", "Suono di associazione", "mdi:volume-source"),
        ent(f"switch.{P}_bluetooth_speaker_pairing", "Associazione altoparlante Bluetooth", "mdi:bluetooth-audio"),
        ent(f"switch.{P}_dreamview_laser", "Laser DreamView", "mdi:laser-pointer"),
    ]},
]})
tcards = [heading("Timer del proiettore", "mdi:timer-outline")]
for n in range(1, 5):
    tcards.append({"type": "entities", "state_color": True, "title": f"Timer {n}", "entities": [
        ent(f"switch.{P}_timer_{n}", "Attivo", "mdi:timer-check-outline"),
        ent(f"time.{P}_timer_{n}_time", "Ora", "mdi:clock-outline"),
        ent(f"select.{P}_timer_{n}_action", "Azione", "mdi:power"),
        ent(f"select.{P}_timer_{n}_repeat", "Ripetizione", "mdi:calendar-refresh"),
    ], "grid_options": {"columns": 12}})
sections.append({"type": "grid", "cards": tcards})
sections.append({"type": "grid", "cards": [
    heading("Riposo e sveglia", "mdi:weather-night"),
    {"type": "entities", "state_color": True, "title": "Riposo", "entities": [
        ent(f"switch.{P}_sleep_fade", "Avvia riposo adesso", "mdi:sleep"),
        ent(f"number.{P}_sleep_fade_duration", "Durata", "mdi:timer-sand"),
    ]},
    {"type": "entities", "state_color": True, "title": "Sveglia", "entities": [
        ent(f"switch.{P}_wake_up_fade", "Attiva", "mdi:weather-sunset-up"),
        ent(f"time.{P}_wake_up_time", "Ora", "mdi:clock-outline"),
        ent(f"select.{P}_wake_up_repeat", "Ripetizione", "mdi:calendar-refresh"),
        ent(f"number.{P}_wake_up_fade_duration", "Durata dissolvenza", "mdi:timer-sand"),
        ent(f"number.{P}_wake_up_brightness", "Luminosità finale", "mdi:brightness-6"),
    ]},
    {"type": "entities", "state_color": True, "title": "Opzioni", "entities": [
        ent(f"switch.{P}_fades_with_white_noise", "Con rumore bianco", "mdi:waveform"),
        ent(f"switch.{P}_wake_up_with_custom_colour", "Sveglia con il colore della luce principale", "mdi:palette"),
    ]},
    {"type": "markdown", "content": "Riposo abbassa luce e suono nel tempo scelto e poi spegne. Sveglia li alza fino all'ora impostata. Il rumore bianco usa la traccia e il volume scelti in Suono."},
]})
for key, (title, icon) in CAT.items():
    cards = [heading(f"Scene · {title}", icon)]
    for s in scenes:
        if s["category"] != key: continue
        cards.append({"type": "button", "name": s["name"], "show_icon": False, "show_name": True,
                      "tap_action": {"action": "perform-action", "perform_action": "light.turn_on",
                                     "target": {"entity_id": f"light.{P}"}, "data": {"effect": s["name"]}},
                      "grid_options": {"columns": 4, "rows": 1}})
    sections.append({"type": "grid", "cards": cards})

cfg = {"views": [{"title": "Proiettore", "path": "proiettore", "icon": "mdi:star-shooting", "type": "sections",
                  "max_columns": 3, "sections": sections,
                  "badges": [{"type": "entity", "entity": f"light.{P}", "name": "Scena", "show_name": True,
                              "state_content": "effect", "icon": "mdi:movie-open-star"}]}]}
json.dump(cfg, open(os.path.join(os.path.dirname(__file__), "dashboard.json"), "w"), ensure_ascii=False, indent=1)
print("sections", len(sections), "cards", sum(len(s["cards"]) for s in sections))
