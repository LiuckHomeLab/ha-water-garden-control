# Template ESPHome per Water & Garden Control

Configurazioni ESPHome **generiche e configurabili** per i sensori che
Water & Garden Control sa usare. Sono template da adattare (substitutions in testa
a ogni file), non configurazioni pronte da flashare alla cieca: pin,
scheda, calibrazioni e segreti vanno impostati sulla tua installazione.
Nessun valore personale e nessun segreto nei file; le notifiche restano
quelle di Water & Garden Control (vuote di default finché non le imposti tu).

| File | Nodo | Alimentazione |
|---|---|---|
| `salt-level.yaml` | Livello sale addolcitore (AJ-SR04M/ultrasuoni + ESP32) | Rete/USB 5 V |
| `water-meter-house.yaml` | Contatore a impulsi (reed) con portata e totali | Rete/USB 5 V |
| `water-meter-garden-battery.yaml` + `ulp/garden-pulse-counter.c` | Contatore giardino a batteria (ESP32-S3, conteggio ULP in deep sleep) | Batteria |
| `cellar-combined.yaml` | Opzionale: sale + contatore casa su un solo ESP32 | Rete/USB 5 V |
| `secrets.example.yaml` | Segnaposto segreti da copiare in `secrets.yaml` | — |

## Avvio rapido

1. Copia `secrets.example.yaml` come `secrets.yaml` accanto alle
   configurazioni e sostituisci **tutti** i `CHANGE_ME...`
   (chiave API: `openssl rand -base64 32` o il wizard ESPHome).
   Non committare mai `secrets.yaml` con valori reali.
2. Apri il template, adatta le `substitutions` (nome, scheda, pin,
   calibrazioni qui sotto).
3. Valida e compila con ESPHome (`esphome config <file>.yaml`, poi
   `esphome run <file>.yaml`) e adotta il nodo in Home Assistant.
4. Collega le entità in Water & Garden Control da *Configura* (tabella sotto).
   Gli `entity_id` reali dipendono da nome dispositivo/entità e da
   eventuali prefissi di area: **leggili in Home Assistant dopo
   l'adozione** e rinominali se vuoi id più corti; non darli per scontati.

## Entità attese da Water & Garden Control

Nomi entità dei template (inglesi, generici) e campo Water & Garden Control:

| Template | Entità (nome) | Unità | Campo Water & Garden Control |
|---|---|---|---|
| sale / combinato | `Salt level` | % | Sensore livello sale (%) |
| casa / combinato | `Water total liters` | L cumulativi | Sensore consumo casa (consigliato) |
| casa / combinato | `Water flow` | L/min | alternativa portata casa |
| giardino batteria | `Garden water total liters` | L cumulativi | Sensore consumo giardino |
| tutti | `Water total` / `Garden water total` | m³ cumulativi | dashboard Energia / alternative |

Water & Garden Control accetta volumi cumulativi (L, m³, gal) o portate
(L/h, L/min, m³/h). Per la casa consigliamo il **totale in litri**:
persistente e la portata viene derivata dal contatore. Il giardino a
batteria aggiorna a blocchi (default ogni 1 m³ + heartbeat 24 h): la
portata derivata è una media grossolana ed è escluso dal controllo
perdite, che guarda solo la casa.

## 1) Livello sale (AJ-SR04M)

### Cablaggio

| AJ-SR04M | ESP32 | Note |
|---|---|---|
| VCC | 5 V | La sonda vuole 5 V (verifica la tua variante) |
| GND | GND | Massa comune |
| Trig | `trigger_pin` (default GPIO5) | 3,3 V di solito accettati: verifica |
| Echo | `echo_pin` (default GPIO18) | **Echo è a 5 V: partitore 1 kΩ / 2 kΩ** verso il GPIO (5 V → ~3,3 V), mai diretto |

Varianti/modi del modulo (resistenze di configurazione, uscite
seriali/PWM su alcuni cloni) cambiano il comportamento: verifica
scheda tecnica e modalità della **tua** sonda prima di collegarla.
Evita pin di strapping/flash per Trig/Echo se la tua scheda li usa al boot.

### Montaggio e sicurezza (coperchio scorrevole, non forabile)

- **Non forare il coperchio**: sonda waterproof fissata **sotto** il
  coperchio con clip o nastro VHB adatto ad ambiente umido, faccia
  verso il basso, libera di "vedere" la superficie del sale.
- Lascia un **anello di cavo in eccesso** e un fermacavo: il coperchio
  scorrevole deve aprirsi per il rabbocco senza tirare fili o sonda.
- Elettronica **fuori dal serbatoio**, in scatola IP65 con pressacavo;
  dentro il serbatoio entra solo la sonda a bassa tensione. Niente
  alimentatori o rete 230 V nel serbatoio o a contatto col sale.
- Polvere di sale e condensa corrodono: connettori protetti, cavo
  integro, ispezione a ogni rabbocco. Non sigillare sfiati del serbatoio.
- La sonda non deve toccare il sale né restare sepolta al rabbocco.

### Calibrazione

La percentuale è lineare tra due distanze **da misurare**:

- `distance_full_cm`: distanza sonda→sale a serbatoio pieno.
  La zona cieca AJ-SR04M è ~15 cm (`blind_zone_cm`): tieni il segno di
  "pieno" qualche cm oltre (es. 18 cm) e non riempire sopra quel segno,
  altrimenti la lettura diventa invalida (`unknown`, non 100% inventato).
- `distance_empty_cm`: distanza sonda→fondo utile (0%). Misurala col
  serbatoio vuoto o con un metro dal piano della sonda al livello minimo
  che vuoi considerare "vuoto" (sopra la salamoia/valvola, non il fondo
  fisico se lì il sale non deve mai arrivare).

Formula: `% = (vuoto − distanza) / (vuoto − pieno) × 100`, limitata
0–100. Filtro mediano (finestra 7) contro superficie irregolare ed echi
spuri; intervallo default 10 min (il sale cala lentamente). Il binary
sensor `Salt low` è una comodità locale: la soglia che fa fede è quella
di Water & Garden Control (default generico 20%). Lettura invalida/fuori zona
cieca → livello `unknown` e `Salt low` `unknown`: nessun dato inventato.

### Alimentazione / deep sleep

Rete/USB 5 V consigliata: consumo trascurabile, nodo sempre
raggiungibile (OTA, diagnosi). Deep sleep possibile (blocco commentato
nel template) ma sconsigliato dove c'è una presa: tra una lettura e
l'altra il nodo è offline e l'OTA richiede un risveglio manuale.

## 2) Contatori a impulsi (casa e giardino)

### Cablaggio

- Contatto **reed**: un filo a GND, l'altro al pin impulsi
  (`pulse_pin`, default GPIO27) con pull-up interno. Nessuna polarità,
  nessuna alimentazione al contatore.
- Uscita elettronica/open-collector: verifica tensione e livelli sulla
  scheda tecnica prima di collegarla a un GPIO (max 3,3 V; se serve,
  partitore o optoisolatore).
- Cavo segnale lontano dai cavi di potenza; in ambiente umido/esterno
  scatola IP65 con pressacavi e cavo integro.
- Idraulica: freccia di flusso sul corpo contatore nel verso giusto,
  quadrante leggibile, guarnizioni nuove; **chiudi l'acqua e scarica la
  pressione** prima di smontare, controlla le perdite a pressione dopo.
  Misuri solo ciò che passa dal punto di montaggio: se la diramazione
  giardino è a monte del contatore casa, casa e giardino sono due nodi
  (o il giardino si ricava per differenza dalle letture del gestore).

### Calibrazione

- `liters_per_pulse`: da scheda tecnica (tipico 1; anche 0,5 o 10).
  Sbagliarlo scala **tutti** i totali e le portate: verifica sul banco
  o con un volume noto (es. 10 L in un secchio graduato = 10 impulsi
  a 1 L/impulso) prima di fidarti.
- `Meter offset` (number in HA, default 0): lettura iniziale del
  quadrante del contatore divisionale in m³. Non è la lettura del
  contatore del gestore, a meno che il nodo misuri davvero tutto.
- `debounce` (default 50 ms): anti-rimbalzo reed. Impulsi doppi →
  alzalo; impulsi persi ad alta portata → abbassalo (e verifica la
  frequenza massima dichiarata del reed/contatore).
- Portata: `pulse_meter` in L/min con timeout (default 2 min → 0 senza
  impulsi) e clamp anti-disturbo. A bassi flussi con 1 L/impulso la
  portata avanza a scatti: è normale, il totale resta esatto.

### Persistenza e limiti

Il totale impulsi è persistente in flash (`restore_value`) e sopravvive
ai riavvii. Limiti onesti: gli impulsi durante un blackout (nodo
alimentato) si perdono; il quadrante meccanico resta la verità per
riallineare l'offset. Totali in L e m³ sono `total_increasing`
(dashboard Energia: sezione Acqua).

### Nodo giardino a batteria

- Serve **ESP32-S3** (o S2/LP core): l'ESP32 classico non è supportato
  dal componente `esp32_ulp` (ESPHome ≥ 2026.11). Il programma ULP
  (`ulp/garden-pulse-counter.c`) campiona il reed ogni 50 ms con
  debounce a 3 campioni e sveglia la CPU ogni `PULSES_PER_WAKE`
  impulsi (default 1000 = 1 m³ a 1 L/impulso; con 1 impulso/10 L usa
  100). Le substitutions YAML **non** arrivano nel file C: allinea a
  mano `REED_PIN` (pin RTC/LP valido sulla tua scheda) e
  `PULSES_PER_WAKE` con `liters_per_pulse`.
- Heartbeat a timer (default 24 h) anche senza consumo: totale e
  segnale Wi-Fi pubblicati a ogni risveglio, poi deep sleep. Niente
  fallback AP (scaricherebbe la batteria), niente portata istantanea.
- Autonomia: la decide la **scheda** (regolatore a bassa corrente di
  riposo, niente LED/bridge USB sempre accesi), non il chip né la
  batteria. Misura la corrente di sleep reale sul banco prima di
  chiudere la scatola; una dev board economica può ridurre l'autonomia
  a settimane. Batteria in scatola IP65 all'ombra, accessibile per la
  sostituzione; sensore tensione batteria da decommentare e tarare sul
  divisore reale (mai valori inventati).
- È una **bozza da compilare e provare sul banco** (pulsante che simula
  gli impulsi, verifica conteggio/risveglio/sleep) prima del montaggio.

## Validazione senza hardware

Senza scheda e sensori si può validare solo la sintassi/struttura YAML e
la coerenza dei template (test in `tests/test_esphome_templates.py`).
La validazione vera è `esphome config` + compilazione con la toolchain
ESPHome e poi la prova sul banco: pin, livelli elettrici, zona cieca,
debounce e corrente di sleep si verificano solo con l'hardware in mano.
