# Ariabox Modbus

Integrazione personalizzata per Home Assistant 2026.11, con PyModbus 3.13.1.

## Installazione HACS
Aggiungere l'URL del repository GitHub come repository personalizzato di tipo Integrazione.
Scaricare Ariabox Modbus, riavviare Home Assistant e aggiungere o riconfigurare le macchine da Dispositivi e servizi.

## Funzioni
Configurazione grafica di nome, host, porta, slave, intervallo e secondo compressore.
18 sensori standard e un climate; due sensori opzionali.
Test di lettura del registro 30006. Nessuna scrittura durante il test.

## Avvertenze
Versione sperimentale 0.2.0: riconfigurazione non ancora verificata su un impianto reale.
Fare un backup prima di aggiornare. Non eliminare le voci esistenti.
Non pubblicare file .storage o configuration.yaml del proprio impianto.

## Ventole v0.3.0
Configurare numero e slave tramite Riconfigura. Default 0. Reset ON=1 OFF=0, feedback a ogni ciclo. Allarmi al primo ciclo utile dopo 60 secondi. Test iniziale solo climatizzatore. Entità rimosse dalla configurazione possono restare non disponibili. Non testato su HA reale.
