# Modbus generico opzionale — Ariabox 0.5.16

Questa estensione consente di aggiungere periferiche Modbus TCP senza installare una seconda integrazione Modbus per gli stessi host/porta. Le entità sono create attraverso una config entry importata dalla sezione `ariabox:` di `configuration.yaml`. Non occorre definire un dispositivo Ariabox nativo per usare un gateway aggiuntivo.

## Configurazione

~~~yaml
ariabox:
  extra_modbus:
    - name: Gateway officina
      host: 192.168.192.100
      port: 8899
      slave: 6
      timeout: 3
      retries: 0
      request_gap_ms: 150
      scan_interval: 30
      sensors:
        - id: temperatura
          name: Temperatura
          address: 5
          register: holding
          data_type: int16
          scale: 0.1
          precision: 1
          unit_of_measurement: "°C"
          device_class: temperature
          state_class: measurement
        - id: energia
          name: Energia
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
        - id: guasto
          name: Guasto
          slave: 6
          address: 0
          register: discrete
          on_value: 1
      switches:
        - id: reset
          name: Reset (solo se consentito dal costruttore)
          slave: 4
          address: 0
          register: coil
          on_value: 1
          off_value: 0
~~~

Gli indirizzi nell'esempio sono indicativi e **non sono una mappa valida per qualunque apparecchio**. Indirizzi Modbus numerati 40001 o 30001 sui manuali potrebbero richiedere conversione alla base zero: verificare con il costruttore. Non replicare automaticamente questi registri su altri dispositivi.

## Campi

- `extra_modbus`: elenco di gateway; usare un solo blocco per ogni coppia host/porta. Gateway differenti possono avere gli stessi slave.
- `host`: IP o hostname del gateway. `port`: default 8899. `name`: nome visualizzato.
- `slave`: default 1, sovrascrivibile per ciascuna entità. Valori ammessi 1..247.
- `timeout`: 1..30 secondi, default 3. `retries`: 0..3, default 0. Se un gateway è già in uso da una Ariabox, prevalgono timeout e retries della prima connessione.
- `request_gap_ms`: pausa tra richieste sul medesimo gateway da 0 a 1000 ms, default 150. Vale per letture e scritture, compresi readback degli switch. Il lock del gateway viene mantenuto durante la pausa.
- `scan_interval`: 5..3600 secondi, default 30; sovrascrivibile per entità. La scansione è approssimata dal periodo minimo configurato per il gateway.
- `id` (alias `unique_id`): identificatore univoco nella categoria; stabile anche quando cambia il nome visualizzato. `address`: 0..65535, indirizzo Modbus **zero-based**.
- `sensors.register` (alias `input_type`): `holding` oppure `input`; `data_type`: `uint16`, `int16`, `uint32`, `int32`, `float32`; `word_order`: `big` o `little` per valori a 32 bit. Byte order per singolo registro big-endian.
- `sensors.scale`: moltiplicatore, default 1. `offset`: somma, default 0. `precision`: cifre decimali, default 2.
- `sensors.unit_of_measurement`, `device_class`, `state_class`: metadati Home Assistant facoltativi. Scegliere classi e unità coerenti.
- `binary_sensors.register`: `coil`, `discrete`, `holding`, `input`; `on_value`: default 1; sui registri controlla il valore uint16.
- `switches.register`: `coil` o `holding`; `on_value`: default 1, `off_value`: default 0; per i coil sono obbligatori 1 e 0. Gli switch scrivono sul dispositivo e rileggono lo stato di conferma.

## Compatibilità e sicurezza

Le configurazioni grafiche per i modelli Ariabox attuale e Legacy, così come i relativi ID entità, non vengono modificate da questa funzione. Card e Scheduler continuano a usare le entità climate esistenti. I nuovi sensori sono normali entità Home Assistant.

Le connessioni TCP e il lock sono condivisi solo se host e porta coincidono *esattamente* (ignorando la differenza maiuscolo/minuscolo); indirizzi diversi risolti sullo stesso gateway potrebbero comunque creare sessioni distinte. Non impostare la stessa uscita in due automazioni concorrenti. Una scrittura Modbus può attivare fisicamente un attuatore: testare prima senza carichi e fare sempre riferimento alle protezioni hardware.

Il sistema non presume che ogni hardware usi la stessa mappa registri. La funzione 0.5.5 non è stata ancora validata sul campo: richiede collaudo su Home Assistant reale e sui differenti modelli.


## Alias di compatibilità introdotti nella 0.5.15

`unique_id` viene interpretato come alias della chiave `id`;
`input_type` come alias di `register`. Il valore diventa parte
dell'identificativo generato da Ariabox e non coincide necessariamente
con l'ID nativo dell'integrazione ufficiale Home Assistant Modbus.
Non modifica gli ID già registrati per le configurazioni `id`/`register`.

Se alias e campo originale sono entrambi presenti, devono coincidere
esattamente. Le impostazioni non supportate dal driver continuano a
essere rifiutate per evitare configurazioni ambigue.


## Diagnostica e tempo fra richieste — 0.5.16

Se `extra_modbus` produce molte righe «No response received after 0 retries»,
provare `request_gap_ms: 150`, già predefinito; per verificare l'effetto
si può testare `300` o `500`. Valori troppo elevati allungano le
scansioni; la pausa non modifica `scan_interval` né il tempo di risposta
effettivo degli slave. Nessuna scrittura viene ripetuta automaticamente.

Il log include `host:port`, `slave`, `register`, `addr`, `failures`,
e `tcp_connected`. `failures` conta gli errori consecutivi sullo
slave e viene azzerato dopo una lettura riuscita. Una connessione TCP
risultata attiva non garantisce che lo slave RTU abbia risposto.
I messaggi vengono emessi come warning soltanto agli errori
1, 5, 10, 25, 50 e ai multipli di 100; gli altri sono debug.
