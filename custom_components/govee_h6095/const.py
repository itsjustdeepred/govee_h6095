"""Constants for the Govee H6095 local integration."""
DOMAIN = "govee_h6095"
CONF_DEVICE = "device"
PORT_SCAN = 4001
PORT_LISTEN = 4002
PORT_CMD = 4003
MCAST = "239.255.255.250"
SKU = "H6095"
ZONES = 7
TRACKS = [
    "deep_sea", "night_sky", "lullaby", "valley_birds", "insects_birds", "drizzle", "stream",
    "waves", "bonfire", "raindrops", "birdsong", "breeze_over_water", "wind", "quiet",
    "cheerful_tune", "silent_night", "clock_ticking", "train",
]
TIMER_SLOTS = 4
# repeat option -> list of weekdays (0 = Monday); None = every day, [] = once
REPEATS = {"daily": None, "once": [], "weekdays": [0, 1, 2, 3, 4], "weekend": [5, 6]}
# Sleep / wake-up fades (checked on the projector 10/12/2026: sleep runs and turns off, wake is stored).
ENABLE_FADES = True
