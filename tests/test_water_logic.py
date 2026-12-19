"""Test logica pura Water & Garden Control Acqua casa, eseguibili fuori da Home Assistant."""

import datetime as dt
import pathlib
import sys

sys.path.insert(
    0, str(pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "giardino")
)

from water_logic import (  # noqa: E402
    FlowRateTracker,
    WaterLogic,
    effective_config,
    flow_to_lph,
    in_night_window,
    parse_number,
    volume_to_liters,
)

DAY = dt.datetime(2026, 12, 19, 12, 0)
NIGHT = dt.datetime(2026, 12, 19, 2, 0)


def readings(**kwargs):
    base = {
        "salt_pct": None,
        "house_flow_lph": None,
        "garden_flow_lph": None,
        "pump_on": None,
        "pump_available": None,
    }
    base.update(kwargs)
    return base


def conditions(events):
    return [(event.condition, event.active) for event in events]


# -- configurazione ------------------------------------------------------

def test_effective_config_defaults_no_personal_values():
    cfg = effective_config(None, None)
    assert cfg["notify_service"] == ""
    assert cfg["salt_low_threshold_pct"] == 20.0
    assert "salt_entity" not in cfg


def test_cleared_optional_field_does_not_resurrect():
    data = {"salt_entity": "sensor.sale", "notify_service": "notify.telefono"}
    options = {"salt_low_threshold_pct": 15}  # copia completa senza i campi svuotati
    cfg = effective_config(data, options)
    assert "salt_entity" not in cfg
    assert cfg["notify_service"] == ""
    assert cfg["salt_low_threshold_pct"] == 15


# -- parsing / unità -----------------------------------------------------

def test_parse_number():
    assert parse_number("42.5") == 42.5
    assert parse_number("unknown") is None
    assert parse_number("unavailable") is None
    assert parse_number(None) is None
    assert parse_number("nan") is None


def test_unit_conversions():
    assert volume_to_liters(2, "m³") == 2000
    assert volume_to_liters(5, None) == 5
    assert volume_to_liters(5, "furlongs") is None
    assert flow_to_lph(2, "L/min") == 120
    assert flow_to_lph(1, "m³/h") == 1000
    assert flow_to_lph(3, "parsec") is None


def test_flow_tracker_baseline_rate_and_reset():
    tracker = FlowRateTracker()
    assert tracker.update(DAY, 1000) is None  # baseline
    assert tracker.update(DAY + dt.timedelta(minutes=30), 1030) == 60.0
    assert tracker.update(DAY + dt.timedelta(minutes=60), 10) is None  # reset
    assert tracker.update(DAY + dt.timedelta(minutes=90), 40) == 60.0
    assert tracker.update(DAY + dt.timedelta(minutes=120), None) is None
    assert tracker.update(DAY + dt.timedelta(minutes=150), 100) is None  # nuova baseline


def test_night_window_wraps_midnight():
    assert in_night_window(dt.time(23, 30), dt.time(23, 0), dt.time(5, 0))
    assert in_night_window(dt.time(2, 0), dt.time(23, 0), dt.time(5, 0))
    assert not in_night_window(dt.time(12, 0), dt.time(23, 0), dt.time(5, 0))
    assert not in_night_window(dt.time(2, 0), dt.time(2, 0), dt.time(2, 0))


# -- baseline e transizioni ----------------------------------------------

def test_no_sensors_all_unknown_no_events():
    logic = WaterLogic({})
    assert logic.observe(DAY, readings()) == []
    assert logic.conditions["problem"] is None
    assert logic.summary()["active_problems"] == []


def test_salt_low_baseline_silent_then_transitions():
    logic = WaterLogic({})
    # Già basso allo startup: baseline, nessuna notifica.
    assert logic.observe(DAY, readings(salt_pct=10)) == []
    assert logic.conditions["salt_low"] is True
    # Rientro: transizione reale.
    events = logic.observe(DAY, readings(salt_pct=80))
    assert ("salt_low", False) in conditions(events)
    # Di nuovo basso (pari alla soglia conta): transizione reale.
    events = logic.observe(DAY, readings(salt_pct=20))
    assert ("salt_low", True) in conditions(events)
    assert ("problem", True) in conditions(events)


def test_return_from_unknown_is_new_baseline():
    logic = WaterLogic({})
    logic.observe(DAY, readings(salt_pct=80))
    logic.observe(DAY, readings(salt_pct=None))  # sensore offline
    assert logic.conditions["salt_low"] is None
    # Torna già basso: nessuna notifica (nuova baseline).
    assert logic.observe(DAY, readings(salt_pct=5)) == []
    assert logic.conditions["salt_low"] is True


# -- anomalie flusso -----------------------------------------------------

def test_high_consumption_needs_duration():
    logic = WaterLogic({"flow_threshold_lph": 100, "flow_duration_minutes": 60})
    logic.observe(DAY, readings(house_flow_lph=0))  # baseline
    logic.observe(DAY, readings(house_flow_lph=200))
    assert logic.conditions["high_consumption"] is False
    events = logic.observe(DAY + dt.timedelta(minutes=59), readings(house_flow_lph=200))
    assert ("high_consumption", True) not in conditions(events)
    events = logic.observe(DAY + dt.timedelta(minutes=60), readings(house_flow_lph=200))
    assert ("high_consumption", True) in conditions(events)
    assert ("leak_suspected", True) in conditions(events)
    # Flusso rientrato: azzera il timer e segnala il rientro.
    events = logic.observe(DAY + dt.timedelta(minutes=61), readings(house_flow_lph=0))
    assert ("high_consumption", False) in conditions(events)


def test_brief_flow_spike_does_not_alert():
    logic = WaterLogic({"flow_threshold_lph": 100, "flow_duration_minutes": 60})
    logic.observe(DAY, readings(house_flow_lph=0))
    logic.observe(DAY, readings(house_flow_lph=500))  # doccia
    logic.observe(DAY + dt.timedelta(minutes=10), readings(house_flow_lph=0))
    logic.observe(DAY + dt.timedelta(minutes=70), readings(house_flow_lph=500))
    assert logic.conditions["high_consumption"] is False


def test_night_flow_only_in_window():
    logic = WaterLogic({"night_flow_threshold_lph": 5, "night_duration_minutes": 30})
    logic.observe(NIGHT, readings(house_flow_lph=0))  # baseline
    logic.observe(NIGHT, readings(house_flow_lph=10))
    events = logic.observe(NIGHT + dt.timedelta(minutes=30), readings(house_flow_lph=10))
    assert ("night_flow", True) in conditions(events)
    assert ("leak_suspected", True) in conditions(events)


def test_daytime_low_flow_is_not_night_flow():
    logic = WaterLogic({"night_flow_threshold_lph": 5, "night_duration_minutes": 30})
    logic.observe(DAY, readings(house_flow_lph=10))
    logic.observe(DAY + dt.timedelta(hours=2), readings(house_flow_lph=10))
    assert logic.conditions["night_flow"] is False
    assert logic.conditions["leak_suspected"] is False


# -- pompa ---------------------------------------------------------------

def test_pump_long_run():
    logic = WaterLogic({"pump_max_run_minutes": 30})
    logic.observe(DAY, readings(pump_on=False, pump_available=True))
    logic.observe(DAY, readings(pump_on=True, pump_available=True))
    assert logic.conditions["pump_long_run"] is False
    events = logic.observe(
        DAY + dt.timedelta(minutes=30), readings(pump_on=True, pump_available=True)
    )
    assert ("pump_long_run", True) in conditions(events)
    events = logic.observe(
        DAY + dt.timedelta(minutes=31), readings(pump_on=False, pump_available=True)
    )
    assert ("pump_long_run", False) in conditions(events)


def test_pump_frequent_starts():
    logic = WaterLogic({"pump_max_starts": 3, "pump_starts_window_minutes": 60})
    moment = DAY
    logic.observe(moment, readings(pump_on=False, pump_available=True))
    for _ in range(3):
        moment += dt.timedelta(minutes=5)
        logic.observe(moment, readings(pump_on=True, pump_available=True))
        moment += dt.timedelta(minutes=1)
        logic.observe(moment, readings(pump_on=False, pump_available=True))
    assert logic.conditions["pump_frequent_starts"] is False  # 3 = soglia, non sopra
    moment += dt.timedelta(minutes=5)
    events = logic.observe(moment, readings(pump_on=True, pump_available=True))
    assert ("pump_frequent_starts", True) in conditions(events)
    # Fuori finestra gli avviamenti vecchi scadono.
    logic.observe(moment + dt.timedelta(minutes=2), readings(pump_on=False, pump_available=True))
    events = logic.observe(
        moment + dt.timedelta(minutes=90), readings(pump_on=False, pump_available=True)
    )
    assert ("pump_frequent_starts", False) in conditions(events)


def test_pump_offline_transition_only():
    logic = WaterLogic({})
    # Offline già allo startup: baseline silenziosa, ma condizione vera.
    assert logic.observe(DAY, readings(pump_available=False)) == []
    assert logic.conditions["pump_offline"] is True
    events = logic.observe(DAY, readings(pump_on=False, pump_available=True))
    assert ("pump_offline", False) in conditions(events)
    events = logic.observe(DAY, readings(pump_available=False))
    assert ("pump_offline", True) in conditions(events)


def test_pump_not_configured_stays_unknown():
    logic = WaterLogic({})
    logic.observe(DAY, readings(salt_pct=50))
    assert logic.conditions["pump_offline"] is None
    assert logic.conditions["pump_long_run"] is None
    assert logic.conditions["problem"] is False  # nessun problema noto
