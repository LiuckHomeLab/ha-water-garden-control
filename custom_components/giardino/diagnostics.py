"""Diagnostica Water & Garden Control."""
from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import DOMAIN, VERSION


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    runtime = hass.data[DOMAIN][entry.entry_id]
    result: dict[str, Any] = {"version": VERSION, "modules": runtime.modules}
    if runtime.irrigation is not None:
        result["irrigation"] = {
            "zones": len(runtime.irrigation.zones),
            "schedules": len(runtime.irrigation.schedules),
            "state": runtime.irrigation.stato,
        }
    if runtime.home_water is not None:
        result["home_water"] = {
            "config": dict(runtime.home_water.cfg),
            "readings": dict(runtime.home_water.readings),
            "logic": runtime.home_water.logic.summary(),
        }
    return result
