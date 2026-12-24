# Water & Garden Control

![Water & Garden Control](custom_components/giardino/brand/logo.png)

App modulare per Home Assistant: **Irrigazione** e **Acqua casa**
attivabili separatamente, configurate da interfaccia, senza package YAML.
Zone e orari variabili, salto pioggia, bilancio idrico, litri stimati e
sicurezze per l'irrigazione; livello sale, portate e allarmi perdite per
l'acqua di casa.

> Compatibilità: il dominio resta `giardino`; entry, entity_id, unique_id,
> servizi `giardino.*` e card `custom:giardino-card` esistenti non cambiano.
> Una configurazione Giardino viene migrata a Irrigazione attiva e Acqua
> casa spenta, senza perdere zone, orari o opzioni.

| Card principale | Card riepilogo (Home) |
|---|---|
| ![Card Water & Garden Control](docs/images/card-irrigazione.png) | ![Card riepilogo irrigazione](docs/images/card-riepilogo.png) |

*Screenshot con dati di esempio.*

## Funzioni principali

- **Zone variabili**: aggiungi/modifica/rimuovi zone da *Configura* o dalla
  card (nome + valvola + **portata opzionale in L/min**).
- **Orari variabili**: ora, giorni della settimana, modalità **insieme**
  (tutte le zone partono insieme, ognuna si chiude alla sua durata) o
  **in sequenza** (una alla volta, in ordine). La durata sta nell'orario:
  la stessa zona può irrigare 10 minuti la sera e 5 la mattina.
- **Litri stimati e riepilogo stagionale** persistente per zona e totale,
  con reset manuale o automatico annuale. Portata ignota = nessuna stima,
  mai un numero inventato.
- **Salto pioggia / terreno bagnato** e **bilancio idrico** opzionali
  (spenti di default): saltano o posticipano l'avvio programmato, con
  motivo in card. L'avvio manuale non viene mai bloccato.
- **Anomalia portata / perdita** opzionale, solo segnalazione: flusso fuori
  dal ciclo, portata anomala rispetto alle zone attive, flusso continuo
  oltre il limite. Nessuna chiusura automatica delle valvole oltre alle
  sicurezze esistenti.
- **Avviso prima dell'avvio programmato** (predefinito 3 minuti) con
  pulsanti *Avvia ora*, *+10 minuti*, *+30 minuti* e *Annulla*.
- **Acqua casa**: livello sale addolcitore, portata/consumo casa e
  giardino, possibile perdita, flusso notturno, pompa lunga/frequente/
  offline. Sensori e notifiche opzionali, nessun default personale.
- **Card Lovelace incluse** con anteprima ed editor visivo: card completa
  con sezione ⚙️ **Configurazione** in plancia e card compatta di
  riepilogo per la Home.
- Template ESPHome in [`esphome/`](esphome/README.md): sale, contatore
  casa, contatore giardino a batteria e nodo combinato.

## Installazione

### Marketplace (repository personalizzato)

1. Impostazioni → **Marketplace** → **Aggiungi da link** → inserisci
   `LiuckHomeLab/ha-water-garden-control` e conferma (serve collegare
   GitHub). Su versioni precedenti, con HACS: menu ⋮ → **Repository
   personalizzati** → aggiungi l'URL di questo repository, categoria
   **Integrazione**.
2. Installa **Water & Garden Control** e riavvia Home Assistant.

### Manuale

Copia `custom_components/giardino` in `/config/custom_components/` e
riavvia Home Assistant.

## Configurazione

*Impostazioni → Dispositivi e servizi → Aggiungi integrazione → Water &
Garden Control*: prima zona (con portata opzionale), servizio notifiche
(vuoto = nessuna, nessun predefinito) e sensore batteria opzionale. Altre
zone e orari da *Configura* o dalla sezione Configurazione della card.

### Card

```yaml
type: custom:water-garden-control-card
water_entity: sensor.water_garden_control_status  # opzionale, sezione Acqua casa
entity: sensor.giardino_irrigazione_stato
```

Card compatta per la Home (tocco = apre la plancia indicata):

```yaml
type: custom:water-garden-control-summary-card
entity: sensor.giardino_irrigazione_stato
navigation_path: /stanze-giardino/0  # opzionale
# accent_style: auto  # opzionale, vedi sotto (default: auto)
```

**Stile accenti** (`accent_style`, solo card riepilogo): di default
`auto` segue il tema Home Assistant — con i temi **Habix Neutra** (A,
tile neutra 48×48 con goccia chiara) e **Habix Colorata** (B, tile
48×48 colorata per stato: disattivata, attiva, pausa, posticipata/
pronta) la card si adatta da sola, tramite la variabile CSS del tema
`--habix-accent-style` o, in sua assenza, dal nome del tema attivo.
Senza un tema Habix resta lo stile classico. Override esplicito nella
card (vince sempre sul tema): `neutra`, `colorata`, `classic`; il
vecchio valore `habix` resta valido e equivale a `colorata`. Si imposta
anche dall'editor visivo: *Automatico (tema) / Neutra / Colorata /
Classico*.

Gli alias legacy `custom:giardino-card` e `custom:giardino-summary-card`
restano validi nelle dashboard esistenti ma non compaiono nel selettore,
per evitare doppioni.

## Entità e servizi

Sensori: stato, zona corrente, tempo rimanente, prossima irrigazione,
stato per zona; riepilogo stagionale con
`sensor.giardino_litri_stagione`, `sensor.giardino_minuti_stagione`,
`sensor.giardino_cicli_stagione`, `sensor.giardino_ultimo_ciclo_litri` e,
per le zone con portata, `sensor.giardino_zona_<id>_litri_stagione`.
Interruttore generale *Irrigazione automatica*, pulsante *Reset stagione
irrigazione*, `binary_sensor.giardino_anomalia_portata`,
`sensor.giardino_portata_misurata` e `sensor.giardino_bilancio_idrico`
quando le relative opzioni sono attive.

Servizi: `giardino.avvia_orario`, `giardino.avvia_zona` (zone_id, minutes),
`giardino.pausa`, `giardino.riprendi`, `giardino.zona_successiva`,
`giardino.annulla`, `giardino.posticipa` (minutes),
`giardino.reset_stagione` (solo amministratori). Servizi di configurazione
(solo amministratori, usati dalla card): `giardino.add_zone`,
`giardino.update_zone`, `giardino.remove_zone`, `giardino.add_schedule`,
`giardino.update_schedule`, `giardino.remove_schedule`,
`giardino.set_schedule_enabled`, `giardino.update_general`.

## Dettagli utili

- **Litri stimati**: minuti effettivi × portata dichiarata, aggiornati a
  fine ciclo (anche annullato, con i minuti effettivamente irrigati). Sono
  stime da portata dichiarata, non misure da contatore. Il reset automatico
  avviene il 1° del mese scelto nelle impostazioni generali (0 = solo
  manuale); la stagione chiusa resta come istantanea negli attributi.
- **Salto pioggia**: prima di un avvio programmato controlla entità meteo
  (pioggia in corso o prevista sopra soglia mm nella finestra scelta, via
  `weather.get_forecasts`) e sensore umidità terreno (sopra soglia %); se
  bagnato salta l'orario o lo posticipa di N ore, con notifica ⏭️ e motivo
  in card. Meteo/sensore non disponibili non bloccano l'irrigazione.
- **Bilancio idrico**: decisione spiegabile
  `min(capacità terreno, pioggia passata + peso% × prevista) − ET stimata`
  (predefiniti: soglia salto 4 mm, capacità 15 mm, peso prevista 80%,
  finestra 2 giorni, coefficiente ET 1). Pioggia passata da sensore mm
  opzionale — deve rappresentare la finestra configurata — prevista e
  temperatura dall'entità meteo (o sensore dedicato), ET stimata dalla sola
  temperatura; pioggia in corso e umidità sopra soglia restano veto. È una
  stima, non una misura del terreno; dati mancanti non bloccano.
- **Anomalia portata**: con sensore portata istantanea (L/min) o consumo
  cumulativo (L), soglie e tempi di conferma configurabili, evento
  `giardino_anomalia_portata` e notifica opzionale una volta per anomalia
  (solo con servizio notifiche configurato).
- **Sicurezze**: tetto di durata per zona, chiusura di tutte le valvole a
  fine/annulla e sempre al riavvio di Home Assistant, pausa automatica se
  una valvola viene chiusa a mano o va offline (90 secondi di grazia dopo
  l'apertura), chiusura di valvole riaperte durante la pausa, timeout pausa
  (predefinito 60 minuti, 0 = nessuno) con annullamento del ciclo. Anche la
  pausa notifica con pulsanti *Riprendi* e *Annulla*.

## Limitazioni

- I litri sono **stime** dalla portata dichiarata: senza portata
  configurata non viene mostrata nessuna stima.
- Salto pioggia e bilancio idrico dipendono da meteo/sensori esterni: dati
  mancanti o non disponibili non bloccano mai l'irrigazione, e l'avvio
  manuale non viene mai bloccato.
- L'anomalia portata è solo segnalazione: nessuna chiusura automatica
  delle valvole oltre alle sicurezze esistenti.
- Notifiche e sensori Acqua casa sono opzionali e senza default: vanno
  configurati esplicitamente.
