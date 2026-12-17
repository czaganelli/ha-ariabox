# Ariabox Modbus 0.5.22 — Correzione entity_id doppi Legacy

- **Ariabox 10:** gli ID creati come `sensor.ariabox_10_consumo_istantaneo_ariabox_10` vengono riconosciuti e rinominati automaticamente nel formato `sensor.consumo_istantaneo_ariabox_10`.
- Estesa la stessa logica ad altre entità Legacy con nomi generati duplicati, incluse ventole e switch di reset. Non modifica gli ID personalizzati.
- La migrazione procede solo quando il nuovo ID è libero oppure è presente un'entità YAML Modbus **verificata come orfana**. Nessuna rimozione di un'entità attiva o di un altro dispositivo.
- **Diagnostica migliorata:** log del recupero delle letture RS485 Legacy dopo timeout/errori, con reset del contatore degli errori consecutivi.
- Nessun cambiamento a registri, valori, conversioni, codici funzione Modbus, timeout, conferma delle scritture e coordinate di rete.
- Le statistiche Home Assistant non vengono unite automaticamente se sono già state registrate con ID diversi.

Eseguire un backup prima di aggiornare, riavviare Home Assistant e controllare Ariabox 10. Se il nome corretto è ancora occupato, leggere gli avvisi del logger `custom_components.ariabox.legacy_migration`.
