"""Layer Home Assistant del modulo Acqua casa: letture, tick, notifiche.

La logica delle anomalie vive in ``logic.py`` (pura e testata); qui si
leggono gli stati delle entità configurate (tutte opzionali), si
normalizzano le unità e si inviano le notifiche configurate. Servizio di
notifica vuoto di default = nessuna notifica. Le notifiche partono solo
sugli eventi di transizione reale restituiti dalla logica (baseline
silenziosa allo startup).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import STATE_OFF, STATE_ON, STATE_UNAVAILABLE, STATE_UNKNOWN
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.util import dt as dt_util

from .water_logic import (
    CONF_GARDEN_ENTITY,
    CONF_HOUSE_ENTITY,
    CONF_NOTIFY_SERVICE,
    CONF_PUMP_ENTITY,
    CONF_PUMP_POWER_ENTITY,
    CONF_PUMP_POWER_THRESHOLD_W,
    CONF_SALT_ENTITY,
    Event,
    FlowRateTracker,
    WaterLogic,
    effective_config,
    flow_to_lph,
    is_flow_unit,
    parse_number,
    volume_to_liters,
)

_LOGGER = logging.getLogger(__name__)
TICK = timedelta(seconds=60)

# Etichette notifica (icona sempre all'inizio del titolo).
_LABELS = {
    "salt_low": ("⚠️ Sale addolcitore basso", "✅ Sale addolcitore ok"),
    "high_consumption": ("⚠️ Consumo acqua anomalo", "✅ Consumo acqua rientrato"),
    "night_flow": ("⚠️ Flusso d'acqua notturno continuo", "✅ Flusso notturno rientrato"),
    "leak_suspected": ("⚠️ Possibile perdita d'acqua", "✅ Possibile perdita rientrata"),
    "pump_long_run": ("⚠️ Pompa in marcia da troppo tempo", "✅ Pompa rientrata"),
    "pump_frequent_starts": ("⚠️ Avviamenti pompa frequenti", "✅ Avviamenti pompa rientrati"),
    "pump_offline": ("⚠️ Pompa non raggiungibile", "✅ Pompa di nuovo raggiungibile"),
}
# "problem" è l'aggregato: non notifica da solo, notificano le cause.
_NOTIFY_CONDITIONS = tuple(_LABELS)


class HomeWaterManager:
    """Stato corrente + valutazione periodica per una config entry."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry, config: dict | None = None) -> None:
        self.hass = hass
        self.entry = entry
        self.cfg = effective_config(config or {}, None)
        self.logic = WaterLogic(self.cfg)
        self.readings: dict = {
            "salt_pct": None,
            "house_flow_lph": None,
            "garden_flow_lph": None,
            "pump_on": None,
            "pump_available": None,
            "pump_power_w": None,
        }
        self._trackers = {
            CONF_HOUSE_ENTITY: FlowRateTracker(),
            CONF_GARDEN_ENTITY: FlowRateTracker(),
        }
        self._listeners: list[Callable[[], None]] = []
        self._unsubscribers: list[Callable[[], None]] = []

    # -- ciclo di vita ---------------------------------------------------
    async def async_start(self) -> None:
        entity_ids = [
            self.cfg[key]
            for key in (
                CONF_SALT_ENTITY, CONF_HOUSE_ENTITY, CONF_GARDEN_ENTITY,
                CONF_PUMP_ENTITY, CONF_PUMP_POWER_ENTITY,
            )
            if self.cfg.get(key)
        ]
        if entity_ids:
            self._unsubscribers.append(
                async_track_state_change_event(
                    self.hass, entity_ids, self._state_changed
                )
            )
        self._unsubscribers.append(
            async_track_time_interval(self.hass, self._tick, TICK)
        )
        # Prima valutazione = baseline silenziosa della logica.
        await self.async_evaluate()

    def async_stop(self) -> None:
        for unsubscribe in self._unsubscribers:
            unsubscribe()
        self._unsubscribers.clear()

    def add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(listener)

        def _remove() -> None:
            if listener in self._listeners:
                self._listeners.remove(listener)

        return _remove

    @callback
    def _state_changed(self, _event) -> None:
        self.hass.async_create_task(self.async_evaluate())

    @callback
    def _tick(self, _now) -> None:
        self.hass.async_create_task(self.async_evaluate())

    # -- letture ---------------------------------------------------------
    def _state(self, key: str):
        entity_id = self.cfg.get(key)
        if not entity_id:
            return None
        return self.hass.states.get(entity_id)

    def _numeric(self, key: str) -> tuple[float | None, str | None]:
        state = self._state(key)
        if state is None or state.state in (STATE_UNAVAILABLE, STATE_UNKNOWN):
            return None, None
        return parse_number(state.state), state.attributes.get("unit_of_measurement")

    def _flow_lph(self, key: str, now) -> float | None:
        """Portata L/h da sensore di portata o da contatore cumulativo."""
        if not self.cfg.get(key):
            return None
        value, unit = self._numeric(key)
        if value is None:
            self._trackers[key].reset()
            return None
        if is_flow_unit(unit):
            return flow_to_lph(value, unit)
        liters = volume_to_liters(value, unit)
        if liters is None:
            return None
        return self._trackers[key].update(now, liters)

    def _read_pump(self) -> tuple[bool | None, bool | None, float | None]:
        """(accesa, raggiungibile, potenza W); None = non configurata/ignoto."""
        configured = bool(
            self.cfg.get(CONF_PUMP_ENTITY) or self.cfg.get(CONF_PUMP_POWER_ENTITY)
        )
        if not configured:
            return None, None, None
        power, _unit = self._numeric(CONF_PUMP_POWER_ENTITY)
        state = self._state(CONF_PUMP_ENTITY)
        state_known = state is not None and state.state in (STATE_ON, STATE_OFF)
        available = power is not None or state_known
        if power is not None:
            threshold = float(self.cfg[CONF_PUMP_POWER_THRESHOLD_W])
            return power > threshold, True, power
        if state_known:
            return state.state == STATE_ON, True, None
        return None, available, None

    # -- valutazione + notifiche ----------------------------------------
    async def async_evaluate(self) -> None:
        now = dt_util.now()
        salt, _unit = self._numeric(CONF_SALT_ENTITY)
        pump_on, pump_available, pump_power = self._read_pump()
        self.readings = {
            "salt_pct": salt,
            "house_flow_lph": self._flow_lph(CONF_HOUSE_ENTITY, now),
            "garden_flow_lph": self._flow_lph(CONF_GARDEN_ENTITY, now),
            "pump_on": pump_on,
            "pump_available": pump_available,
            "pump_power_w": pump_power,
        }
        events = self.logic.observe(now, self.readings)
        for event in events:
            if event.condition in _NOTIFY_CONDITIONS:
                await self._async_notify(event)
        for listener in list(self._listeners):
            listener()

    async def _async_notify(self, event: Event) -> None:
        service = str(self.cfg.get(CONF_NOTIFY_SERVICE) or "").strip()
        if not service:
            return  # vuoto di default: nessuna notifica
        domain, _, name = service.partition(".")
        if not name:
            domain, name = "notify", domain
        title = _LABELS[event.condition][0 if event.active else 1]
        message = self._message(event)
        try:
            await self.hass.services.async_call(
                domain, name, {"title": title, "message": message}, blocking=False
            )
        except Exception:  # noqa: BLE001 - la notifica non deve rompere il monitor
            _LOGGER.exception("Notifica Acqua casa fallita (%s)", service)

    def _message(self, event: Event) -> str:
        detail = event.detail or {}
        if event.condition == "salt_low" and detail.get("salt_pct") is not None:
            return (
                f"Livello sale {detail['salt_pct']:.0f}% "
                f"(soglia {float(detail['threshold_pct']):.0f}%)."
            )
        if detail.get("flow_lph") is not None:
            return f"Portata casa {detail['flow_lph']:.0f} L/h."
        if event.condition == "pump_frequent_starts":
            return (
                f"{detail.get('starts_in_window', '?')} avviamenti nella "
                "finestra configurata."
            )
        return "Controlla le entità Water & Garden Control in Home Assistant."


# Alias interno di migrazione dal progetto Water Monitor.
WaterMonitorManager = HomeWaterManager
