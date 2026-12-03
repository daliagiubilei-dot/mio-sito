"""Prenotazioni del colloquio conoscitivo gratuito (online, 30 minuti).

Qui ci sono solo le regole del calendario (giorni, fasce orarie, preavviso): niente database, così si possono
cambiare gli orari in un punto solo. Per cambiare gli orari modifica ORARI qui sotto.
"""
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Rome")

SERVIZIO = "Colloquio conoscitivo gratuito"
DURATA_MIN = 30                 # durata di ogni colloquio e distanza tra un orario e il successivo
GIORNI_AVANTI = 21              # quanti giorni in avanti si può prenotare
PREAVVISO_ORE = 2               # non si prenota un orario che inizia tra meno di 2 ore

# Fasce orarie per giorno della settimana (0 = lunedì … 6 = domenica). Ogni fascia: (inizio, fine).
_MATTINA = ("09:00", "12:00")
_SERA = ("21:00", "23:00")
ORARI = {
    0: [_MATTINA, _SERA],                     # lunedì
    1: [_MATTINA, _SERA],                     # martedì
    2: [_MATTINA],                            # mercoledì: la sera c'è teatro
    3: [_MATTINA, _SERA],                     # giovedì
    4: [_MATTINA, _SERA],                     # venerdì
    5: [_MATTINA, ("19:00", "23:00")],        # sabato: mattina dalle 9 (niente 8-9)
    6: [("20:00", "23:00")],                  # domenica: solo la sera
}

GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
GIORNI_BREVI = ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"]
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
        "settembre", "ottobre", "novembre", "dicembre"]
MESI_BREVI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]


def now_local():
    return datetime.now(TZ)


def today_local():
    return now_local().date()


def _t(hhmm):
    h, m = hhmm.split(":")
    return time(int(h), int(m))


def fasce(day):
    """[(etichetta, inizio, fine, [orari "HH:MM"])] per quel giorno, secondo ORARI."""
    out = []
    for start, end in ORARI.get(day.weekday(), []):
        cur = datetime.combine(day, _t(start))
        stop = datetime.combine(day, _t(end))
        times = []
        while cur + timedelta(minutes=DURATA_MIN) <= stop:
            times.append(cur.strftime("%H:%M"))
            cur += timedelta(minutes=DURATA_MIN)
        label = "Mattina" if _t(start) < time(14, 0) else "Sera"
        out.append((label, start, end, times))
    return out


def tutti_gli_orari(day):
    return [t for _, _, _, ts in fasce(day) for t in ts]


def troppo_presto(day, hhmm, now=None):
    """True se l'orario è già passato o inizia tra meno di PREAVVISO_ORE."""
    now = now or now_local()
    start = datetime.combine(day, _t(hhmm), tzinfo=TZ)
    return start < now + timedelta(hours=PREAVVISO_ORE)


def orari_liberi(day, presi, now=None):
    """Fasce del giorno con i soli orari ancora prenotabili. `presi` = insieme di "HH:MM" già prenotati."""
    out = []
    for label, start, end, ts in fasce(day):
        free = [t for t in ts if t not in presi and not troppo_presto(day, t, now)]
        if free:
            out.append((label, start, end, free))
    return out


def giorni_prenotabili(start=None):
    """I giorni da oggi in avanti che hanno almeno una fascia oraria."""
    start = start or today_local()
    return [start + timedelta(days=i) for i in range(GIORNI_AVANTI + 1) if ORARI.get((start + timedelta(days=i)).weekday())]


def parse_day(value):
    try:
        return date.fromisoformat(value or "")
    except ValueError:
        return None


def giorno_lungo(d):
    return "%s %d %s" % (GIORNI[d.weekday()], d.day, MESI[d.month - 1])


def giorno_breve(d):
    return GIORNI_BREVI[d.weekday()], d.day, MESI_BREVI[d.month - 1]
