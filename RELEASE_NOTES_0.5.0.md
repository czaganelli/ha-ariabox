# Ariabox 0.5.0

- Driver Legacy: climate, contatore energia, pressione e reset, 2/3 ventole configurabili. Registro ore escluso.
- Connessione TCP e lock condivisi per host/porta, controllo slave duplicati in configurazione.
- Driver attuale predefinito per installazioni esistenti.
- Logo locale Ariabox.

Configurare ogni macchina separatamente con lo stesso IP/porta e slave distinti. I parametri timeout/retries della prima connessione sono condivisi. Le letture sono serializzate per ciclo, non esiste ancora una coda con priorità scritture o ritardo configurabile. Nessun collaudo hardware; verificare compatibilità card e reset. Non eseguire contemporaneamente il vecchio YAML sullo stesso gateway. Le entità energia legacy possono richiedere aggiornamento della dashboard.
