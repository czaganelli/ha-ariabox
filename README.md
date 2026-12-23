# Ariabox Modbus

Integrazione personalizzata per Home Assistant per monitorare e controllare le unità Ariabox tramite Modbus TCP. Versione nel ramo main: **0.6.2**. Connessione Modbus condivisa obbligatoria.

## Diagnostica della lettura giri su Legacy — 0.6.2

Ogni ventola ha contatori separati. Se manca la prima risposta sui giri (registro 3), il driver attende 200 ms e riprova una sola volta. Se il secondo tentativo riesce, i giri sono validi. L’avviso sui recuperi compare al terzo recupero nella finestra di 10 minuti avviata dal primo recupero.

Quando entrambi i tentativi falliscono, i giri risultano indisponibili. Il contatore dei cicli consecutivi torna a zero alla prima lettura valida dei giri. Un avviso con valore 1 indica il primo ciclo fallito della serie. Gli avvisi successivi sono diradati.

L’avviso indica anche l’esito della lettura successiva della potenza (registro 31) sulla stessa ventola e nello stesso ciclo. Una risposta da 0 W è valida. Se la potenza è disponibile, la comunicazione ha funzionato almeno per quella lettura. Se manca anche la potenza, confrontare gli altri slave sullo stesso convertitore e allo stesso orario. Questi dati da soli non identificano la causa del timeout.

## Ventole Nicotra Gebhardt DDMP — 0.6.1

La stessa gestione vale per le Ariabox Legacy e Current con DDMP 10/10 M6A2 DA5+FL. Il driver legge insieme i valori degli Input Register 10 e 17 dello stesso ciclo e riconosce le 13 combinazioni del [manuale DDMP, sezioni 17.3.1 e 18.2](https://www.nicotra-gebhardt.com/it/infocenter/downloadcenter/manuali-d-uso/ventilatori/928-ec-fan-series-ddmp-italian-version/file.html). Un timeout sui giri (registro 3) o sulla potenza (31) è un problema di lettura. Il codice 4/255 indica invece che la ventola ha segnalato una perdita di comunicazione.

- Il sensore **Storico allarmi ventole** conta gli allarmi aperti. L’attributo `eventi` conserva fino a 20 episodi per Ariabox, con ventola, slave, codice, descrizione, prima rilevazione, eventuale comando di reset e fine. Gli orari indicano le letture del driver. Un episodio iniziato e terminato fra due letture può sfuggire.
- Per gli allarmi con riavvio interno e per la perdita di sincronismo (3/0) il driver ricontrolla alla prossima lettura, normalmente dopo circa un minuto. Se il codice persiste appare un avviso in Home Assistant. Un blocco o un codice sconosciuto genera un avviso alla prima lettura completa. Se la verifica fallisce, lo storico resta aperto. Solo 0/0 conferma il rientro.
- Il reset generale può riavviare il motore. Verificare e risolvere la causa del blocco prima di usare lo switch. Il driver non forza il riarmo. Disattivare eventuali automazioni di reset indiscriminato. Lo storico indica un comando da switch HA anche se lo switch è azionato da un’automazione.

### Inoltro facoltativo delle notifiche

Il driver pubblica l’evento `ariabox_event` di tipo `fan_alert` quando crea un avviso. Questa automazione inoltra gli avvisi al servizio scelto senza comandare i motori. Sostituire `notify.notify` se necessario. La notifica persistente in Home Assistant funziona anche senza automazione.

```yaml
alias: Ariabox - Avvisi ventole
triggers:
  - trigger: event
    event_type: ariabox_event
    event_data:
      type: fan_alert
actions:
  - action: notify.notify
    data:
      title: "{{ trigger.event.data.title }}"
      message: "{{ trigger.event.data.message }}"
mode: queued
max: 50
```

## Letture Modbus e conferme — 0.6.0

Durante il ciclo di lettura un comando può passare appena termina la richiesta in corso. Il driver protegge la scrittura e la conferma sulla stessa Ariabox. La finestra Legacy di **10 secondi per registro** inizia dopo la risposta alla scrittura e comprende le letture di verifica. L’attesa iniziale del bus, la scrittura e gli altri registri di un comando composto possono aumentare la durata totale. In caso di timeout verifica lo stato effettivo della macchina.

Un errore sui giri della ventola viene azzerato solo da una lettura riuscita dello stesso registro. La riuscita di una lettura di potenza lascia invariato il conteggio dei giri. Un timeout può ancora dipendere dalla linea o dal convertitore.

Con intervallo di 30 secondi e tre ventole, una Legacy esegue 21 richieste al primo ciclo e poi alterna 14 e 17 richieste in condizioni regolari. Gli stati dei reset vengono riletti circa ogni minuto e dopo il relativo comando. Temperatura, potenza e giri continuano a essere letti a ogni ciclo. I dispositivi Current con due compressori tornano alle letture separate fino al successivo caricamento se fallisce una lettura combinata.

Riavvia Home Assistant dopo l’aggiornamento. Mantieni la configurazione esistente.

## Temperature minime corrette — 0.5.25

Il controllo `climate` dichiara come temperatura minima **16 °C per Ariabox
Current** e **17 °C per Ariabox Legacy**. La precedente pubblicazione del
minimo Current a 10 °C era troppo permissiva. Questa correzione cambia
soltanto la validazione dei setpoint; non cambia i registri Modbus né le
entità esistenti. Lo Smart Scheduler 0.2.13 utilizza gli stessi limiti.

## Configurazione in un'unica schermata — 0.5.24

La nuova configurazione presenta subito modello, indirizzo IP, parametri Modbus,
numero ventole e **tutti e tre gli indirizzi slave delle ventole**. Non serve
una seconda schermata per visualizzare gli slave: il driver usa soltanto
quelli necessari per il numero di ventole selezionato. Per Legacy 0/1
ventole vengono normalizzate a 3 perché il modello richiede 2 o 3 ventole.

Il secondo compressore non è richiesto nel modulo di creazione:
per il modello Attuale si usa il rilevamento automatico della capacità;
per il Legacy è sempre disabilitato. Il modulo unico mostra anche i
parametri Legacy opzionali, ignorati dal modello Attuale.

Il logo bianco locale (`brand/dark_icon.png` e `brand/dark_logo.png`)
è già fornito. Se appare nero su tema scuro, verificare che la cartella
`brand` sia presente nella copia installata, riavviare Home Assistant
e svuotare la cache del browser. La scelta del tema per le immagini del
brand è gestita dal frontend di Home Assistant.

## Configurazione Legacy semplificata — 0.5.23

Nella versione 0.5.23, quando si aggiungeva una Ariabox veniva chiesto prima il modello.
Se si sceglie **Legacy**, nella schermata successiva non viene mostrata
la selezione del **secondo compressore**; per il modello Attuale resta
disponibile. Le macchine già configurate e riconfigurate mantengono
le impostazioni e gli ID esistenti.

## Ripristino automatico ID Legacy doppi — 0.5.22

Quando Home Assistant crea un ID con il nome del dispositivo sia prima
sia dopo il nome del sensore (esempio:
`sensor.ariabox_10_consumo_istantaneo_ariabox_10`), il driver Legacy
lo riconosce come un ID generato automaticamente e lo migra in
`sensor.consumo_istantaneo_ariabox_10` al completamento dell'avvio,
oppure alla ricarica dell'integrazione con Home Assistant già avviato.

Sono supportate le misure e i reset Legacy già riconosciuti dal
driver. Sono preservati gli `unique_id`, la configurazione, i
registri Modbus e i dati Recorder. **Non vengono cancellati**
ID personalizzati o entità ancora attive appartenenti ad altre integrazioni.
Se il nuovo ID è occupato, la migrazione avviene soltanto se è verificata
l'esistenza di una vecchia entità YAML Modbus ormai orfana; negli altri
casi viene segnalato un conflitto nei log e l'ID non cambia.

Ottimizzazione diagnostica: le letture Legacy che tornano disponibili
azzerano il contatore degli errori consecutivi del relativo slave e
riportano il recupero nei log, senza cambiare timeout, intervalli,
priorità di lettura o scritture Modbus.

**Prima dell'installazione:** creare un backup di Home Assistant con
Recorder. Dopo il riavvio controllare i sensori della Ariabox 10 e
gli eventuali riferimenti YAML alle entità rinominate. Eventuali
statistiche già registrate sotto i vecchi ID non vengono unite
automaticamente ai nuovi identificativi.

## Logo adattivo chiaro/scuro (0.5.23)

Il driver contiene già quattro immagini di brand, nella cartella
`custom_components/ariabox/brand/`:

- `icon.png` e `logo.png`: **neri**, con fondo trasparente, per il tema chiaro.
- `dark_icon.png` e `dark_logo.png`: **bianchi**, con fondo trasparente, per il tema scuro.

Lo script `scripts/build_brand.py` verifica ora anche il colore reale dei
pixel visibili, così un'eventuale regressione non può generare inavvertitamente
un logo nero per il tema scuro.

Se in Home Assistant il logo rimane nero con il tema scuro, controllare
prima la versione installata (i file di `brand/` devono essere copiati
nell'integrazione), quindi ricaricare la pagina senza cache e riavviare
Home Assistant. L'interfaccia **HACS** può utilizzare immagini CDN diverse
dalle immagini locali di Home Assistant; perciò l'aspetto in HACS non
dimostra che `dark_icon.png` locale sia errato.

## Ultimo sbrinamento — 0.5.21

Sulle Ariabox **attuali** (non Legacy) il driver espone il nuovo sensore
`sensor.<unità>_ultimo_sbrinamento`, con `device_class: timestamp`.
Il valore rappresenta **l'ultima transizione osservata da 0 a 1**
del registro Modbus **32018**, non un timestamp fornito direttamente
dalla centralina. Il valore viene salvato nel sistema di archiviazione
Home Assistant e ripristinato dopo i riavvii.

Al primo avvio, se la macchina è già in sbrinamento e non c'è ancora
uno storico, viene riportato il momento della prima osservazione,
non necessariamente quello esatto d'inizio. Se uno sbrinamento
inizia e termina interamente tra due letture, può non essere rilevato.
Fino al primo evento osservato, il sensore non ha un valore.
La Ariabox Card 1.2.19 presenta lo stato 0/1 come No/Sì e
visualizza l'ultima data e ora, quando disponibili.

## Funzionalità
- Driver attuale e Legacy selezionabili nella configurazione grafica.
- Climate: accensione, spegnimento, temperatura, setpoint, modalità e ventilazione secondo il modello.
- Diagnostica del compressore e sensori del circuito frigorifero sul modello attuale; pressioni alta e bassa in bar.
- Secondo compressore opzionale: rilevamento automatico (registro input 30004, soglia 200) oppure scelta manuale.
- Monitoraggio ventole configurabili, giri, consumi, allarmi e reset; nessun comando diretto di velocità dei motori aggiuntivi.
- Driver Legacy: temperatura, pressione aria, reset pressione, potenza ed energia, due o tre ventole. Registro ore escluso.
- Connessione Modbus ufficiale condivisa da Home Assistant per modello attuale e Legacy; controllo collisioni slave.
- Test di lettura durante configurazione, senza scritture; riconfigurazione della stessa config entry.
- **Legacy 0.5.6:** entity ID corretti nel formato `sensor.pressione_ariabox_09` (non `sensor.ariabox_09_pressione`) per tutte le entità sensor/switch; correzione automatica degli ID sbagliati generati dal driver, preservando gli ID personalizzati.
- Driver Legacy: nessun sensore relativo al secondo compressore, anche se presente in configurazioni storiche.
- **0.5.18:** ritirato il driver generico `extra_modbus`; utilizzare l'integrazione ufficiale Home Assistant Modbus per i dispositivi generici.

## Friendly name delle unità Legacy — 0.5.20

Home Assistant 2026.4+ antepone automaticamente il nome dispositivo
ai friendly name. Il driver Legacy ora fornisce solo il nome della misura,
ad esempio «Temperatura», «Pressione», «Consumo istantaneo», «Ventola 1».
Home Assistant visualizza quindi **«Ariabox 09 Temperatura»**,
**«Ariabox 09 Pressione»** ecc., senza duplicare «Ariabox 09».

Il driver non può imporre l'ordine storico «Temperatura Ariabox 09»
tramite il normale sistema di composizione del nome, mantenendo
l'associazione tra entità e dispositivo. Gli `entity_id` storici
continuano ad avere quell'ordine, ad esempio
`sensor.temperatura_ariabox_09`.

Non vengono modificate le configurazioni, gli ID delle entità, lo storico
o gli eventuali nomi personalizzati manualmente nel registro.


## Ripristino automatico delle entità Legacy — 0.5.9

**Correzione 0.5.9:** la migrazione dei nomi viene eseguita una sola volta, dopo che Home Assistant è realmente in stato `RUNNING`, oppure subito se si ricarica l'integrazione a Home Assistant già avviato. La 0.5.8 generava avvisi prematuri `reclaim_after_start=False` durante il primo controllo: non indicavano da soli un fallimento definitivo. Il callback è ora eseguito nel thread dell'event loop di Home Assistant, evitando l'esecuzione delle operazioni sul registro in un executor.

Il controllo di sicurezza rimane attivo: si possono recuperare solo i nomi occupati da entità Modbus YAML orfane, non più attive e prive di config entry. Non vengono cancellate statistiche Recorder, non vengono cambiati gli `unique_id` e la climate rimane invariata. In caso di conflitto effettivo, i log riportano la causa.

### Comportamento delle versioni precedenti

**Novità 0.5.8:** Home Assistant può mantenere una vecchia entità YAML nel registro come stato `unavailable` con attributo `restored: true`, anche se lo YAML è già stato commentato. La 0.5.7 trattava questi stati ripristinati come entità attive e non poteva recuperarne gli ID.

La 0.5.8 distingue lo **stato ripristinato** dall'**entità effettivamente caricata** interrogando anche le piattaforme Modbus correnti: se la voce appartiene a un vecchio Modbus YAML senza config entry e non è disabilitata, nessuna piattaforma Modbus la utilizza e il suo unico stato è `unavailable`/`restored: true`, la migrazione libera il nome e lo assegna al nuovo driver. Non tocca le statistiche Recorder.

Quando un conflitto non è risolvibile in sicurezza, i log ora indicano `platform`, `config_entry_id`, `disabled_by`, `state`, `restored` e `active_modbus`, per capire con precisione perché il vecchio nome rimane occupato.

**Nota:** nessuna automazione di cancellazione è prevista per sensori ancora attivi o per entità non verificabili; effettuare il backup completo prima dell'installazione e verificare lo storico energetico dopo il riavvio.

### Procedura introdotta nella 0.5.7

La versione 0.5.7 estende la migrazione della 0.5.6. Se l'ID storico è ancora occupato nel registro da **un'entità YAML Modbus non più attiva**, la migrazione può liberarlo **automaticamente dopo che Home Assistant ha completato l'avvio**. Il nuovo driver Legacy recupera così l'ID storico, senza rimuovere o ricreare la configurazione Ariabox e senza toccare le statistiche nel Recorder.

Per sicurezza, il driver procede **solo** se la vecchia voce del registro risulta appartenere a Modbus YAML (piattaforma `modbus`, senza config entry), non è disabilitata manualmente e **non esiste alcuno stato attivo, inattivo o non disponibile** con quell'ID. Se l'origine non è certa, la rinomina viene saltata e compare un avviso nei log: nessuna entità in uso viene sovrascritta.

**Procedura di prova:** fare un backup completo (incluso Recorder), lasciare commentato il vecchio YAML ed effettuare un riavvio completo di Home Assistant. Verificare che `sensor.consumo_ariabox_09` mostri i valori attuali e lo storico prima di eliminare qualsiasi elemento manualmente. Eventuali statistiche già create con il nuovo ID devono essere controllate separatamente: non vengono unite in automatico. Se un sensore non viene rinominato, leggere i log `custom_components.ariabox.legacy_migration` e verificare l'origine dell'entità che occupa il nome.

### Nomi generati dalla versione 0.5.6


Per una macchina denominata **Ariabox 09** i sensori e gli switch vengono creati con gli ID tradizionali:

```text
climate.ariabox_09                 (invariata)
sensor.pressione_ariabox_09
sensor.temperatura_ariabox_09
sensor.consumo_istantaneo_ariabox_09
sensor.consumo_ariabox_09
sensor.ventola_1_ariabox_09
sensor.consumo_ventola_1_ariabox_09
sensor.allarme_1_ventola_1_ariabox_09
sensor.allarme_2_ventola_1_ariabox_09
sensor.potenza_totale_ventole_ariabox_09
switch.reset_pressione_ariabox_09
switch.reset_ventola_1_ariabox_09
```

Le entità delle ventole 2 e 3, se configurate, seguono lo stesso schema. All'avvio, gli ID errati che corrispondono esattamente agli schemi generati dalle versioni precedenti vengono rinominati automaticamente nel registro Home Assistant **senza modificare gli unique ID**. Gli ID personalizzati e la climate non vengono rinominati. Se il nome è occupato, la 0.5.7 recupera automaticamente soltanto le vecchie voci Modbus YAML sicuramente non più attive; tutti gli altri conflitti vengono registrati senza cancellazioni.

**Prima dell'aggiornamento:** effettuare un backup; dopo il riavvio controllare automazioni, dashboard, template e script che utilizzano gli ID precedenti. Eventuali riferimenti YAML devono essere aggiornati. Per il modello Legacy i sensori del secondo compressore non vengono creati; eventuali vecchie entità secondarie appartenenti alla config entry vengono rimosse dal registro.

## Conferma comandi Modbus Legacy — 0.5.10

La versione 0.5.10 corregge i falsi errori di conferma che possono comparire
con l'accensione e lo spegnimento del modello Legacy (esempio:
`Registro 0: valore richiesto 1, letto 0`).

Dopo **una sola scrittura Modbus**, il driver legge più volte il registro
per un massimo di circa **3,5 secondi** nella release 0.5.10, finché il valore non corrisponde
a quello richiesto. Se il controller applica il comando con ritardo,
la richiesta termina correttamente senza ripetere la scrittura.

Se il registro non conferma il valore entro il limite, il driver continua
a segnalare l'errore e riporta l'ultimo valore letto. Se nessuna lettura
riesce, indica il problema di comunicazione. L'ACK Modbus della scrittura
**non viene considerato da solo prova dell'accensione**.

La modifica riguarda soltanto le scritture **Legacy**: il driver Ariabox
attuale mantiene i tempi e il comportamento precedenti. Il codice di
funzione Modbus di scrittura resta invariato. Si raccomanda di verificare
che l'unità si accenda e si spenga davvero e che lo stato climate
si aggiorni. Nessuna modifica alle statistiche o agli ID delle entità.

## Conferma Legacy a 10 secondi — versione 0.5.11

A seguito di un collaudo con errore `Registro 1: comando 3 inviato ma non confermato dopo 3.50 s; ultimo valore letto 1`, il tempo complessivo delle **attese fra le letture di conferma** del driver Legacy è stato esteso da **3,5 a 10 secondi**. Il timeout effettivo dell'azione può essere leggermente superiore perché comprende anche i tempi di comunicazione Modbus. La prima lettura è immediata e i controlli successivi sono progressivi.

La scrittura Modbus viene eseguita **una sola volta**; non si ripete il comando, non si modifica il driver non Legacy e restano invariati ID, climate e statistiche. Se dopo 10 secondi di attese il registro 1 indica ancora `1` anziché `3`, occorrerà verificare se la macchina rifiuta il cambio modalità o se quel registro segnala uno stato effettivo diverso da quello comandato.

**Stato:** inclusa nella release **0.5.11**. Il limite di 10 s riguarda le attese cumulative fra letture di conferma; la durata totale dell'azione può essere maggiore a causa delle comunicazioni Modbus.

## Correzione pressione driver attuale — versione 0.5.11

Per i sensori `Alta pressione sistema` (registro holding `32012`) e `Bassa pressione sistema` (registro holding `32013`) è predisposto un fattore di scala `0.1` al posto di `1`. Il valore restituito dal registro viene quindi visualizzato in bar come `raw * 0.1` (esempio: `250` → `25.0 bar`), per correggere la lettura riferita come dieci volte maggiore del valore reale.

**Stato:** modifica inclusa nella release **0.5.11**. L'interpretazione fisica dei registri è da confermare in collaudo con valori rilevati dal dispositivo; la segnalazione non dimostra che l'unità originaria sia hPa. Il driver Legacy (pressione dell'aria in Pa) non viene modificato. La Card non applica ulteriori moltiplicazioni ai valori.

## Letture intermittenti della velocità ventole Legacy — 0.5.12

Se la velocità di una singola ventola Legacy risulta temporaneamente `Non disponibile` mentre la sua potenza continua a essere letta, può essere fallita la lettura Modbus del solo registro input `3`. Per ridurre questi falsi cambi di disponibilità il driver effettua, **solo per la velocità delle ventole Legacy**, un secondo tentativo dopo **200 ms**. Se anche il secondo tentativo fallisce, il sensore resta non disponibile e il log di debug conserva l'errore: il driver **non riutilizza misure vecchie**. Nessuna modifica alle unità in `rpm`, alle altre letture, ai comandi Modbus o agli ID delle entità.

**Stato:** incluso nella release **0.5.12**; verificare sul campo che la velocità della ventola 2 non diventi indisponibile per un singolo errore transitorio.

## Nomi Legacy su Home Assistant 2026.11+ — 0.5.13

La versione **0.5.12** aveva tentato di sostituire i nomi predefiniti con
l'ordine del vecchio YAML, per esempio `Temperatura Ariabox 09`. Le versioni
recenti di Home Assistant invece **compongono automaticamente il nome
predefinito** aggiungendo il dispositivo prima del nome della misura.
Di conseguenza cambiare `_attr_name` in `Temperatura Ariabox 09` non
garantisce il risultato; può anche duplicare il nome del dispositivo.

Dalla release 0.5.13 il driver Legacy fornisce soltanto la parte
relativa alla misura (`Temperatura`, `Pressione`, `Ventola 1`,
`Consumo Ventola 1`), preservando i nomi dell'integrazione e l'associazione
al dispositivo. Home Assistant mostrerà per impostazione predefinita
`Ariabox 09 Temperatura`.

**Per ottenere la disposizione storica nella card Entità** senza cambiare
`entity_id`, configurare il campo *Nome* della singola riga come
*Composto* con le parti **Entità**, poi **Dispositivo**. In YAML Lovelace:

```yaml
type: entities
entities:
  - entity: sensor.temperatura_ariabox_09
    name:
      - type: entity
      - type: device
  - entity: sensor.ventola_1_ariabox_09
    name:
      - type: entity
      - type: device
```

Per una resa indipendente da nomi personalizzati e da eventuali valori
precedenti rimasti nel registro, usare una stringa esplicita nella riga,
per esempio `name: Temperatura Ariabox 09`.

Il driver non altera automaticamente i nomi scelti dall'utente nel registro
delle entità. Questa modifica è inclusa nella release **0.5.13** e necessita
collaudo sul dispositivo reale; per ottenere il nome nel formato del vecchio
YAML nella card, impostare esplicitamente il nome nella riga della card.

## Tentativo di rinomina dei nomi Legacy — 0.5.12

Nella migrazione da Modbus YAML al driver Legacy, i nomi mostrati nelle card
di Home Assistant possono apparire come `Ariabox 09 Temperatura` invece del
precedente `Temperatura Ariabox 09`. La release **0.5.12** contiene una correzione che ripristina lo stesso ordine dei nomi
visibili del vecchio YAML, ad esempio:

- `Consumo istantaneo Ariabox 09`
- `Consumo Ariabox 09`
- `Temperatura Ariabox 09`
- `Pressione Ariabox 09`
- `Ventola 1 Ariabox 09`
- `Consumo Ventola 1 Ariabox 09`

Si applica ai soli sensori e switch **Legacy**, con `legacy_names` attivo.
La nomenclatura rimane distinta dagli `entity_id`, che **non cambiano**;
ugualmente invariati gli `unique_id`, i valori, il database Recorder,
le altre integrazioni e Ariabox ancora gestite tramite YAML.
Home Assistant continua a rispettare le eventuali personalizzazioni
esplicite del nome configurate tramite l'interfaccia utente.

## Pausa inter-request RS485 per Legacy — 0.5.14

Ogni Ariabox ha un convertitore Ethernet/RS485 dedicato. Il driver Legacy
interroga in sequenza gli slave 1–6 dietro il singolo convertitore. In caso
di risposte tardive o timeout, una raffica di richieste senza intervallo
può aggravare gli errori di comunicazione.

La prossima versione introduce il parametro **Pausa RS485 tra richieste (ms)**,
visibile nella procedura *Riconfigura* della sola Ariabox Legacy. Il valore
predefinito è **150 ms**; è possibile selezionare **0 ms** per tornare al
comportamento originale oppure fino a **1000 ms** per il collaudo.
La pausa parte dalla fine della richiesta precedente (anche se terminata con
timeout), non dall'inizio, e funziona anche per le scritture e le successive
letture di conferma. Non vengono inviati comandi di scrittura aggiuntivi.

La diagnostica registra per ogni slave il numero di errori di lettura,
indicando indirizzo e tipo di registro. I warning compaiono solo al
primo errore, poi ai conteggi 5, 10, 25, 50 e ai multipli di 100 per
non sovraccaricare il registro eventi. Gli altri sono nel log debug.

**Nota:** un intervallo di 150 ms non garantisce di eliminare risposte
tardive, timeout fisici o eventuali altre connessioni TCP allo stesso
convertitore. Non modifica il driver non Legacy e non risolve il diverso
ordine dei friendly name nella dashboard.

## Card con friendly name storici — 0.5.14

Il file [`docs/legacy-09-entities.yaml`](docs/legacy-09-entities.yaml)
contiene una card Entità completa con i nomi del vecchio YAML:
`Temperatura Ariabox 09`, `Pressione Ariabox 09`, `Ventola 1 Ariabox 09`,
`Consumo Ventola 1 Ariabox 09`, ecc. Incollarlo nell'editor YAML della
card o usare singolarmente le righe `name:` nella dashboard esistente.
**Non occorre riavviare** per la sola modifica Lovelace, ma il riavvio
è necessario per caricare il driver aggiornato.

Home Assistant 2026.11 genera di default le etichette delle card combinando
i nomi di dispositivo ed entità: il driver non può imporre l'ordine inverso
alle card standard senza personalizzarne la configurazione. Il file di esempio
**non cambia** `entity_id`, `unique_id`, nomi scelti dall'utente, entità
del registro o statistiche Recorder.

## Compatibilità YAML extra_modbus — 0.5.15

Per i sensori `extra_modbus` il driver accetta sia `id` sia
`unique_id` come nome del campo identificativo, e sia `register` sia
`input_type` per scegliere `holding` oppure `input`.
Il supporto degli alias vale anche per sensori binari e switch, rispettando
i relativi tipi di registro consentiti. Se si specificano entrambe le forme
con valori diversi, la configurazione viene rifiutata esplicitamente.

**Attenzione:** `unique_id` è un alias YAML di `id`, NON imposta
direttamente il `unique_id` dell'integrazione Home Assistant standard
`modbus`. Gli identificativi interni del nostro driver rimangono
`extra_<host>_<port>_<tipo>_<id>`; non viene effettuata alcuna migrazione
automatica di `entity_id`, nomi personalizzati o statistiche Recorder.

Configurazione di esempio che usa gli alias:

```yaml
ariabox:
  extra_modbus:
    - name: Quadro produzione
      host: 192.168.1.59
      port: 8899
      slave: 3
      scan_interval: 30
      sensors:
        - name: Consumo istantaneo Ariabox
          unique_id: consumoariabox
          unit_of_measurement: W
          device_class: power
          slave: 3
          address: 50536
          data_type: int32
          input_type: holding
          scale: 10
          precision: 2
        - name: Consumo Ariabox
          unique_id: energyariabox
          unit_of_measurement: Wh
          slave: 3
          address: 50780
          scale: 1000
          data_type: int32
          input_type: holding
          device_class: energy
          state_class: total_increasing
```

I fattori di scala sono mantenuti come nell'esempio originale dell'utente;
verificare le unità fisiche sul contatore prima di usare i risultati.
La modifica riguarda solo la validazione della configurazione YAML e
non cambia le letture, le scritture, la gestione RS485 o i driver Legacy.

## extra_modbus: pausa TCP/RS485 e diagnostica — 0.5.16

La lettura generica `extra_modbus` ora applica tra richieste consecutive
una pausa configurabile `request_gap_ms` in millisecondi (default `150`,
ammessi `0`–`1000`). È una pausa dal completamento della richiesta precedente,
anche se ha generato un timeout; la prima richiesta non viene ritardata.
La comunicazione Modbus TCP, lo slave, i registri e i fattori di scala
rimangono invariati. In caso di timeout, il driver non invia automaticamente
scritture supplementari e non interpreta manualmente le risposte ritardate.

Esempio per il gateway `192.168.1.59:8899`, da aggiungere a livello
di gateway dentro `extra_modbus:` (non nei singoli sensori):

```yaml
      request_gap_ms: 150
```

Per ogni slave il registro di Home Assistant riporta il conteggio degli
errori **consecutivi**, il tipo registro, l'indirizzo e lo stato della
connessione TCP. Gli avvisi vengono diradati, e una lettura riuscita
registra il recupero e azzera il contatore dello slave. Una connessione
TCP attiva non garantisce che l'unità RS485 stia rispondendo.

Quando una connessione TCP è assente, il driver la riconnette
attraverso il client PyModbus esistente, evitando di aprire connessioni
aggiuntive o di interrompere gli altri utenti dello stesso gateway.
La stessa connessione e il lock continuano ad essere condivisi con
altre istanze Ariabox sullo stesso host:porta.

**Nota:** la pausa può ridurre i timeout di convertitori lenti, ma non
garantisce il recupero di dispositivi assenti o di altri problemi
fisici/seriali. Rimangono invariati `unique_id`, `entity_id`,
statistiche Recorder, nomi, scale, mapping e il driver Legacy.

## Connessione Modbus — obbligatoria da 0.5.18

I climatizzatori Ariabox attuali e Legacy utilizzano esclusivamente il
**gestore condiviso Modbus ufficiale** di Home Assistant 2026.9+ tramite
`async_get_unit`. Non occorre più selezionare `shared_connection`:
è attivo per tutte le configurazioni, comprese quelle che in passato
avevano `shared_connection: false`.

I registri, gli `entity_id`, gli `unique_id`, la compatibilità della
card e dello scheduler, le unità di misura e lo storico non vengono
modificati. La conferma dei comandi Legacy resta a 10 s; si continua
a usare FC16 per la scrittura climate. Home Assistant gestisce
connessione, riconnessione, coda delle richieste e il tempo tra messaggi
Legacy mediante `rs485_gap_ms`.

**Rimozione di extra_modbus**: il supporto per `ariabox: extra_modbus:`
è stato ritirato. Prima di aggiornare, fare backup e rimuovere questa
sezione da `configuration.yaml`, poi verificare e rimuovere
manualmente le relative vecchie voci `Quadro produzione` e gli altri
gateway `extra` dall'integrazione Ariabox. Il driver non cancella
automaticamente entità, `entity_id` o statistiche recorder; le vecchie
config entry `extra` rimaste generano un avviso di configurazione.

Per i sensori generici, usare le integrazioni ufficiali Modbus e le
relative piattaforme, con attenzione agli identificativi e allo
storico: non c'è una migrazione automatica.


## Installazione
Aggiungere https://github.com/czaganelli/ha-ariabox come repository personalizzato di tipo Integrazione nel gestore delle integrazioni personalizzate (HACS/Marketplace, secondo la versione installata). Installare, riavviare Home Assistant e aggiungere Ariabox Modbus da Impostazioni > Dispositivi e servizi.

## Configurazione
Creare una voce per ogni macchina. Impostare nome, IP, porta (tipicamente 8899), slave, intervallo, modello e periferiche presenti. Per macchine sullo stesso gateway usare indirizzi slave distinti. Timeout e retries della prima connessione sono condivisi; le letture sono serializzate per ciclo.

Per modificare una macchina usare Riconfigura. Prima della migrazione Legacy effettuare un backup, disattivare il vecchio YAML sul gateway e verificare gli ID delle entità e le automazioni. Non cancellare indiscriminatamente le config entry esistenti.

## Logo automatico per tema

Su Home Assistant **2026.3 o successivo** i file locali `brand/icon.png`, `brand/logo.png`, `brand/dark_icon.png` e `brand/dark_logo.png` vengono selezionati automaticamente dal frontend secondo il tema. Le versioni normali sono **nere su sfondo trasparente** per il tema chiaro; le versioni `dark_` sono **bianche su sfondo trasparente** per il tema scuro. Il logo originale è conservato come `brand/source-logo.png` e si rigenera con `python scripts/build_brand.py` (Pillow). Non serve impostare automazioni né selezionare un tema nella configurazione Modbus.

**Distribuzione:** i PNG chiaro/scuro sono stati inclusi dalla release **0.5.6**; i tag precedenti non vengono modificati.

## Ecosistema
- [Ariabox Card](https://github.com/czaganelli/ha-ariabox-card): controllo e diagnostica Lovelace.
- [Smart Scheduler](https://github.com/czaganelli/ha-ariabox-smart-scheduler): gestione coordinata per reparto.

## Limiti e collaudo
Le funzionalità pubblicate sono state provate dall'utente su più impianti Home Assistant reali. Verificare registri, reset e compatibilità dashboard prima dell'uso operativo. Il logo automatico chiaro/scuro è incluso nella 0.5.6. Non sostituisce le protezioni hardware.

[Storico delle modifiche](CHANGELOG.md).

## Collaudo continuo
Le nuove funzionalità vengono provate dall'utente su più impianti Home Assistant. Le anomalie riscontrate vengono segnalate per la correzione nelle versioni successive. Il collaudo non implica l'assenza di difetti o la compatibilità universale.

## Obiettivo del progetto
Sviluppare una soluzione riutilizzabile su impianti differenti, evitando configurazioni specifiche di un singolo sito. Privilegiare entità standard Home Assistant, parametri configurabili, compatibilità retroattiva e diagnostica. L'estensione a nuovi modelli e profili generici è un obiettivo di sviluppo, non una garanzia di compatibilità con qualsiasi dispositivo.
