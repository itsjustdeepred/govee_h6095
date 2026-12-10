"""Base entity."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from .const import DOMAIN
from .hub import H6095Hub


class H6095Entity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, hub: H6095Hub, key: str) -> None:
        self.hub = hub
        self._attr_unique_id = f"{hub.device_id}_{key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, hub.device_id)},
            name=hub.entry.title,
            manufacturer="Govee",
            model="H6095",
            sw_version=hub.entry.data.get("wifiVersionSoft"),
        )

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.hub.add_listener(self.async_write_ha_state))

    @property
    def available(self) -> bool:
        return self.hub.available
