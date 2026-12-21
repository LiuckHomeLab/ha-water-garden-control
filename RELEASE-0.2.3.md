# Water & Garden Control 0.2.3

- **Selettore card**: registrate con anteprima (`preview: true`) le card
  `custom:water-garden-control-card` e
  `custom:water-garden-control-summary-card`, con nome e descrizione
  aggiornati. Gli alias legacy `custom:giardino-card` e
  `custom:giardino-summary-card` restano definiti per le dashboard
  esistenti, ma non compaiono nel selettore (niente doppioni).
- **Editor visivi** (`getConfigElement`) per entrambe le card: sensore
  irrigazione e sensore acqua casa per la card principale, sensore e
  plancia da aprire al tocco per il riepilogo. Chiavi non gestite sono
  preservate; valori uguali al predefinito non vengono scritti.
- Stub sensati con i sensori predefiniti; registrazione nel selettore
  senza doppioni se lo script viene rieseguito nella stessa sessione.
- Versioni allineate: manifest, `VERSION` backend e card a 0.2.3.
- Nessuna modifica a domain, entity_id, servizi o comportamento.
