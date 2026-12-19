"""Moduli Water & Garden Control e migrazione sicura della configurazione.

Puro e testabile fuori da Home Assistant. La compatibilità è il vincolo
principale: dominio, entity_id, unique_id e chiavi irrigazione esistenti
non vengono rinominati. Una entry Giardino legacy diventa Irrigazione
attiva + Acqua casa spenta, senza toccare zone/orari/opzioni.
"""
from __future__ import annotations

import copy

CONF_MODULES = "modules"
CONF_HOME_WATER = "home_water"
MODULE_IRRIGATION = "irrigation"
MODULE_HOME_WATER = "home_water"
MODULES = (MODULE_IRRIGATION, MODULE_HOME_WATER)


def normalize_modules(value, *, legacy: bool = False) -> dict[str, bool]:
    """Normalizza i moduli; legacy senza chiave = solo irrigazione."""
    if not isinstance(value, dict):
        value = {}
    modules = {
        MODULE_IRRIGATION: bool(value.get(MODULE_IRRIGATION, legacy)),
        MODULE_HOME_WATER: bool(value.get(MODULE_HOME_WATER, False)),
    }
    if not any(modules.values()):
        # Mai una entry vuota/inutilizzabile dopo una migrazione.
        modules[MODULE_IRRIGATION] = True
    return modules


def migrate_config(data: dict | None, options: dict | None) -> tuple[dict, dict]:
    """Restituisce copie migrate di data/options preservando ogni chiave.

    ``options`` legacy è una copia completa senza ``modules``: non la
    riscriviamo. I moduli migrati vivono in ``data`` e la fusione
    data+options li conserva finché l'utente non salva nuove opzioni.
    """
    new_data = copy.deepcopy(data or {})
    new_options = copy.deepcopy(options or {})
    effective = {**new_data, **new_options}
    legacy = CONF_MODULES not in effective
    modules = normalize_modules(effective.get(CONF_MODULES), legacy=legacy)
    new_data[CONF_MODULES] = modules
    if not isinstance(new_data.get(CONF_HOME_WATER), dict):
        new_data[CONF_HOME_WATER] = {}
    return new_data, new_options


def effective_modules(config: dict | None) -> dict[str, bool]:
    config = config or {}
    return normalize_modules(config.get(CONF_MODULES), legacy=CONF_MODULES not in config)


def home_water_config(config: dict | None) -> dict:
    value = (config or {}).get(CONF_HOME_WATER)
    return copy.deepcopy(value) if isinstance(value, dict) else {}
