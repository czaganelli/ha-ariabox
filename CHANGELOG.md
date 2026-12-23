# Changelog

Storico cumulativo delle release pubblicate, dalla più recente. Le funzionalità pianificate non sono considerate pubblicate. Aggiornare questo stesso file a ogni release.

## 0.6.2 — 2026-12-23

- Nelle Ariabox Legacy gli avvisi sui giri mancanti dopo due tentativi e sui recuperi al secondo tentativo indicano anche se la stessa ventola ha risposto alla lettura della potenza nel medesimo ciclo. Una risposta da 0 W è valida.
- Il driver usa le letture già previste dei registri 3 e 31. Restano invariati timeout, frequenza di lettura, numero di tentativi e gestione degli allarmi. La modifica aiuta a diagnosticare le mancate risposte.
- Riavviare Home Assistant dopo l’aggiornamento. Non occorre riconfigurare le unità.

## 0.6.1 — 2026-12-23

- Legacy e Current riconoscono 13 codici delle ventole DDMP. Il sensore Storico allarmi ventole conserva fino a 20 episodi per Ariabox con codice, orari, eventuale comando di reset e rientro.
- Home Assistant avvisa subito per blocchi e codici sconosciuti. Per gli altri allarmi attende la verifica alla lettura successiva. L’evento `ariabox_event` consente di inoltrare gli avvisi al telefono con l’esempio nel README.
- Il riavvio automatico resta affidato alla ventola. Il reset generale resta manuale e può riavviare il motore. Disattivare le vecchie automazioni che forzano il reset a ogni allarme.
- I log Legacy distinguono i timeout sui giri recuperati al secondo tentativo dalle mancate risposte ripetute.
- Riavviare Home Assistant dopo l’aggiornamento. Per vedere lo storico nella dashboard aggiornare Ariabox Card alla versione 1.3.1.

## 0.6.0 — 2026-12-22

- Le scritture possono passare tra due letture del ciclo. Una conferma aggiornata prevale sul valore letto prima del comando.
- Dopo il primo ciclo completo, il driver distribuisce tra cicli diversi la lettura degli stati di reset e quella di allarmi ed energia. Un reset richiede un aggiornamento. Sulle Current con due compressori usa blocchi contigui e torna alle letture separate se il dispositivo li rifiuta.
- Su Legacy gli errori sono conteggiati per slave, operazione e indirizzo. La conferma di ogni singola scrittura ha una finestra di 10 secondi che include le risposte Modbus. La scrittura viene inviata una volta sola.
- Identificativi, statistiche e limiti di temperatura restano invariati. Riavviare Home Assistant dopo l’aggiornamento.

## 0.5.25 — 2026-12-22

- **Temperatura minima Current: 16 °C.** Corretta la temperatura minima pubblicata dall'entità climate per le Ariabox attuali (era indicata erroneamente come 10 °C). Si evita così di richiedere setpoint inferiori a quelli supportati.
- **Legacy invariato a 17 °C.** Nessun cambiamento ai registri Modbus, all'accensione, alle entità o agli identificativi; la regolazione della temperatura continua a usare il passo previsto da ogni modello.
- Allineamento con Ariabox Smart Scheduler 0.2.13 che rispetta il limite operativo di ciascun modello.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.25)

## 0.5.24 — 2026-12-19

- **Creazione in una sola schermata:** ripristinato il modulo unico, con selezione modello e impostazioni Modbus senza schermata iniziale separata.
- **Ventole:** i tre indirizzi slave sono visibili immediatamente; vengono utilizzati soltanto quelli delle ventole selezionate. Per le Legacy, i valori iniziali standard del modello Attuale vengono convertiti nei corrispondenti slave Legacy (1, 2, 3) e lo slave principale 1 diventa 6, senza alterare indirizzi personalizzati diversi dai valori predefiniti.
- **Secondo compressore:** nelle nuove installazioni Attuali si usa il rilevamento automatico già esistente; per Legacy il secondo compressore resta escluso, senza richiesta di configurazione. Le riconfigurazioni già presenti mantengono le loro opzioni.
- **Logo tema scuro:** confermata la presenza di `dark_icon.png` e `dark_logo.png` locali differenti dai file del tema chiaro. Home Assistant 2026.3+ li supporta; una eventuale immagine nera persistente richiede verifica della copia installata, della cache e della versione effettiva di Home Assistant. Non è stato applicato alcun override non supportato dall'interfaccia.
- Nessuna modifica ai registri, alle entità, agli identificativi univoci e ai dati Recorder. Collaudo sull'interfaccia reale da completare.

## 0.5.23 — 2026-12-19

- **Creazione nuova Ariabox in due passaggi:** prima la scelta del modello. Se il modello è **Legacy**, non compare la richiesta del secondo compressore; per il modello Attuale rimane disponibile.
- **Logo chiaro/scuro:** test automatico del colore effettivo dei pixel visibili delle quattro immagini locali, garantendo nero su trasparenza nel tema chiaro e bianco su trasparenza nel tema scuro. I file brand erano già predisposti nei colori corretti: in caso di logo nero nel tema scuro controllare cache di Home Assistant/HACS e branding remoto.
- Nessun cambiamento alle entità, agli identificativi univoci, ai registri, ai comandi Modbus o allo storico dei consumi.
- Migrazioni Ariabox Legacy 05 e 10 confermate funzionanti dall'utente nella versione precedente.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.23)

## 0.5.22 — 2026-12-17

- **Correzione ID Legacy doppi** (Ariabox 10 e altri dispositivi Legacy):
  riconosciuti automaticamente gli ID del tipo
  `sensor.ariabox_10_consumo_istantaneo_ariabox_10`, migrati nel
  formato storico `sensor.consumo_istantaneo_ariabox_10`.
  La migrazione è limitata a ID generati da chiavi Legacy riconosciute
  e si applica ai sensori, alle ventole e agli switch di reset.
- **Sicurezza della migrazione:** conservati gli unique ID, lo storico
  Recorder e i nomi personalizzati. Gli ID occupati non vengono
  sovrascritti, eccetto il recupero sicuro di vecchie entità YAML
  Modbus già dimostrate orfane.
- **Ottimizzazione diagnostica RS485 Legacy:** contatore degli errori
  consecutivi azzerato dopo una lettura riuscita, con log di recupero.
  Nessuna modifica alle richieste Modbus, ai timeout, al polling
  e alle scritture o alle loro conferme.
- Test di regressione per Ariabox 09/10, sensori, ventole e reset.
- Collaudo sulle macchine reali ancora necessario.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.22)

## 0.5.21 — 2026-12-16

- Aggiunto sensore timestamp **Ultimo sbrinamento** sulle Ariabox attuali. Rileva l'ultima transizione osservata 0→1 del registro input 32018 e mantiene la data/ora dopo il riavvio tramite `homeassistant.helpers.storage.Store`.
- Il registro esistente `sensor.<ariabox>_sbrinamento` resta numerico (0/1) per compatibilità con automazioni e storico; la card 1.2.19 traduce lo stato in No/Sì soltanto a video.
- Nessun cambiamento alle entità Legacy, alle scritture Modbus, ai tempi del polling e agli ID delle entità preesistenti.
- Il timestamp deriva dall'osservazione periodica, non dal registro della centralina: l'evento può essere perso se dura meno dell'intervallo di polling.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.21)

## 0.5.20 — 2026-12-15

- **Correzione doppio friendly name nelle Ariabox Legacy:** Home Assistant 2026.4+ compone automaticamente `friendly_name` con il nome dispositivo davanti. La 0.5.19 forniva già «Temperatura Ariabox 09», provocando «Ariabox 09 Temperatura Ariabox 09»; il driver torna a fornire soltanto «Temperatura» e Home Assistant mostra «Ariabox 09 Temperatura».
- La composizione predefinita di Home Assistant non consente di invertire il prefisso mantenendo intatta l'associazione al dispositivo. L'`entity_id` rimane `sensor.temperatura_ariabox_09`.
- Nessuna modifica a `unique_id`, registro entità, Recorder, funzioni Modbus, card e scheduler. Nomi manualmente personalizzati possono prevalere.
- Test di regressione per l'assenza del doppio prefisso.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.20)

## 0.5.19 — 2026-12-15

- **Friendly name Legacy (Ariabox 09 e altre unità Legacy):** sensori e switch usano il nome esplicito completo «Temperatura Ariabox 09», «Pressione Ariabox 09», «Consumo Ariabox 09», «Ventola 1 Ariabox 09» ecc. La modalità `has_entity_name=False` richiesta dagli `entity_id` storici non aggiunge automaticamente il nome dispositivo: corretto l'accoppiamento fra queste proprietà.
- Nessuna rinomina degli `entity_id` e degli `unique_id`, nessuna cancellazione dello storico e nessun cambiamento a registri, comandi o connessione condivisa Modbus. La climate resta invariata.
- Preservati eventuali nomi personalizzati manualmente nel registro entità di Home Assistant; il driver modifica solo il nome predefinito.
- Test di regressione dedicati ai friendly name delle ventole, dei contatori, della temperatura, della pressione e degli switch Legacy.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.19)

## 0.5.18 — 2026-12-15

- **Connessione Home Assistant condivisa obbligatoria** per tutti i climatizzatori Ariabox attuali e Legacy: eliminata la selezione `shared_connection` e rimossi i client Modbus TCP autonomi e il relativo pool `ariabox_gateways`.
- Config entry esistenti: il valore storico `shared_connection: false` viene ignorato. Restano invariati identificativi delle entità, registri, valori, conversioni, conferma delle scritture Legacy e configurazione del secondo compressore.
- Il gestore ufficiale `async_get_unit` amministra connessione, serializzazione, riconnessione e spacing Legacy. Il flusso di riconfigurazione usa esclusivamente `async_get_temporary_unit`.
- **Rimosso `extra_modbus`** (validazione YAML, modelli di sensori/switch, diagnostica e documentazione operativa). Le vecchie config entry `extra` non vengono eliminate automaticamente per salvaguardare ID e storico: bisogna rimuoverle manualmente da Home Assistant, dopo aver rimosso la relativa sezione YAML.
- Eliminato l'uso diretto di PyModbus dalla integrazione; dipendenza dal dominio Modbus ufficiale. Test statici e di compatibilità aggiornati.
- Nessuna modifica ad Ariabox Card e Smart Scheduler. La modalità di ventilazione Legacy richiede ancora verifica funzionale sul campo.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.18)

## 0.5.17 — 2026-12-15

- **Climatizzatori Ariabox modello attuale e Legacy:** modalità sperimentale `shared_connection` nella configurazione grafica (default disattivata). Quando attiva, `async_get_unit` usa il gestore Modbus ufficiale di Home Assistant 2026.9+ con `ModbusTcpParams`.
- Adattatore compatibile con le attuali letture FC03/FC04/FC01, scrittura FC16 per climate, reset FC06/FC05 e risposte PyModbus. Nessun cambiamento a registri, comandi, unità, `unique_id`, `entity_id`, scheduler o dati Recorder.
- Per Legacy la pausa configurata `rs485_gap_ms` viene delegata a `ModbusUnit.set_message_spacing` anziché duplicare le attese. Timeout configurato tramite `require_timeout`; riconnessione e arbitraggio sono del gestore HA.
- Verifica di riconfigurazione tramite `async_get_temporary_unit`, senza aprire un secondo client TCP autonomo.
- `extra_modbus` resta nella sua architettura precedente e non viene modificato. La modalità sperimentale va attivata per intero per ciascun gateway per evitare di mescolare connessioni gestite e autonome allo stesso endpoint.
- Test automatici del nuovo adattatore superati; da collaudare sul campo con una sola Ariabox prima di un'eventuale distribuzione a tutte le unità.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.17)

## 0.5.16 — 2026-12-14

- **extra_modbus:** pausa configurabile `request_gap_ms` tra transazioni Modbus TCP (default 150 ms, 0–1000 ms), conteggiata dal termine di ogni richiesta anche in caso di timeout. Usa il lock e il pacer condivisi sul gateway, senza moltiplicare connessioni o invii di scrittura.
- **Diagnostica per gateway e slave:** log distinti di disponibilità TCP, slave, tipo registro, indirizzo e numero di errori consecutivi, con avvisi diradati e messaggio di recupero dopo la prima lettura riuscita.
- Conservati indirizzi, slave, fattori di scala, `entity_id`, `unique_id`, statistiche e compatibilità YAML `unique_id`/`input_type` della 0.5.15. Driver Legacy invariato.
- Test di regressione per soglie diagnostiche, isolamento dei contatori per slave e percorso di lettura/scrittura con pacing.
- La pausa può mitigare ma non risolve necessariamente un convertitore non rispondente o risposte TCP tardive.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.16)

## 0.5.15 — 2026-12-14

- **extra_modbus YAML:** accettati `unique_id` come alias di `id` e `input_type` come alias di `register` per sensori, sensori binari e switch, senza modificare il formato interno già esistente.
- Normalizzazione prima della validazione Voluptuous; conflitti tra alias e chiavi originali sono rifiutati esplicitamente.
- Gli `unique_id` effettivi generati da Ariabox (host, porta, categoria, id) restano invariati. Nessuna migrazione automatica degli `entity_id` o delle statistiche di Home Assistant Modbus.
- Documentata la configurazione `Quadro produzione` con i due contatori a slave 3, registri 50536/50780 e scale originali. Test di regressione dedicati.
- Nessuna modifica alle altre Ariabox o al driver RS485 Legacy.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.15)

## 0.5.14 — 2026-12-13

- **RS485 Legacy:** pausa configurabile tra richieste Modbus TCP dirette agli slave del singolo convertitore, valore iniziale `150 ms` (`rs485_gap_ms`, intervallo 0–1000 ms, 0 per disattivare). Attesa calcolata dalla fine della risposta o timeout precedente, protetta dal lock già condiviso sul gateway.
- Applicata a letture input/holding, coil, scritture e letture di conferma Legacy. Non si aggiungono ripetizioni automatiche delle scritture e il tempo di conferma di 10 s resta invariato; il nuovo intervallo può aumentare la durata effettiva delle operazioni.
- **Diagnostica per slave RS485:** conteggio cumulativo degli errori di lettura con numero slave, tipo registro, indirizzo e motivo; warning al primo errore e alle soglie successive, debug negli altri casi.
- Driver non Legacy invariato. Nessuna modifica a entity ID, unique ID, sensori, unità o storico Recorder. Letture ritardate e frammentazione delle risposte TCP non sono automaticamente corrette: PyModbus continua a gestire i Transaction ID.
- Test per primo accesso, intervallo effettivo, timeout, disattivazione della pausa e per la configurazione.
- Aggiunta una card Entità YAML di esempio (`docs/legacy-09-entities.yaml`) per visualizzare i nomi del vecchio YAML nell'ordine «misura + Ariabox 09». Home Assistant 2026.11 gestisce i nomi della dashboard indipendentemente dal friendly name storico: nessuna rinomina automatica del registro, né variazione degli ID.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.14)

## 0.5.13 — 2026-12-13

- **Correzione naming HA 2026.11+:** il tentativo della 0.5.12 di cambiare l'ordine del friendly name globale non è efficace con i nomi composti automaticamente da Home Assistant; evitare nomi interni del tipo `Temperatura Ariabox 09` che potrebbero provocare duplicazione del dispositivo.
- Il driver Legacy usa per `_attr_name` il solo nome della misura (`Temperatura`, `Ventola 1`, `Consumo Ventola 1`), mantenendo associazione al dispositivo, `entity_id`, `unique_id`, storico e nomi personalizzati.
- Documentata la configurazione *Entità → Dispositivo* della card Entità per ottenere `Temperatura Ariabox 09` nell'interfaccia, senza modificare il registro delle entità.
- Aggiunti test per separazione tra nome interno e nome completo da visualizzare.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.13)

## 0.5.12 — 2026-12-13

- **Disponibilità velocità ventole Legacy:** un singolo errore di lettura del registro input `3` non causa immediatamente `unavailable`: il driver riprova **una sola volta dopo 200 ms**, sotto lo stesso lock del gateway. Se anche il secondo tentativo fallisce, il sensore rimane correttamente non disponibile, senza conservare un valore potenzialmente obsoleto.
- Potenza ventole (registro `31`), driver non Legacy, nomi/ID entità, scale e statistiche invariati. Aggiunti test per successo immediato, recupero dopo errore e fallimento persistente.

- Velocità delle ventole confermata in **rpm** sia per il Legacy sia per il driver attuale; nessuna conversione numerica o modifica di unità rispetto alla 0.5.11.
- Test di regressione per l'unità rpm delle ventole e la potenza in W.

- **Nomi visualizzati dei sensori/switch Legacy:** stesso formato del vecchio YAML (`Consumo istantaneo Ariabox 09`, `Temperatura Ariabox 09`, `Ventola 1 Ariabox 09`, `Consumo Ventola 1 Ariabox 09`), evitando il prefisso `Ariabox 09` generato prima del tipo di misura.
- Solo `friendly_name` predefinito; nessun cambio agli `entity_id`, `unique_id`, valori/scale, statistiche o climate.
- Driver non Legacy, altre Ariabox e sensori Modbus YAML rimangono invariati. Le personalizzazioni esplicite dei nomi in Home Assistant restano prioritarie.
- Aggiunti test di regressione per l'ordine dei nomi di sensori, ventole, allarmi e reset, e per gli entity ID originari.
- Da collaudare sul dispositivo reale: nomi visualizzati, stabilità del sensore velocità ventola 2 e comportamento dopo eventuali due letture fallite.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.12)

## 0.5.11 — 2026-12-13

- **Legacy:** aumentata da 3,5 a 10 secondi la finestra cumulativa di attesa per le letture di conferma dopo una singola scrittura Modbus (es. cambio modalità registro 1: richiesto 3, letto 1); nessuna ripetizione del comando. Il tempo effettivo può essere maggiore per latenza di rete.
- Aggiunti test di regressione per l'attesa complessiva di 10 s e per la conferma di un cambio modalità ritardato oltre 3,5 s.
- Anche dopo 10 s, un valore discordante deve restare un errore: occorrerà verificare mappa dei registri/stato controller se il caso persiste.

- Driver Ariabox **attuale / non Legacy**: corretta la scala dei registri holding `32012` e `32013` da `1` a `0.1`, mantenendo l'unità visualizzata in **bar**. Segnalazione da collaudare: valore precedente 10 volte superiore al reale.
- Driver Legacy, pressione aria in Pa, non modificato. Card e statistiche non vengono riscritte.
- Aggiunto test di regressione per unità, registri e fattore di scala.
- **Collaudo sul campo confermato:** pressioni alta/bassa sul driver non Legacy corrette e attesa di conferma Legacy di 10 s efficace sui comandi. Prove comunicate dall'utente il 13 dicembre 2026.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.11)

## 0.5.10 — 2026-12-13

- **Correzione scritture Modbus Legacy:** dopo il comando ON/OFF o di setpoint/modalità, lettura di conferma con attesa progressiva fino a circa 3,5 secondi. Evita il falso errore `Registro 0: valore richiesto 1, letto 0` quando la macchina aggiorna il registro con ritardo.
- **Nessuna ripetizione automatica del comando di scrittura.** Un solo comando Modbus; solo le letture vengono ripetute con lock TCP condiviso.
- Se il valore resta differente dopo il tempo massimo, errore esplicito con ultimo valore osservato. Timeout delle sole letture segnalati separatamente; non si assume che il comando sia andato a buon fine.
- Codice funzione di scrittura invariato (FC16). Driver attuale, migrazione Legacy 0.5.9, ID entità, climate e statistiche invariati.
- Aggiunti test di conferma immediata, lenta, assente, errore transitorio, spegnimento e sicurezza del percorso di scrittura.
- **Collaudo operativo ancora necessario:** verificare accensione e spegnimento reali sul gateway Ariabox.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.10)

## 0.5.9 — 2026-12-13

- **Fix migrazione Legacy all'avvio:** rimosso il primo controllo che mostrava erroneamente messaggi `Cannot migrate ... reclaim_after_start=False`.
- La migrazione di recupero parte solo quando Home Assistant raggiunge `CoreState.running`, e durante una ricarica a sistema già avviato.
- Marcato con `@callback` l'handler dell'evento `EVENT_HOMEASSISTANT_STARTED` per eseguire le operazioni sul registro entità nel thread/event loop corretto e non in executor.
- Aggiunti test di regressione sul ciclo di vita, evitando la doppia migrazione e i controlli durante `STARTING`.
- Inalterati controlli anti-collisione, nomi legacy, `unique_id`, climate e statistiche Recorder.
- Nessun test su Home Assistant reale nel rilascio: da collaudare su Ariabox 09 con vecchi sensori YAML disattivati.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.9)

## 0.5.8 — 2026-12-13

- **Correzione migrazione Legacy** per le entità YAML Modbus orfane visualizzate da Home Assistant come `unavailable` con attributo `restored: true` anche dopo la rimozione dello YAML.
- Identificazione delle entità Modbus realmente attive con il registro delle piattaforme: le entità attive non sono mai sovrascritte, anche se indisponibili.
- Recupero dell'ID precedente solo per voci Modbus YAML non possedute da altre config entry, non disabilitate e sicuramente non attive.
- Eventuale stato ripristinato rimosso dalla state machine dopo la rimozione della sola voce orfana del registro; le statistiche Recorder non sono eliminate.
- Log diagnostici estesi per i conflitti non risolti (`platform`, `config_entry_id`, `state`, `restored`, `active_modbus`).
- Aggiunti test di regressione per `restored: true`, entità indisponibili realmente attive, registrazioni disabilitate e altre integrazioni.
- Collaudo su Home Assistant reale necessario, in particolare per la continuità del contatore energetico.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.8)

## 0.5.7 — 2026-12-13

- Migrazione Legacy automatica di vecchie entità Modbus YAML rimaste nel registro e non più attive, dopo l'avvio completo di Home Assistant.
- Rimozione controllata della **sola voce orfana del registro entità** quando il vecchio ID è occupato: richiesta origine `modbus`, assenza di config entry associata, entità non disabilitata, nessuno stato presente; qualsiasi dubbio o collisione attiva blocca l'operazione.
- Assegnazione dell'entity ID storico al nuovo sensore Legacy senza cambiare l'unique ID, la climate o la configurazione; le statistiche Recorder non sono eliminate né modificate.
- La migrazione è ripetibile e lascia invariati i nomi già corretti; nessuna eliminazione automatica per altre integrazioni o sensori ancora attivi.
- Aggiunti test di sicurezza della migrazione per entità attive, non disponibili, disabilitate e gestite da altre configurazioni.
- **Collaudo hardware da eseguire**: verificare la continuità dei valori e delle statistiche energetiche, soprattutto se sono presenti serie statistiche con due nomi diversi.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.7)

## 0.5.6 — 2026-12-13

- **Correzione Legacy:** ID di sensor e switch nel formato storico `tipo_ariabox_XX` (esempio `sensor.pressione_ariabox_09`), evitando il prefisso `ariabox_09_` introdotto dalla generazione automatica dei nomi Home Assistant.
- Migrazione automatica nel registro per gli ID errati riconoscibili generati dalle versioni precedenti; `unique_id` invariati, climate invariata, ID personalizzati rispettati, collisioni con vecchi sensori YAML segnalate senza sovrascritture.
- Disattivati nel Legacy i sensori del secondo compressore indipendentemente da configurazioni obsolete; pulizia delle eventuali entità secondarie registrate.
- Inclusi asset di logo automatico per tema chiaro/scuro (nero/bianco, trasparenti) già preparati su main; test di visualizzazione Home Assistant da completare.
- Driver attuale e moduli Modbus generici 0.5.5 non modificati.
- Verifiche automatiche: Python compileall e test unitari dei nomi Legacy; collaudo operativo sui diversi impianti da eseguire.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.6)

## 0.5.5 — 2026-12-12

- Nuova configurazione opzionale `ariabox: extra_modbus:` in YAML per gateway Modbus TCP anche senza unità Ariabox.
- Sensori generici: holding/input, uint16/int16/uint32/int32/float32, ordine parole, scala, offset, precisione, intervallo di scansione, metadati Home Assistant.
- Sensori binari: coil/discrete/holding/input con valore attivo configurabile.
- Switch: coil/holding, comando ON/OFF configurabile e lettura di conferma.
- Connessioni Modbus TCP e lock condivisi con i dispositivi Ariabox esistenti quando host e porta coincidono.
- ID entità aggiuntive stabili per gateway, categoria e ID YAML; nessuna modifica dei loro ID precedenti, driver attuale e Legacy invariati.
- Schema YAML con controlli su indirizzi, slave, intervalli, duplicati e scritture coil.
- **Stato del collaudo:** sintassi e configurazione da verificare in CI; test su Home Assistant reale della nuova funzione a cura degli impianti pilota. Logo automatico per tema escluso da questa versione.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.5)

## 0.5.4 — 2026-12-11

- Aggiornamento API Climate native e Device Registry.
- Pressioni alta e bassa in bar (conversione da MPa), registri invariati.
- Rilevamento secondo compressore incluso dalla 0.5.3.
- Logo adattivo e compatibilità card da completare; collaudo hardware non eseguito.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.4)

## 0.5.3 — 2026-12-11

Rilevamento secondo compressore durante configurazione e riconfigurazione: auto (registro input 30004 >= 200), yes, no. Configurazioni esistenti conservate. Legacy invariato. In caso di errore lettura mantiene il valore precedente se disponibile. Logo adattivo non incluso. Collaudo hardware da effettuare.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.3)

## 0.5.2 — 2026-12-11

Correzione riconfigurazione: conserva i dati intermedi, non ripristina gli indirizzi Legacy durante la modifica e aggiorna la stessa config entry. Verifica connessione e collisioni già presenti. Non collaudato su hardware. Logo adattivo ancora in backlog.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.2)

## 0.5.1 — 2026-12-08

Legacy: suggerisce gli entity_id originali YAML in base al nome macchina, opzione attiva di default. Non modifica automaticamente il registro esistente né gli unique_id. Rimuovere la configurazione YAML corrispondente e liberare gli ID prima della nuova configurazione, dopo backup. Corretto registro spegnimento Legacy. Logo invariato. Nessun test su hardware reale.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.1)

## 0.5.0 — 2026-12-06

- Driver Legacy: climate, contatore energia, pressione e reset, 2/3 ventole configurabili. Registro ore escluso.
- Connessione TCP e lock condivisi per host/porta, controllo slave duplicati in configurazione.
- Driver attuale predefinito per installazioni esistenti.
- Logo locale Ariabox.

Configurare ogni macchina separatamente con lo stesso IP/porta e slave distinti. I parametri timeout/retries della prima connessione sono condivisi. Le letture sono serializzate per ciclo, non esiste ancora una coda con priorità scritture o ritardo configurabile. Nessun collaudo hardware; verificare compatibilità card e reset. Non eseguire contemporaneamente il vecchio YAML sullo stesso gateway. Le entità energia legacy possono richiedere aggiornamento della dashboard.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.5.0)

## v0.4.0 — 2026-12-01

Note di release non disponibili.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/v0.4.0)

## 0.3.1 — 2026-11-30

Note di release non disponibili.

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.3.1)

## 0.3.0 — 2026-11-30

Ariabox Modbus v0.3.0

[Release](https://github.com/czaganelli/ha-ariabox/releases/tag/0.3.0)

## Storico precedente (testo originale conservato)

## 0.2.0
- Riconfigurazione grafica.
- Test Modbus.
- Secondo compressore opzionale.
- PyModbus 3.13.1.

## 0.3.0
Monitoraggio ventole 0–3, slave 11–13, reset holding 0, potenza totale. Nessuna regolazione velocità.


## Note originali delle versioni (archivio)


### 0.4.0

# 0.4.0 experimental
- Configurable Modbus timeout and retries in setup and reconfigure.
- Immediate single-register readback after climate writes instead of full diagnostic refresh.
- Existing entry IDs retained.
- Differentiated polling not yet implemented. Runtime testing pending.



### 0.5.0

# Ariabox 0.5.0

- Driver Legacy: climate, contatore energia, pressione e reset, 2/3 ventole configurabili. Registro ore escluso.
- Connessione TCP e lock condivisi per host/porta, controllo slave duplicati in configurazione.
- Driver attuale predefinito per installazioni esistenti.
- Logo locale Ariabox.

Configurare ogni macchina separatamente con lo stesso IP/porta e slave distinti. I parametri timeout/retries della prima connessione sono condivisi. Le letture sono serializzate per ciclo, non esiste ancora una coda con priorità scritture o ritardo configurabile. Nessun collaudo hardware; verificare compatibilità card e reset. Non eseguire contemporaneamente il vecchio YAML sullo stesso gateway. Le entità energia legacy possono richiedere aggiornamento della dashboard.



### 0.5.1

# 0.5.1

Legacy: suggerisce gli entity_id originali YAML in base al nome macchina, opzione attiva di default. Non modifica automaticamente il registro esistente né gli unique_id. Rimuovere la configurazione YAML corrispondente e liberare gli ID prima della nuova configurazione, dopo backup. Corretto registro spegnimento Legacy. Logo invariato. Nessun test su hardware reale.



### 0.5.2

# 0.5.2
Correzione riconfigurazione: conserva i dati intermedi, non ripristina gli indirizzi Legacy durante la modifica e aggiorna la stessa config entry. Verifica connessione e collisioni già presenti. Non collaudato su hardware. Logo adattivo ancora in backlog.



### 0.5.3

# 0.5.3
Rilevamento secondo compressore durante configurazione e riconfigurazione: auto (registro input 30004 >= 200), yes, no. Configurazioni esistenti conservate. Legacy invariato. In caso di errore lettura mantiene il valore precedente se disponibile. Logo adattivo non incluso. Collaudo hardware da effettuare.



### 0.5.4

# 0.5.4
- Aggiornamento API Climate native e Device Registry.
- Pressioni alta e bassa in bar (conversione da MPa), registri invariati.
- Rilevamento secondo compressore incluso dalla 0.5.3.
- Logo adattivo e compatibilità card da completare; collaudo hardware non eseguito.

