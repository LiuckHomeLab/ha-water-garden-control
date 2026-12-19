"""Migrazione Giardino legacy -> Water & Garden Control modulare."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "custom_components" / "giardino"))
from modules import effective_modules, migrate_config, normalize_modules  # noqa: E402


def test_legacy_entry_becomes_irrigation_only_and_preserves_everything():
    data = {"zones": [{"id": "zona_1", "name": "Zona 1", "valve": "valve.zona_1"}], "schedules": [{"id": "a"}], "notify_service": ""}
    options = {"zones": data["zones"], "schedules": [], "master_enabled": False}
    migrated_data, migrated_options = migrate_config(data, options)
    assert migrated_data["modules"] == {"irrigation": True, "home_water": False}
    assert migrated_data["home_water"] == {}
    assert migrated_data["zones"] == data["zones"]
    assert migrated_options == options  # copia completa legacy non riscritta
    assert effective_modules({**migrated_data, **migrated_options}) == migrated_data["modules"]


def test_modules_can_be_enabled_separately():
    assert normalize_modules({"irrigation": False, "home_water": True}) == {"irrigation": False, "home_water": True}
    assert normalize_modules({"irrigation": True, "home_water": False}) == {"irrigation": True, "home_water": False}
    assert normalize_modules({"irrigation": False, "home_water": False}) == {"irrigation": True, "home_water": False}


def test_migration_is_idempotent_and_keeps_home_water_config():
    data = {"modules": {"irrigation": False, "home_water": True}, "home_water": {"salt_entity": "sensor.sale"}}
    once, _ = migrate_config(data, {})
    twice, _ = migrate_config(once, {})
    assert once == twice
    assert twice["home_water"] == {"salt_entity": "sensor.sale"}
