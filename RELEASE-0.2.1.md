# Water & Garden Control 0.2.1

- Card: registrazioni protette da `customElements.get`, così rieseguire lo script nella stessa sessione frontend non blocca le altre card del file.
- CI: controllo automatico di allineamento versioni manifest / `VERSION` backend / `VERSION` card e registrazione risorsa Lovelace con `?v=VERSION` (`scripts/check_card_versions.py`).
- Compatibilità invariata: domain, entity_id, tipi card e configurazioni esistenti non cambiano.
