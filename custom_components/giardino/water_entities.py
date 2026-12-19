"""Entità modulo Acqua casa (create solo se il modulo è attivo)."""
from __future__ import annotations

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity, SensorStateClass
from homeassistant.const import PERCENTAGE, UnitOfPower, UnitOfVolumeFlowRate

from .entity import HomeWaterEntity

_BINARY = {
    "problem": ("Problema acqua casa", "problem", "mdi:water-alert"),
    "salt_low": ("Sale addolcitore basso", "salt_low", "mdi:shaker-outline"),
    "leak_suspected": ("Possibile perdita acqua", "leak_suspected", "mdi:water-alert-outline"),
    "high_consumption": ("Consumo acqua anomalo", "high_consumption", "mdi:water-plus"),
    "night_flow": ("Flusso acqua notturno", "night_flow", "mdi:weather-night"),
    "pump_long_run": ("Pompa in marcia lunga", "pump_long_run", "mdi:pump"),
    "pump_frequent_starts": ("Avviamenti pompa frequenti", "pump_frequent_starts", "mdi:pump-off"),
    "pump_offline": ("Pompa non raggiungibile", "pump_offline", "mdi:pump-off"),
}


class HomeWaterStatusSensor(HomeWaterEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = ["ok", "problem", "unknown"]
    _attr_icon = "mdi:water-check"

    def __init__(self, manager):
        super().__init__(manager, "status", "Acqua casa stato")

    @property
    def native_value(self):
        problem = self._manager.logic.conditions["problem"]
        return "unknown" if problem is None else ("problem" if problem else "ok")

    @property
    def extra_state_attributes(self):
        summary = self._manager.logic.summary()
        return {
            "modulo": "acqua_casa",
            "active_problems": summary["active_problems"],
            "unknown_conditions": summary["unknown_conditions"],
            "configured_sensors": {
                k: v for k, v in self._manager.cfg.items() if k.endswith("_entity")
            },
            "readings": self._manager.readings,
        }


class HomeWaterReadingSensor(HomeWaterEntity, SensorEntity):
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, manager, key, name, reading_key, unit, icon, device_class=None):
        super().__init__(manager, key, name)
        self._reading_key = reading_key
        self._attr_native_unit_of_measurement = unit
        self._attr_icon = icon
        if device_class is not None:
            self._attr_device_class = device_class

    @property
    def native_value(self):
        value = self._manager.readings.get(self._reading_key)
        return None if value is None else round(float(value), 1)


class HomeWaterTotalFlowSensor(HomeWaterEntity, SensorEntity):
    _attr_device_class = SensorDeviceClass.VOLUME_FLOW_RATE
    _attr_native_unit_of_measurement = UnitOfVolumeFlowRate.LITERS_PER_HOUR
    _attr_state_class = SensorStateClass.MEASUREMENT
    _attr_icon = "mdi:water-pump"

    def __init__(self, manager):
        super().__init__(manager, "total_flow", "Portata acqua totale")

    @property
    def native_value(self):
        values = []
        for config_key, reading_key in (
            ("house_consumption_entity", "house_flow_lph"),
            ("garden_consumption_entity", "garden_flow_lph"),
        ):
            if self._manager.cfg.get(config_key):
                value = self._manager.readings.get(reading_key)
                if value is None:
                    return None
                values.append(float(value))
        return round(sum(values), 1) if values else None


def home_water_sensors(manager):
    return [
        HomeWaterStatusSensor(manager),
        HomeWaterReadingSensor(manager, "salt_level", "Livello sale addolcitore", "salt_pct", PERCENTAGE, "mdi:shaker-outline"),
        HomeWaterReadingSensor(manager, "house_flow", "Portata acqua casa", "house_flow_lph", UnitOfVolumeFlowRate.LITERS_PER_HOUR, "mdi:water", SensorDeviceClass.VOLUME_FLOW_RATE),
        HomeWaterReadingSensor(manager, "garden_flow", "Portata acqua giardino", "garden_flow_lph", UnitOfVolumeFlowRate.LITERS_PER_HOUR, "mdi:sprinkler-variant", SensorDeviceClass.VOLUME_FLOW_RATE),
        HomeWaterTotalFlowSensor(manager),
        HomeWaterReadingSensor(manager, "pump_power", "Potenza pompa", "pump_power_w", UnitOfPower.WATT, "mdi:pump", SensorDeviceClass.POWER),
    ]


class HomeWaterConditionBinarySensor(HomeWaterEntity, BinarySensorEntity):
    _attr_device_class = BinarySensorDeviceClass.PROBLEM

    def __init__(self, manager, key, name, condition, icon):
        super().__init__(manager, key, name)
        self._condition = condition
        self._attr_icon = icon

    @property
    def is_on(self):
        return self._manager.logic.conditions[self._condition]


def home_water_binary_sensors(manager):
    return [
        HomeWaterConditionBinarySensor(manager, key, name, condition, icon)
        for key, (name, condition, icon) in _BINARY.items()
    ]
