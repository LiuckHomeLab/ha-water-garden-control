"""Test statici card: editor visivi, selettore tipi nuovi, alias legacy."""
import json
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parents[1]
PKG = ROOT / "custom_components" / "giardino"
CARD = (PKG / "frontend" / "giardino-card.js").read_text()


def test_versioni_allineate():
    manifest = json.loads((PKG / "manifest.json").read_text())
    const = re.search(r'VERSION = "([^"]+)"',
                      (PKG / "const.py").read_text()).group(1)
    card = re.search(r'const VERSION = "([^"]+)"', CARD).group(1)
    assert manifest["version"] == const == card
    assert (ROOT / f"RELEASE-{manifest['version']}.md").exists()


def test_selettore_tipi_nuovi_alias_legacy():
    # Nel selettore solo i tipi nuovi con anteprima; alias giardino*
    # restano definiti per le dashboard esistenti, non registrati.
    assert 'type: "water-garden-control-card"' in CARD
    assert 'type: "water-garden-control-summary-card"' in CARD
    assert CARD.count("preview: true") == 2
    assert 'type: "giardino-card"' not in CARD
    assert 'type: "giardino-summary-card"' not in CARD
    assert 'customElements.define("giardino-card"' in CARD
    assert 'customElements.define("giardino-summary-card"' in CARD
    assert 'customElements.define("water-garden-control-card"' in CARD
    assert ('customElements.define("water-garden-control-summary-card"'
            in CARD)
    assert 'name: "Water & Garden Control"' in CARD
    assert 'name: "Water & Garden Control (riepilogo)"' in CARD


def test_editor_visivi_e_stub():
    assert CARD.count("static getConfigElement()") == 2
    for tag in ("water-garden-control-card-editor",
                "water-garden-control-summary-card-editor"):
        assert f'document.createElement("{tag}")' in CARD
        assert f'customElements.define("{tag}"' in CARD
    for campo in ("entity", "water_entity", "navigation_path"):
        assert f'name: "{campo}"' in CARD, campo
    assert "{ ...(config || {}) }" in CARD  # chiavi ignote preservate
    assert "delete out[f.name]" in CARD     # vuoti/default rimossi
    assert "water_entity: DEFAULT_WATER_ENTITY" in CARD  # stub principale
