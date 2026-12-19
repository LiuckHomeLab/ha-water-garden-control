# Water & Garden Control 0.2.0

Fusione modulare di Giardino e Water Monitor.

- Moduli **Irrigazione** e **Acqua casa** attivabili separatamente da Configura.
- Migrazione sicura delle entry Giardino: Irrigazione attiva, Acqua casa spenta; zone, orari e opzioni preservati.
- Compatibilità: dominio `giardino`, entity_id, unique_id, servizi e `custom:giardino-card` invariati; nuovi alias card `custom:water-garden-control-card`.
- Card unica con sezioni Irrigazione e Acqua casa.
- Acqua casa: sale addolcitore, consumi/portate, perdita/flusso notturno, pompa e notifiche opzionali senza default personali.
- Template ESPHome inclusi in `esphome/`.
