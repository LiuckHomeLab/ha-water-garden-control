"""Logica pura Water & Garden Control — Acqua casa, testabile fuori da Home Assistant.

Niente import HA e niente import relativi: i test caricano questo modulo
da solo. Qui vivono soglie, rilevamento anomalie (flusso continuo
notturno, consumo sopra soglia per una durata, pompa in marcia lunga /
avviamenti frequenti / offline, sale basso) e la regola delle notifiche:
solo transizioni reali tra due stati noti. La prima osservazione di ogni
condizione fa da baseline silenziosa (niente notifica allo startup), e
anche il ritorno da uno stato ignoto (sensore offline) è una nuova
baseline, così un riavvio o un buco di rete non genera falsi allarmi.

Le letture in ingresso (``readings``) sono già normalizzate dal layer HA:
``salt_pct`` (%), ``house_flow_lph`` / ``garden_flow_lph`` (L/h),
``pump_on`` (bool), ``pump_available`` (bool). ``None`` = sensore assente
o non disponibile: la condizione resta ignota, mai un dato inventato.
"""

from __future__ import annotations

import datetime as dt
import math
from dataclasses import dataclass, field

# Chiavi di configurazione (stesse stringhe salvate in config entry).
CONF_SALT_ENTITY = "salt_entity"
CONF_HOUSE_ENTITY = "house_consumption_entity"
CONF_GARDEN_ENTITY = "garden_consumption_entity"
CONF_PUMP_ENTITY = "pump_entity"
CONF_PUMP_POWER_ENTITY = "pump_power_entity"
CONF_NOTIFY_SERVICE = "notify_service"
CONF_SALT_LOW_PCT = "salt_low_threshold_pct"
CONF_FLOW_THRESHOLD_LPH = "flow_threshold_lph"
CONF_FLOW_DURATION_MIN = "flow_duration_minutes"
CONF_NIGHT_START = "night_start"
CONF_NIGHT_END = "night_end"
CONF_NIGHT_FLOW_LPH = "night_flow_threshold_lph"
CONF_NIGHT_DURATION_MIN = "night_duration_minutes"
CONF_PUMP_MAX_RUN_MIN = "pump_max_run_minutes"
CONF_PUMP_MAX_STARTS = "pump_max_starts"
CONF_PUMP_STARTS_WINDOW_MIN = "pump_starts_window_minutes"
CONF_PUMP_POWER_THRESHOLD_W = "pump_power_threshold_w"

ENTITY_KEYS = (
    CONF_SALT_ENTITY,
    CONF_HOUSE_ENTITY,
    CONF_GARDEN_ENTITY,
    CONF_PUMP_ENTITY,
    CONF_PUMP_POWER_ENTITY,
)

# Default generici, documentati nel README. Nessun default personale:
# in particolare il servizio di notifica è vuoto finché non lo imposta
# l'utente, e nessun sensore è preselezionato.
DEFAULTS: dict = {
    CONF_NOTIFY_SERVICE: "",
    CONF_SALT_LOW_PCT: 20.0,
    CONF_FLOW_THRESHOLD_LPH: 100.0,
    CONF_FLOW_DURATION_MIN: 60.0,
    CONF_NIGHT_START: "01:00:00",
    CONF_NIGHT_END: "05:00:00",
    CONF_NIGHT_FLOW_LPH: 5.0,
    CONF_NIGHT_DURATION_MIN: 30.0,
    CONF_PUMP_MAX_RUN_MIN: 30.0,
    CONF_PUMP_MAX_STARTS: 6,
    CONF_PUMP_STARTS_WINDOW_MIN: 60.0,
    CONF_PUMP_POWER_THRESHOLD_W: 20.0,
}

CONDITIONS = (
    "salt_low",
    "high_consumption",
    "night_flow",
    "leak_suspected",
    "pump_long_run",
    "pump_frequent_starts",
    "pump_offline",
    "problem",
)


def effective_config(data: dict | None, options: dict | None) -> dict:
    """Configurazione effettiva da config entry data + options.

    L'options flow salva sempre la copia completa: se ``options`` non è
    vuoto vince per intero, così un campo svuotato in *Configura* resta
    svuotato e non "risorge" dal valore originale in ``data``.
    """
    source = dict(options) if options else dict(data or {})
    cfg = dict(DEFAULTS)
    for key, value in source.items():
        if value is None or (isinstance(value, str) and not value.strip()):
            if key in ENTITY_KEYS:
                cfg.pop(key, None)
            elif key == CONF_NOTIFY_SERVICE:
                cfg[key] = ""
            continue
        cfg[key] = value
    for key in ENTITY_KEYS:
        if not cfg.get(key):
            cfg.pop(key, None)
    return cfg


def parse_number(state) -> float | None:
    """Stato sensore -> float, oppure None se ignoto/non numerico."""
    if state is None:
        return None
    if isinstance(state, bool):
        return None
    try:
        value = float(str(state).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None
    if math.isnan(value) or math.isinf(value):
        return None
    return value


_VOLUME_TO_LITERS = {
    "l": 1.0,
    "liter": 1.0,
    "liters": 1.0,
    "litre": 1.0,
    "litres": 1.0,
    "m³": 1000.0,
    "m3": 1000.0,
    "gal": 3.785411784,
    "ml": 0.001,
}

_FLOW_TO_LPH = {
    "l/h": 1.0,
    "l/min": 60.0,
    "l/s": 3600.0,
    "m³/h": 1000.0,
    "m3/h": 1000.0,
    "m³/min": 60000.0,
    "gal/min": 227.124707,
    "gal/h": 3.785411784,
}


def is_flow_unit(unit: str | None) -> bool:
    return bool(unit) and "/" in str(unit)


def volume_to_liters(value: float | None, unit: str | None) -> float | None:
    """Volume cumulativo in litri. Unità assente = litri (documentato);
    unità sconosciuta = None, mai una conversione inventata."""
    if value is None:
        return None
    if not unit:
        return value
    factor = _VOLUME_TO_LITERS.get(str(unit).strip().lower())
    return None if factor is None else value * factor


def flow_to_lph(value: float | None, unit: str | None) -> float | None:
    """Portata in L/h. Unità assente = L/h (documentato)."""
    if value is None:
        return None
    if not unit:
        return value
    factor = _FLOW_TO_LPH.get(str(unit).strip().lower())
    return None if factor is None else value * factor


class FlowRateTracker:
    """Portata media (L/h) da un contatore cumulativo in litri.

    Prima lettura = baseline (portata ignota). Un calo del contatore
    (reset/sostituzione) azzera la baseline invece di produrre una
    portata negativa o un picco falso.
    """

    def __init__(self) -> None:
        self._last_value: float | None = None
        self._last_time: dt.datetime | None = None

    def reset(self) -> None:
        self._last_value = None
        self._last_time = None

    def update(self, now: dt.datetime, cumulative_liters: float | None) -> float | None:
        if cumulative_liters is None:
            self.reset()
            return None
        if self._last_value is None or self._last_time is None:
            self._last_value, self._last_time = cumulative_liters, now
            return None
        elapsed_h = (now - self._last_time).total_seconds() / 3600.0
        delta = cumulative_liters - self._last_value
        if elapsed_h <= 0:
            return None
        self._last_value, self._last_time = cumulative_liters, now
        if delta < 0:
            return None
        return delta / elapsed_h


def parse_time(value) -> dt.time | None:
    if isinstance(value, dt.time):
        return value
    try:
        parts = str(value).strip().split(":")
        return dt.time(int(parts[0]), int(parts[1]))
    except (ValueError, IndexError, AttributeError):
        return None


def in_night_window(moment: dt.time, start: dt.time, end: dt.time) -> bool:
    """Finestra notturna [start, end), anche a cavallo di mezzanotte."""
    if start == end:
        return False
    if start < end:
        return start <= moment < end
    return moment >= start or moment < end


@dataclass
class Event:
    """Transizione reale di una condizione (mai dalla baseline)."""

    condition: str
    active: bool
    detail: dict = field(default_factory=dict)


class WaterLogic:
    """Macchina a stati delle anomalie, alimentata a ogni lettura/tick."""

    def __init__(self, config: dict) -> None:
        self.cfg = {**DEFAULTS, **(config or {})}
        self.conditions: dict[str, bool | None] = {name: None for name in CONDITIONS}
        self._high_since: dt.datetime | None = None
        self._night_since: dt.datetime | None = None
        self._pump_on_since: dt.datetime | None = None
        self._pump_was_on: bool | None = None
        self._pump_starts: list[dt.datetime] = []

    # -- transizioni ----------------------------------------------------
    def _set(self, name: str, value: bool | None, events: list[Event], detail=None) -> None:
        previous = self.conditions[name]
        self.conditions[name] = value
        # Baseline: prima osservazione o ritorno da ignoto -> silenziosa.
        # Passaggio a ignoto -> silenzioso. Solo noto->noto diverso avvisa.
        if previous is None or value is None or previous == value:
            return
        events.append(Event(name, value, detail or {}))

    # -- valutazione ----------------------------------------------------
    def observe(self, now: dt.datetime, readings: dict) -> list[Event]:
        events: list[Event] = []
        salt = readings.get("salt_pct")
        house_flow = readings.get("house_flow_lph")
        pump_on = readings.get("pump_on")
        pump_available = readings.get("pump_available")

        # Sale basso: pari o sotto soglia.
        self._set(
            "salt_low",
            None if salt is None else salt <= float(self.cfg[CONF_SALT_LOW_PCT]),
            events,
            {"salt_pct": salt, "threshold_pct": self.cfg[CONF_SALT_LOW_PCT]},
        )

        # Consumo casa sopra soglia per la durata configurata.
        high = self._sustained(
            now,
            house_flow,
            float(self.cfg[CONF_FLOW_THRESHOLD_LPH]),
            float(self.cfg[CONF_FLOW_DURATION_MIN]),
            "_high_since",
        )
        self._set(
            "high_consumption", high, events,
            {"flow_lph": house_flow, "threshold_lph": self.cfg[CONF_FLOW_THRESHOLD_LPH]},
        )

        # Flusso continuo nella finestra notturna (possibile perdita).
        night = self._night(now, house_flow)
        self._set(
            "night_flow", night, events,
            {"flow_lph": house_flow, "threshold_lph": self.cfg[CONF_NIGHT_FLOW_LPH]},
        )

        leak = None
        if high or night:
            leak = True
        elif high is False and night is False:
            leak = False
        self._set("leak_suspected", leak, events, {"flow_lph": house_flow})

        # Pompa: offline, marcia lunga, avviamenti frequenti.
        self._set(
            "pump_offline",
            None if pump_available is None else not pump_available,
            events,
        )
        self._set("pump_long_run", self._pump_long_run(now, pump_on), events)
        self._set(
            "pump_frequent_starts", self._pump_frequent(now, pump_on), events,
            {"starts_in_window": len(self._pump_starts)},
        )

        watched = [self.conditions[name] for name in CONDITIONS if name != "problem"]
        if any(value is True for value in watched):
            problem: bool | None = True
        elif all(value is None for value in watched):
            problem = None
        else:
            problem = False
        self._set("problem", problem, events)
        return events

    def _sustained(self, now, flow, threshold, duration_min, attr) -> bool | None:
        if flow is None:
            setattr(self, attr, None)
            return None
        if flow <= threshold:
            setattr(self, attr, None)
            return False
        since = getattr(self, attr)
        if since is None:
            setattr(self, attr, now)
            since = now
        return (now - since).total_seconds() >= duration_min * 60.0

    def _night(self, now: dt.datetime, flow: float | None) -> bool | None:
        if flow is None:
            self._night_since = None
            return None
        start = parse_time(self.cfg[CONF_NIGHT_START]) or dt.time(1, 0)
        end = parse_time(self.cfg[CONF_NIGHT_END]) or dt.time(5, 0)
        if not in_night_window(now.time(), start, end):
            self._night_since = None
            return False
        return self._sustained(
            now,
            flow,
            float(self.cfg[CONF_NIGHT_FLOW_LPH]),
            float(self.cfg[CONF_NIGHT_DURATION_MIN]),
            "_night_since",
        )

    def _pump_long_run(self, now: dt.datetime, pump_on) -> bool | None:
        if pump_on is None:
            self._pump_on_since = None
            return None
        if not pump_on:
            self._pump_on_since = None
            return False
        if self._pump_on_since is None:
            self._pump_on_since = now
        limit = float(self.cfg[CONF_PUMP_MAX_RUN_MIN]) * 60.0
        return (now - self._pump_on_since).total_seconds() >= limit

    def _pump_frequent(self, now: dt.datetime, pump_on) -> bool | None:
        if pump_on is None:
            self._pump_was_on = None
            return None
        # Avviamento = transizione nota spenta -> accesa. La prima
        # osservazione (baseline) non conta come avviamento.
        if pump_on and self._pump_was_on is False:
            self._pump_starts.append(now)
        self._pump_was_on = pump_on
        window = float(self.cfg[CONF_PUMP_STARTS_WINDOW_MIN]) * 60.0
        self._pump_starts = [
            start for start in self._pump_starts
            if (now - start).total_seconds() <= window
        ]
        return len(self._pump_starts) > int(self.cfg[CONF_PUMP_MAX_STARTS])

    def summary(self) -> dict:
        return {
            "conditions": dict(self.conditions),
            "active_problems": [
                name for name in CONDITIONS
                if name != "problem" and self.conditions[name] is True
            ],
            "unknown_conditions": [
                name for name in CONDITIONS if self.conditions[name] is None
            ],
            "pump_starts_in_window": len(self._pump_starts),
        }
