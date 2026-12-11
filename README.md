# Ariabox Modbus

Integrazione personalizzata per Home Assistant per monitorare e controllare le unità Ariabox tramite Modbus TCP. Release documentata: **0.5.4**, PyModbus 3.13.1.

## Funzionalità
- Driver attuale e Legacy selezionabili nella configurazione grafica.
- Climate: accensione, spegnimento, temperatura, setpoint, modalità e ventilazione secondo il modello.
- Diagnostica del compressore e sensori del circuito frigorifero sul modello attuale; pressioni alta e bassa in bar.
- Secondo compressore opzionale: rilevamento automatico (registro input 30004, soglia 200) oppure scelta manuale.
- Monitoraggio ventole configurabili, giri, consumi, allarmi e reset; nessun comando diretto di velocità dei motori aggiuntivi.
- Driver Legacy: temperatura, pressione aria, reset pressione, potenza ed energia, due o tre ventole. Registro ore escluso.
- Connessione TCP e lock condivisi fra macchine con stesso host e porta; controllo collisioni slave.
- Test di lettura durante configurazione, senza scritture; riconfigurazione della stessa config entry.
- Suggerimento degli entity ID YAML originali per Legacy, senza rinomina automatica delle entità esistenti.

## Installazione
Aggiungere https://github.com/czaganelli/ha-ariabox come repository personalizzato di tipo Integrazione nel gestore delle integrazioni personalizzate (HACS/Marketplace, secondo la versione installata). Installare, riavviare Home Assistant e aggiungere Ariabox Modbus da Impostazioni > Dispositivi e servizi.

## Configurazione
Creare una voce per ogni macchina. Impostare nome, IP, porta (tipicamente 8899), slave, intervallo, modello e periferiche presenti. Per macchine sullo stesso gateway usare indirizzi slave distinti. Timeout e retries della prima connessione sono condivisi; le letture sono serializzate per ciclo.

Per modificare una macchina usare Riconfigura. Prima della migrazione Legacy effettuare un backup, disattivare il vecchio YAML sul gateway e verificare gli ID delle entità e le automazioni. Non cancellare indiscriminatamente le config entry esistenti.

## Ecosistema
- [Ariabox Card](https://github.com/czaganelli/ha-ariabox-card): controllo e diagnostica Lovelace.
- [Smart Scheduler](https://github.com/czaganelli/ha-ariabox-smart-scheduler): gestione coordinata per reparto.

## Limiti e collaudo
Le funzionalità pubblicate sono state provate dall'utente su più impianti Home Assistant reali. Verificare registri, reset e compatibilità dashboard prima dell'uso operativo. Logo adattivo e periferiche YAML aggiuntive non ancora pubblicati. Non sostituisce le protezioni hardware.

[Storico delle modifiche](CHANGELOG.md).

## Collaudo continuo
Le nuove funzionalità vengono provate dall'utente su più impianti Home Assistant. Le anomalie riscontrate vengono segnalate per la correzione nelle versioni successive. Il collaudo non implica l'assenza di difetti o la compatibilità universale.

## Obiettivo del progetto
Sviluppare una soluzione riutilizzabile su impianti differenti, evitando configurazioni specifiche di un singolo sito. Privilegiare entità standard Home Assistant, parametri configurabili, compatibilità retroattiva e diagnostica. L'estensione a nuovi modelli e profili generici è un obiettivo di sviluppo, non una garanzia di compatibilità con qualsiasi dispositivo.
