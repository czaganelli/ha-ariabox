"""DDMP 10/10 M6A2 DA5+FL. Nicotra Gebhardt, DDMP ed. 3 rev. 2, §§17.3.1, 18.2.

The DDMP handles its own restart. A general Modbus reset can also restart
a blocked motor, so no alarm observation may initiate a write.
"""
from datetime import datetime, timezone

MAX_EVENTS = 20
# Alarm words are an ordered pair, not independent bit fields.
DDMP_CODES = {
    (1, 0): ("Guasto della memoria", "blocco"),
    (2, 0): ("Cortocircuito", "blocco"),
    (3, 0): ("Motore fuori sincronismo", "verifica"),
    (4, 1): ("Alimentazione fuori tolleranza a motore fermo", "automatico"),
    (4, 32): ("Tensione del bus DC troppo alta", "automatico"),
    (4, 33): ("Tensione del bus DC troppo bassa", "automatico"),
    (4, 34): ("Relè di ingresso rimasto aperto", "automatico"),
    (4, 49): ("Fase U del motore assente", "blocco"),
    (4, 50): ("Fase V del motore assente", "blocco"),
    (4, 51): ("Fase W del motore assente", "blocco"),
    (4, 52): ("Corrente eccessiva alla partenza", "automatico"),
    (4, 113): ("Temperatura eccessiva", "automatico"),
    (4, 255): ("Comunicazione persa secondo il driver della ventola", "blocco"),
}


def utc_now():
    return datetime.now(timezone.utc)


def describe(pair):
    if None in pair:
        return "Lettura allarme incompleta", "incompleto"
    if pair == (0, 0):
        return "Nessun allarme", "normale"
    return DDMP_CODES.get(pair, ("Codice DDMP non riconosciuto", "sconosciuto"))


class FanJournal:
    def __init__(self):
        self.events = []
        self.dirty = False

    def load(self, rows):
        if isinstance(rows, list):
            self.events = [dict(r) for r in rows if isinstance(r, dict)
                           and all(key in r for key in ('slave','ventola','inizio','reg10','reg17'))][-MAX_EVENTS:]
            for r in self.events:
                r['descrizione'], r['gestione'] = describe((r['reg10'],r['reg17']))
                # Reconfirm open alarms on the first new poll after HA restarts.
                # A stable notification ID replaces a prior notice on reload.
                if not r.get('fine'):
                    r.pop('notifica', None)

    def active(self, slave):
        return next((r for r in reversed(self.events)
                     if r['slave'] == slave and not r.get('fine')), None)

    def update(self, event, **changes):
        if any(event.get(k) != v for k,v in changes.items()):
            event.update(changes)
            self.dirty = True

    def observe(self, fan, slave, pair, now):
        """Use a fresh poll only. Missing data can never close an episode."""
        event = self.active(slave)
        if None in pair:
            if event is not None:
                if not event.get('notifica'):
                    return 'incerto'
                return None
            if not any(pair):
                return None
        if pair == (0,0):
            if event:
                self.update(event, fine=now.isoformat(), esito='rientrato')
                return 'chiuso'
            return None
        label, action = describe(pair)
        if event is not None:
            previous = (event['reg10'],event['reg17'])
            if None in previous and all(a is None or a==b for a,b in zip(previous,pair)):
                self.update(event, reg10=pair[0], reg17=pair[1], descrizione=label, gestione=action)
                if action in ('blocco','sconosciuto'):
                    return action
                return None
            if previous == pair:
                if event.get('reset') and (now-datetime.fromisoformat(event['reset'])).total_seconds()<10:
                    return None
                if event.get('notifica') in (None, 'incerto'):
                    if not event.get('reset') and action in ('blocco', 'sconosciuto'):
                        return action
                    return 'persistente'
                return None
            self.update(event, fine=now.isoformat(), esito='cambiato')
        new_event = dict(ventola=fan, slave=slave, reg10=pair[0], reg17=pair[1],
                         inizio=now.isoformat(), descrizione=label, gestione=action)
        self.events.append(new_event)
        if len(self.events)>MAX_EVENTS:
            oldest = next((r for r in self.events if r.get('fine')), self.events[0])
            self.events.remove(oldest)
        self.dirty = True
        if action in ('blocco','sconosciuto'):
            return action
        if event and event.get('reset'):
            return 'cambio_reset'
        return 'cambiato' if event else None
