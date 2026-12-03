"""Invio dell'email di avviso quando qualcuno compila il modulo Contatti.

Su Railway i piani Free, Trial e Hobby bloccano la posta via SMTP: per questo il metodo principale è un servizio
di invio con interfaccia web (HTTPS), qui Resend. L'SMTP resta disponibile solo come alternativa (piano Pro).
"""
import json
import logging
import re
import smtplib
import urllib.error
import urllib.request
from email.message import EmailMessage

from config import Config

log = logging.getLogger("daliamae.mail")
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def is_configured():
    return bool(Config.MAIL_TO and (Config.RESEND_API_KEY or Config.SMTP_HOST))


def _recipients():
    return [a.strip() for a in Config.MAIL_TO.split(",") if a.strip()]


def _send_resend(subject, body, reply_to, to=None):
    to = to or _recipients()
    payload = {"from": Config.MAIL_FROM, "to": to, "subject": subject, "text": body}
    if reply_to:
        payload["reply_to"] = reply_to
    req = urllib.request.Request(
        "https://api.resend.com/emails", data=json.dumps(payload).encode("utf-8"), method="POST",
        headers={"Authorization": "Bearer " + Config.RESEND_API_KEY, "Content-Type": "application/json",
                 "User-Agent": "daliamae-site/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            if 200 <= r.status < 300:
                log.info("Email inviata con Resend a %s", ", ".join(to))
                return True, "Email inviata a %s." % ", ".join(to)
            return False, "Resend ha risposto con il codice %s." % r.status
    except urllib.error.HTTPError as e:
        detail = e.read()[:300].decode("utf-8", "replace")
        log.error("Resend ha rifiutato l'email (%s): %s", e.code, detail)
        return False, "Resend ha rifiutato l'email (codice %s): %s" % (e.code, detail)
    except Exception as e:
        log.exception("Invio con Resend non riuscito")
        return False, "Il sito non è riuscito a contattare Resend: %s" % e


def _send_smtp(subject, body, reply_to, to=None):
    to = to or _recipients()
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = Config.SMTP_USER or _recipients()[0]
        msg["To"] = ", ".join(to)
        if reply_to:
            msg["Reply-To"] = reply_to
        msg.set_content(body)
        with smtplib.SMTP(Config.SMTP_HOST, Config.SMTP_PORT, timeout=10) as s:
            s.starttls()
            if Config.SMTP_USER:
                s.login(Config.SMTP_USER, Config.SMTP_PASSWORD)
            s.send_message(msg)
        log.info("Email inviata via SMTP a %s", ", ".join(to))
        return True, "Email inviata a %s." % ", ".join(to)
    except Exception as e:
        log.exception("Invio SMTP non riuscito")
        return False, "Invio SMTP non riuscito: %s" % e


def status():
    """Descrizione leggibile della configurazione (senza mostrare la chiave)."""
    missing = [n for n, v in (("MAIL_TO", Config.MAIL_TO), ("RESEND_API_KEY", Config.RESEND_API_KEY or Config.SMTP_HOST)) if not v]
    if missing:
        return False, "Email di avviso NON configurata: mancano le variabili " + ", ".join(missing) + "."
    method = "Resend" if Config.RESEND_API_KEY else "SMTP"
    return True, "Email di avviso configurata con %s: mittente %s, destinatari %s." % (
        method, Config.MAIL_FROM if Config.RESEND_API_KEY else (Config.SMTP_USER or "-"), ", ".join(_recipients()))


def _send(subject, body, reply_to=None, to=None):
    """`to` vuoto = l'email va a Dalia (MAIL_TO); altrimenti alla persona indicata."""
    if not is_configured():
        return False, status()[1]
    if Config.RESEND_API_KEY:
        return _send_resend(subject, body, reply_to, to)
    return _send_smtp(subject, body, reply_to, to)


def send_test_email():
    """Email di prova dal pannello: ritorna (riuscito, spiegazione)."""
    return _send("Prova email dal sito Daliamae",
                 "Questa è un'email di prova inviata dal pannello di controllo del sito Daliamae.\n"
                 "Se la leggi, gli avvisi del modulo Contatti funzionano.")


def send_lead_email(lead):
    """Spedisce a Dalia i dati di una nuova richiesta. Ritorna (riuscito, spiegazione)."""
    subject = "Nuova richiesta dal sito: %s" % lead.name
    body = "Nome: %s\nRecapito: %s\nInteresse: %s\n\nMessaggio:\n%s\n\n— Richiesta ricevuta dal sito Daliamae." % (
        lead.name, lead.contact, lead.interest or "-", lead.message or "(nessun messaggio)")
    reply_to = lead.contact if _EMAIL.match(lead.contact or "") else None
    return _send(subject, body, reply_to)


def send_subscriber_email(email, source, mailchimp_status):
    """Avvisa Dalia di una nuova iscrizione alla newsletter. Ritorna (riuscito, spiegazione)."""
    subject = "Nuova iscrizione alla newsletter: %s" % email
    body = "Email: %s\nPagina da cui si è iscritto: %s\nStato Mailchimp: %s\n\n— Iscrizione ricevuta dal sito Daliamae." % (
        email, source or "-", mailchimp_status or "-")
    return _send(subject, body, email)


# ---------------------------------------------------------------- prenotazioni del colloquio gratuito
def _quando(b):
    import booking
    return "%s alle %s" % (booking.giorno_lungo(b.day), b.time)


def send_booking_emails(b, cancel_url, riepilogo=""):
    """Nuova prenotazione: avviso a Dalia e conferma alla persona."""
    quando = _quando(b)
    to_dalia = ("Nuovo appuntamento: %s\n\nQuando: %s (ora italiana)\nCosa: %s, online, 30 minuti\n\n"
                "Nome: %s\nEmail: %s\nTelefono: %s\n\nMessaggio:\n%s\n\n"
                "Ricordati di mandarle il link per la videochiamata prima dell'incontro.\n"
                "Lo trovi anche nell'agenda del pannello.\n\n— Prenotazione ricevuta dal sito Daliamae.") % (
        b.name, quando, b.service, b.name, b.email, b.phone or "-", b.message or "(nessun messaggio)") + riepilogo
    _send("Nuovo appuntamento: %s, %s" % (b.name, quando), to_dalia, reply_to=b.email)
    to_client = ("Ciao %s,\n\nil tuo colloquio conoscitivo gratuito con Dalia è fissato per %s (ora italiana).\n\n"
                 "Dura circa 30 minuti e si svolge online, in videochiamata: prima dell'incontro riceverai il link "
                 "per collegarti.\n\nSe non puoi più esserci, puoi annullare da qui:\n%s\n\n"
                 "Per qualsiasi cosa rispondi pure a questa email.\n\nA presto,\nDalia – Daliamae") % (
        b.name, quando, cancel_url)
    reply = _recipients()[0] if _recipients() else None
    return _send("Il tuo colloquio con Daliamae: %s" % quando, to_client, reply_to=reply, to=[b.email])


def send_booking_cancelled(b, by_client, riepilogo=""):
    """Appuntamento annullato: se l'ha annullato la persona avvisa Dalia, se l'ha annullato Dalia avvisa la persona."""
    quando = _quando(b)
    if by_client:
        body = "%s ha annullato il colloquio di %s.\nEmail: %s\nTelefono: %s\n\nL'orario è di nuovo libero sul sito." % (
            b.name, quando, b.email, b.phone or "-") + riepilogo
        return _send("Appuntamento annullato: %s, %s" % (b.name, quando), body, reply_to=b.email)
    body = ("Ciao %s,\n\nil colloquio di %s purtroppo è stato annullato. Puoi sceglierne un altro dalla pagina Prenota "
            "del sito, oppure rispondere a questa email per trovare insieme un orario.\n\nUn abbraccio,\nDalia – Daliamae") % (
        b.name, quando)
    reply = _recipients()[0] if _recipients() else None
    return _send("Il tuo colloquio con Daliamae è stato annullato", body, reply_to=reply, to=[b.email])
