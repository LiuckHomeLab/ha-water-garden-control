# Water & Garden Control

![Water & Garden Control](custom_components/giardino/brand/logo.png)

App modulare per Home Assistant: **Irrigazione** e **Acqua casa**
attivabili separatamente, configurate da interfaccia, senza package YAML.

> Compatibilità: il dominio resta `giardino`; entry, entity_id, unique_id,
> servizi `giardino.*` e card `custom:giardino-card` esistenti non cambiano.
> Una configurazione Giardino viene migrata a Irrigazione attiva e
> Acqua casa spenta, senza perdere zone, orari o opzioni.

## Moduli

- **Irrigazione**: zone/orari, salto pioggia, bilancio idrico, litri
  stimati, anomalia portata e sicurezze.
- **Acqua casa**: livello sale addolcitore, portata/consumo casa e
  giardino, possibile perdita, flusso notturno, pompa lunga/frequente/
  offline. Sensori e notifiche opzionali, nessun default personale.
- Template ESPHome in [`esphome/`](esphome/README.md): sale, contatore
  casa, contatore giardino a batteria e nodo combinato.

![Card Giardino](docs/images/card-giardino.png)
<!-- TODO prima della release: screenshot reale della card in docs/images/card-giardino.png -->

## Funzioni

- **Zone variabili**: aggiungi/modifica/rimuovi zone da *Configura* o dalla
  card (nome + valvola + **portata opzionale in L/min**).
- **Orari variabili**: ora, giorni della settimana, modalità **insieme**
  (tutte le zone partono insieme, ognuna si chiude alla sua durata) o
  **in sequenza** (una alla volta, in ordine). La **durata sta nell'orario**:
  la stessa zona può irrigare 10 minuti la sera e 5 la mattina.
- **Litri stimati e riepilogo stagionale**: con la portata configurata,
  stima litri per orario/ciclo (minuti effettivi × portata; portata
  ignota = nessuna stima, mai un numero inventato). A fine ciclo (anche
  annullato, con i minuti effettivamente irrigati) aggiorna il
  riepilogo stagionale persistente: litri stimati, minuti e cicli per
  zona e totali, ultimo ciclo. Sensori dedicati
  `sensor.giardino_litri_stagione`, `sensor.giardino_minuti_stagione`,
  `sensor.giardino_cicli_stagione`,
  `sensor.giardino_ultimo_ciclo_litri` e, per le zone con portata,
  `sensor.giardino_zona_<id>_litri_stagione`. Reset manuale con pulsante
  *Reset stagione irrigazione*, servizio `giardino.reset_stagione`
  (solo amministratori) o dalla card; in alternativa reset automatico
  il 1° del mese scelto nelle impostazioni generali (0 = solo manuale).
  La stagione chiusa resta come istantanea negli attributi. Sono stime
  da portata dichiarata, non misure da contatore.
- Sensori: stato, zona corrente, tempo rimanente, prossima irrigazione,
  stato per zona. Interruttore generale *Irrigazione automatica*.
- Pulsanti e servizi: avvia orario, avvia zona singola, pausa, riprendi,
  zona successiva, annulla, posticipa 10/30 minuti.
- **Salto pioggia / terreno bagnato** (opzionale, spento di default):
  prima di un avvio programmato controlla entità meteo (pioggia in corso
  o prevista sopra soglia mm nella finestra scelta, via
  `weather.get_forecasts`) e sensore umidità terreno (sopra soglia %);
  se bagnato **salta** l'orario o lo **posticipa** di N ore, con notifica
  ⏭️ e motivo in card. Avvio manuale mai bloccato; meteo/sensore non
  disponibili non bloccano l'irrigazione.
- **Bilancio idrico** (opzionale, spento di default): al posto della
  regola pioggia semplice, decisione spiegabile
  `min(capacità terreno, pioggia passata + peso% × prevista) − ET stimata`
  (predefiniti: soglia salto 4 mm, capacità 15 mm, peso prevista 80%,
  finestra 2 giorni, coefficiente ET 1). Pioggia passata da sensore mm
  opzionale — deve rappresentare la finestra configurata — prevista e
  temperatura dall'entità meteo (o sensore temperatura dedicato), ET
  stimata dalla sola temperatura; pioggia in corso e umidità terreno
  sopra soglia restano veto. Motivo e dati mancanti in card/attributi e
  in `sensor.giardino_bilancio_idrico`; dati mancanti non bloccano,
  avvio manuale mai bloccato. È una stima, non una misura del terreno.
- **Anomalia portata / perdita** (opzionale, spenta di default, solo
  segnalazione): con sensore portata istantanea (L/min) o consumo
  cumulativo (L) rileva flusso fuori dal ciclo, portata anomala
  alta/bassa rispetto alle portate dichiarate delle zone attive e
  flusso continuo oltre il limite, con soglie e tempi di conferma
  configurabili. `binary_sensor.giardino_anomalia_portata`,
  `sensor.giardino_portata_misurata`, evento
  `giardino_anomalia_portata` e notifica opzionale una volta per
  anomalia (solo con servizio notifiche configurato). Nessuna chiusura
  automatica delle valvole oltre alle sicurezze esistenti.
- **Avviso prima dell'avvio programmato** (predefinito 3 minuti, 0 = nessuno):
  notifica con pulsanti *Avvia ora*, *+10 minuti*, *+30 minuti* e *Annulla*;
  senza intervento il ciclo parte allo scadere dell'avviso. Anche la pausa
  notifica con pulsanti *Riprendi* e *Annulla*.
- Sicurezze: tetto di durata per zona, chiusura di tutte le valvole a
  fine/annulla e sempre al riavvio di Home Assistant, pausa automatica se
  una valvola viene chiusa a mano o va offline (90 secondi di grazia dopo
  l'apertura), chiusura di valvole riaperte durante la pausa, timeout pausa
  (predefinito 60 minuti, 0 = nessuno) con annullamento del ciclo.
- Card Lovelace incluse, con anteprima ed editor visivo nel selettore
  card: `custom:water-garden-control-card` (alias legacy
  `custom:giardino-card`; sezione ⚙️ **Configurazione** in plancia:
  zone, orari e impostazioni generali senza passare da *Configura*) e
  `custom:water-garden-control-summary-card` (alias legacy
  `custom:giardino-summary-card`; compatta, per la Home, icona colorata
  per stato). Gli alias legacy restano validi nelle dashboard esistenti
  ma non compaiono nel selettore, per evitare doppioni.

## Installazione

Dal Marketplace/HACS aggiungendo questo repository, oppure copia manuale di
`custom_components/giardino` in `/config/custom_components/`. Poi
*Impostazioni → Dispositivi e servizi → Aggiungi integrazione → Water & Garden Control*:
prima zona (con portata opzionale), servizio notifiche (vuoto = nessuna,
nessun predefinito) e sensore batteria opzionale. Altre zone e orari da
*Configura*.

## Card

```yaml
type: custom:water-garden-control-card
water_entity: sensor.water_garden_control_status  # opzionale, sezione Acqua casa
entity: sensor.giardino_irrigazione_stato
```

Card compatta per la Home (tocco = apre la plancia Giardino):

```yaml
type: custom:giardino-summary-card
entity: sensor.giardino_irrigazione_stato
navigation_path: /stanze-giardino/0  # opzionale
```

## Servizi

`giardino.avvia_orario`, `giardino.avvia_zona` (zone_id, minutes),
`giardino.pausa`, `giardino.riprendi`, `giardino.zona_successiva`,
`giardino.annulla`, `giardino.posticipa` (minutes),
`giardino.reset_stagione` (solo amministratori).

Servizi di configurazione (solo amministratori, usati dalla card):
`giardino.add_zone`, `giardino.update_zone`, `giardino.remove_zone`,
`giardino.add_schedule`, `giardino.update_schedule`,
`giardino.remove_schedule`, `giardino.set_schedule_enabled`,
`giardino.update_general`.
