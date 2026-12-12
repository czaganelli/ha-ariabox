# Ariabox Modbus

Integrazione personalizzata per Home Assistant per monitorare e controllare le unità Ariabox tramite Modbus TCP. Release documentata: **0.5.5**, PyModbus 3.13.1.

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
- **0.5.5:** Gateway Modbus TCP generici da `configuration.yaml`, con sensori numerici, sensori binari e switch, letture a intervalli configurabili e TCP/lock condivisi quando coincidono host e porta.

## Installazione
Aggiungere https://github.com/czaganelli/ha-ariabox come repository personalizzato di tipo Integrazione nel gestore delle integrazioni personalizzate (HACS/Marketplace, secondo la versione installata). Installare, riavviare Home Assistant e aggiungere Ariabox Modbus da Impostazioni > Dispositivi e servizi.

## Configurazione
Creare una voce per ogni macchina. Impostare nome, IP, porta (tipicamente 8899), slave, intervallo, modello e periferiche presenti. Per macchine sullo stesso gateway usare indirizzi slave distinti. Timeout e retries della prima connessione sono condivisi; le letture sono serializzate per ciclo.

Per modificare una macchina usare Riconfigura. Prima della migrazione Legacy effettuare un backup, disattivare il vecchio YAML sul gateway e verificare gli ID delle entità e le automazioni. Non cancellare indiscriminatamente le config entry esistenti.

## Esempio pratico: periferiche Modbus generiche (0.5.5)

Con questo esempio si aggiungono un **sensore di temperatura**, un **contatore di energia a 32 bit**, un **sensore di allarme** e uno **switch** allo stesso gateway Modbus TCP. I dispositivi possono utilizzare slave diversi.

Aggiungere in `configuration.yaml`, controllare la configurazione e riavviare Home Assistant:

```yaml
ariabox:
  extra_modbus:
    - name: Quadro produzione
      host: 192.168.1.30
      port: 8899
      slave: 6
      scan_interval: 30
      sensors:
        - id: temperatura_mandata
          name: Temperatura mandata
          slave: 6
          address: 5
          register: holding
          data_type: int16
          scale: 0.1
          precision: 1
          unit_of_measurement: "°C"
          device_class: temperature
          state_class: measurement

        - id: energia_totale
          name: Energia totale
          slave: 5
          address: 50780
          register: holding
          data_type: int32
          word_order: big
          scale: 1
          unit_of_measurement: kWh
          device_class: energy
          state_class: total_increasing
          scan_interval: 60

      binary_sensors:
        - id: allarme_generale
          name: Allarme generale
          slave: 6
          address: 10
          register: discrete
          on_value: 1

      # Abilitare solo dopo aver verificato il registro di comando.
      # switches:
      #   - id: abilitazione
      #     name: Abilitazione
      #     slave: 6
      #     address: 0
      #     register: coil
      #     on_value: 1
      #     off_value: 0
```

**Attenzione:** gli indirizzi sono **esempi**, non una mappa valida per ogni dispositivo. Sostituire IP, slave, registri e fattori di scala con quelli del manuale del proprio hardware. Gli indirizzi nel file sono *zero-based* (come nelle API PyModbus). Lo switch è intenzionalmente commentato per evitare scritture involontarie durante il primo collaudo.

La stessa configurazione funziona anche senza macchine Ariabox native. Se host e porta coincidono con una Ariabox già configurata, le letture utilizzano la connessione e il lock TCP condivisi. È possibile aggiungere altri gateway con un nuovo elemento sotto `extra_modbus:`, e più entità sotto ogni gateway.

Le entità aggiuntive hanno ID univoci basati su host, porta, categoria e `id`; modificare questi valori può generare nuove entità. Le configurazioni grafiche e gli ID delle Ariabox già esistenti non vengono modificati.

Per i tipi di registro, la lettura `float32`, l'ordine dei registri, gli intervalli e le precauzioni di scrittura consultare il [manuale Modbus generico](docs/extra_modbus.md).

## Logo automatico per tema (in preparazione)

Su Home Assistant **2026.3 o successivo** i file locali `brand/icon.png`, `brand/logo.png`, `brand/dark_icon.png` e `brand/dark_logo.png` vengono selezionati automaticamente dal frontend secondo il tema. Le versioni normali sono **nere su sfondo trasparente** per il tema chiaro; le versioni `dark_` sono **bianche su sfondo trasparente** per il tema scuro. Il logo originale è conservato come `brand/source-logo.png` e si rigenera con `python scripts/build_brand.py` (Pillow). Non serve impostare automazioni né selezionare un tema nella configurazione Modbus.

**Distribuzione:** preparazione su `main`; il pacchetto della release **0.5.5** non viene modificato retroattivamente. La nuova grafica sarà inclusa nel prossimo tag.

## Ecosistema
- [Ariabox Card](https://github.com/czaganelli/ha-ariabox-card): controllo e diagnostica Lovelace.
- [Smart Scheduler](https://github.com/czaganelli/ha-ariabox-smart-scheduler): gestione coordinata per reparto.

## Limiti e collaudo
Le funzionalità pubblicate sono state provate dall'utente su più impianti Home Assistant reali. Verificare registri, reset e compatibilità dashboard prima dell'uso operativo. Le periferiche YAML generiche della 0.5.5 attendono il collaudo sui diversi impianti. Il logo automatico chiaro/scuro è predisposto su main per la prossima release; il tag 0.5.5 rimane invariato. Non sostituisce le protezioni hardware.

[Storico delle modifiche](CHANGELOG.md).

## Collaudo continuo
Le nuove funzionalità vengono provate dall'utente su più impianti Home Assistant. Le anomalie riscontrate vengono segnalate per la correzione nelle versioni successive. Il collaudo non implica l'assenza di difetti o la compatibilità universale.

## Obiettivo del progetto
Sviluppare una soluzione riutilizzabile su impianti differenti, evitando configurazioni specifiche di un singolo sito. Privilegiare entità standard Home Assistant, parametri configurabili, compatibilità retroattiva e diagnostica. L'estensione a nuovi modelli e profili generici è un obiettivo di sviluppo, non una garanzia di compatibilità con qualsiasi dispositivo.
