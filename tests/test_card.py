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


def test_accent_style_editor_e_retrocompatibilita():
    # Editor card riepilogo: Automatico (tema, default rimosso dalla
    # config pulita = assente) / Neutra / Colorata / Classico.
    assert ('name: "accent_style", label: "Stile accenti", '
            'default: "auto"') in CARD
    assert '{ value: "auto", label: "Automatico (tema)" }' in CARD
    assert '{ value: "neutra", label: "Neutra" }' in CARD
    assert '{ value: "colorata", label: "Colorata" }' in CARD
    assert '{ value: "originale", label: "Originale" }' in CARD
    assert '{ value: "classic", label: "Classico" }' in CARD
    # Retrocompatibilita': YAML esistente "habix" resta Colorata (B) in
    # render e nell'editor si mostra/salva come "colorata".
    assert 'if (v === "habix" || v === "colorata") return "colorata";' in CARD
    assert 'if (data.accent_style === "habix")' \
        ' data.accent_style = "colorata";' in CARD


def test_accent_style_risoluzione_tema():
    # Esplicito vince; assente/"auto" segue --habix-accent-style via
    # getComputedStyle(host), fallback nome tema; altrimenti classico.
    assert "function wgResolveAccentStyle(config, host, hass)" in CARD
    assert "if (explicit) return explicit;" in CARD
    assert 'getComputedStyle(host).getPropertyValue(' \
        '"--habix-accent-style")' in CARD
    assert "hass.themes.theme" in CARD
    assert 'theme.includes("habix") && theme.includes("neutra")' in CARD
    assert 'theme.includes("habix") && theme.includes("colorata")' in CARD
    assert 'theme.includes("habix") && theme.includes("original")' in CARD
    assert 'v === "originale" || v === "original"' in CARD
    assert 'return "classic";  // valore sconosciuto' in CARD
    assert ("const accentStyle = wgResolveAccentStyle(" in CARD
            and "this._config, this, this._hass" in CARD)
    assert 'const habix = accentStyle === "neutra" || accentStyle === "colorata";' in CARD
    assert 'const neutra = accentStyle === "neutra";' in CARD


def test_accent_style_tile_neutra_colorata_classico():
    # Classico invariato: icona 44x44 tonda, goccia 26 col colore
    # di stato classico, nessuna tile.
    assert ".gs-icon{width:44px;height:44px;border-radius:50%" in CARD
    assert 'width="26" height="26"' in CARD
    assert 'fill="${habix ? (neutra ? "#d7dade" : "#fff") : color}"' in CARD
    # Habix A/B: tile 48x48 raggio 14, goccia 28, gap/padding che
    # allineano la colonna testi alle altre card Home.
    assert ".gs-card.habix{gap:14px;padding:12px 16px}" in CARD
    assert (".gs-icon.habix{width:48px;height:48px;flex:0 0 48px;"
            "border-radius:14px}") in CARD
    assert ".gs-icon.habix svg{width:28px;height:28px" in CARD
    assert ".gs-card.habix .gs-texts{min-width:0;flex:1}" in CARD
    assert 'class="gs-card${habix ? " habix " + accentStyle : ""}"' in CARD
    assert 'class="gs-icon${habix ? " habix " + accentStyle : ""}"' in CARD
    # Neutra (A): tile #232527 (o variabile tema), goccia chiara,
    # testo stato leggibile.
    assert "var(--habix-tile-background,#232527)" in CARD
    assert 'neutra ? "#d7dade" : "#fff"' in CARD
    assert "color:var(--secondary-text-color,#a8adb3)" in CARD
    # Colorata (B): colore tile per stato reale, disattivata/non
    # disponibile neutra, attiva verde (zona/minuti nel testo), pausa
    # ambra, posticipata/pronta blu sobrio.
    assert 'habixColor = "#46545e", sub = "Non disponibile"' in CARD
    assert 'habixColor = "#1f6f63"' in CARD
    assert "min rimanenti" in CARD
    assert 'habixColor = "#a86a08"' in CARD
    assert CARD.count('habixColor = "#2f5f7f"') == 2
