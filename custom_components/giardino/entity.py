"""Entità base Water & Garden Control.

Gli unique_id e suggested_object_id irrigazione restano quelli storici
Giardino; il device conserva gli stessi identifiers.
"""

from __future__ import annotations

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, NAME, VERSION
from .engine import GiardinoEngine


def device_info(entry_id: str) -> DeviceInfo:
    return DeviceInfo(
        identifiers={(DOMAIN, entry_id)},
        name=NAME,
        manufacturer="LiuckHomeLab",
        model="Irrigazione e acqua casa modulari",
        sw_version=VERSION,
    )


class GiardinoEntity(Entity):
    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, engine: GiardinoEngine, key: str, name: str, object_id: str) -> None:
        self.engine = engine
        self._attr_unique_id = f"{engine.entry.entry_id}_{key}"
        self._attr_name = name
        self._attr_suggested_object_id = object_id
        self._attr_device_info = device_info(engine.entry.entry_id)

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                f"{DOMAIN}_update_{self.engine.entry.entry_id}",
                self._handle_update,
            )
        )

    @callback
    def _handle_update(self) -> None:
        self.async_write_ha_state()


class HomeWaterEntity(Entity):
    """Base modulo Acqua casa; chiavi prefissate ``water_``."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, manager, key: str, name: str) -> None:
        self._manager = manager
        self._attr_unique_id = f"{manager.entry.entry_id}_water_{key}"
        self._attr_name = name
        self._attr_suggested_object_id = f"water_garden_control_{key}"
        self._attr_device_info = device_info(manager.entry.entry_id)

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._manager.add_listener(self.async_write_ha_state))
