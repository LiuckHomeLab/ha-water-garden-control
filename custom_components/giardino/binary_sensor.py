"""Sensore binario anomalia portata Giardino."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .engine import GiardinoEngine
from .entity import GiardinoEntity
from .water_entities import home_water_binary_sensors


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    runtime = hass.data[DOMAIN][entry.entry_id]
    entities = []
    if runtime.home_water is not None:
        entities += home_water_binary_sensors(runtime.home_water)
    engine: GiardinoEngine | None = runtime.irrigation
    # Solo con un sensore portata/consumo configurato.
    if engine is not None and engine.flow_settings.get("flow_sensor_entity"):
        entities.append(AnomaliaPortataSensor(engine))
    async_add_entities(entities)


class AnomaliaPortataSensor(GiardinoEntity, BinarySensorEntity):
    """On se un'anomalia di portata è attiva (solo segnalazione)."""

    _attr_icon = "mdi:water-alert"
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, engine: GiardinoEngine) -> None:
        super().__init__(
            engine, "anomalia_portata", "Anomalia portata",
            "giardino_anomalia_portata",
        )

    @property
    def is_on(self) -> bool:
        return bool(self.engine.anomalies)

    @property
    def extra_state_attributes(self) -> dict:
        return {
            "anomalie": self.engine.anomalies,
            "portata_misurata_l_min": self.engine.flow_lpm,
            "portata_attesa_l_min": self.engine.flow_expected_lpm,
            "ultima_anomalia": self.engine.last_anomaly,
        }
