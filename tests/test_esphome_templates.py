"""Test strutturali dei template ESPHome (senza hardware, senza ESPHome CLI).

Validano: YAML parsabile (tag !secret gestiti), substitutions presenti,
unita' attese da Water & Garden Control, nessun segreto reale, nessun default
personale, lettura sale invalida -> unknown (mai 100% inventato).
La validazione vera resta `esphome config` + prova sul banco.
"""

import pathlib
import re

import yaml

ESPHOME_DIR = pathlib.Path(__file__).resolve().parents[1] / "esphome"
TEMPLATES = [
    "salt-level.yaml",
    "water-meter-house.yaml",
    "water-meter-garden-battery.yaml",
    "cellar-combined.yaml",
]


class _Loader(yaml.SafeLoader):
    pass


_Loader.add_multi_constructor(
    "tag:yaml.org,2002:secret", lambda loader, suffix, node: "!secret"
)
# ESPHome usa !secret come tag locale: registralo esplicitamente.
yaml.add_constructor(
    "!secret", lambda loader, node: "!secret", Loader=_Loader
)


def load(name):
    text = (ESPHOME_DIR / name).read_text(encoding="utf-8")
    return text, yaml.load(text, Loader=_Loader)


def sensors_by_name(cfg):
    return {s.get("name"): s for s in cfg.get("sensor", []) if s.get("name")}


def test_all_templates_parse_and_have_substitutions():
    for name in TEMPLATES:
        _, cfg = load(name)
        assert cfg["substitutions"]["device_name"]
        assert cfg["esphome"]["name"] == "${device_name}"
        # Segreti solo via !secret, mai valori inline.
        assert cfg["api"]["encryption"]["key"] == "!secret"
        assert cfg["wifi"]["ssid"] == "!secret"
        assert cfg["wifi"]["password"] == "!secret"


def test_no_real_secrets_or_personal_defaults():
    for path in ESPHOME_DIR.rglob("*"):
        if path.is_file():
            text = path.read_text(encoding="utf-8")
            assert "notify." not in text, path
            assert "558" not in text, path  # nessun offset personale
            for match in re.finditer(r"password:\s*\"([^\"]+)\"", text):
                assert match.group(1).startswith("CHANGE_ME"), (path, match.group(1))


def test_secrets_example_only_placeholders():
    _, cfg = load("secrets.example.yaml")
    assert cfg
    for value in cfg.values():
        assert str(value).startswith("CHANGE_ME")


def test_salt_level_percent_unknown_on_invalid():
    for name in ("salt-level.yaml", "cellar-combined.yaml"):
        text, cfg = load(name)
        subs = cfg["substitutions"]
        for key in ("distance_full_cm", "distance_empty_cm", "blind_zone_cm",
                    "low_threshold_pct"):
            assert key in subs, (name, key)
        salt = sensors_by_name(cfg)["Salt level"]
        assert salt["unit_of_measurement"] == "%"
        # Lettura invalida / zona cieca -> unknown, mai un livello inventato.
        assert "isnan(d)" in salt["lambda"]
        assert "return {}" in salt["lambda"]
        assert "return 100" not in text
        ultrasonic = [s for s in cfg["sensor"] if s["platform"] == "ultrasonic"]
        assert ultrasonic and ultrasonic[0]["unit_of_measurement"] == "cm"
        filters = str(ultrasonic[0]["filters"])
        assert "median" in filters


def test_house_meter_flow_totals_and_debounce():
    for name in ("water-meter-house.yaml", "cellar-combined.yaml"):
        _, cfg = load(name)
        assert "liters_per_pulse" in cfg["substitutions"]
        assert "debounce" in cfg["substitutions"]
        by_name = sensors_by_name(cfg)
        assert by_name["Water flow"]["unit_of_measurement"] == "L/min"
        assert by_name["Water total liters"]["unit_of_measurement"] == "L"
        assert by_name["Water total liters"]["state_class"] == "total_increasing"
        assert by_name["Water total"]["unit_of_measurement"] == "m³"
        pulse = [s for s in cfg["sensor"] if s["platform"] == "pulse_meter"][0]
        assert pulse["internal_filter"] == "${debounce}"
        # Totale persistente in flash.
        globals_ = {g["id"]: g for g in cfg["globals"]}
        assert globals_["total_pulses"]["restore_value"] is True
        # Offset generico: default 0, nessun valore personale.
        offset = cfg["number"][0]
        assert offset["initial_value"] == 0


def test_garden_battery_ulp_deep_sleep_heartbeat():
    text, cfg = load("water-meter-garden-battery.yaml")
    assert cfg["esp32"]["variant"] == "esp32s3"
    assert cfg["esp32_ulp"]["sources"] == ["ulp/garden-pulse-counter.c"]
    assert cfg["deep_sleep"]["sleep_duration"] == "${heartbeat}"
    assert cfg["substitutions"]["heartbeat"] == "24h"
    # Niente fallback AP a batteria.
    assert "ap" not in cfg["wifi"]
    by_name = sensors_by_name(cfg)
    assert by_name["Garden water total liters"]["unit_of_measurement"] == "L"
    assert by_name["Garden water total"]["unit_of_measurement"] == "m³"
    ulp_c = (ESPHOME_DIR / "ulp" / "garden-pulse-counter.c").read_text(
        encoding="utf-8"
    )
    assert "PULSES_PER_WAKE" in ulp_c
    assert "ulp_riscv_wakeup_main_processor" in ulp_c
    assert "total_pulses" in ulp_c  # esposto come ulp_total_pulses
    assert "ulp_total_pulses" in text
