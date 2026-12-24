# Water & Garden Control 0.2.7

- **Card riepilogo Irrigazione, stile dal tema Habix**: con
  `accent_style` assente o `auto` (nuovo default) la card segue il
  tema Home Assistant attivo — **Habix Neutra** (A: tile 48×48
  neutra `#232527`, goccia chiara, stato nel testo) o **Habix
  Colorata** (B: tile 48×48 colorata per stato, come la 0.2.6) —
  leggendo la variabile CSS `--habix-accent-style` del tema e, in
  sua assenza, il nome del tema (`hass.themes.theme`).
- **Override esplicito** nella card, vince sempre sul tema:
  `accent_style: neutra`, `colorata` o `classic`. Il vecchio valore
  `habix` resta valido e equivale a `colorata`; un valore sconosciuto
  resta classico come prima.
- **Editor visivo**: selettore *Stile accenti* con Automatico
  (tema) / Neutra / Colorata / Classico; una configurazione esistente
  con `habix` si mostra come Colorata.
- Senza un tema Habix lo stile classico è invariato (icona tonda
  44×44, goccia colorata per stato, stessi testi e tocco). Card
  principale, entità e configurazione dell'integrazione non cambiano.
- Versioni allineate a 0.2.7 (manifest, `VERSION` backend e card,
  risorsa con `?v=0.2.7`).
