"""Pannello di controllo (/admin): SEO delle pagine, frasi chiave AEO, blog, video, eventi, richieste."""
import csv
import hmac
import io
import re
import secrets
import unicodedata
from datetime import date, datetime
from functools import wraps

from flask import (Blueprint, Response, abort, flash, redirect, render_template, request, session, url_for)

from config import Config
from models import AeoPhrase, BlockedDay, Booking, Event, Lead, PageSEO, Post, Setting, Subscriber, Video, VideoSeries, db
import seo

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

# ----------------------------------------------------------------------------- definizione dei moduli
F = lambda name, label, kind="text", **kw: dict(name=name, label=label, kind=kind, **kw)

GROUP_CHOICES = [("", "(nessuna scheda)"), ("op", "L'operatrice"), ("pr", "Le pratiche"), ("cf", "Come funziona")]

ENTITIES = {
    "blog": dict(
        model=Post, title="Articoli del blog", one="articolo", order=lambda: [Post.published_at.desc(), Post.id.desc()],
        cols=[("title", "Titolo"), ("published_at", "Data"), ("published", "Pubblicato")],
        fields=[
            F("title", "Titolo (H1)", required=True, maxlength=250),
            F("slug", "Indirizzo (URL)", help="Lascialo vuoto: lo creo dal titolo. Diventa /blog/…", maxlength=160),
            F("category", "Categoria", maxlength=80),
            F("published_at", "Data di pubblicazione", "date"),
            F("reading_min", "Minuti di lettura", "int"),
            F("excerpt", "Riassunto per l'elenco", "textarea", required=True, rows=3, help="2–3 frasi."),
            F("lead", "Frase di apertura sotto il titolo", "textarea", rows=2),
            F("body_html", "Testo dell'articolo", "html", rows=24,
              help="HTML semplice: <h2> per le sezioni, <p> per i paragrafi, <ol>/<li> per gli elenchi, <blockquote> per le citazioni. "
                   "Metti la risposta diretta alla domanda principale nel primo paragrafo (AEO)."),
            F("cover", "Immagine di copertina", help="Percorso di un file in static/ (es. img/metempsicosi.svg) oppure https://…", maxlength=300),
            F("cover_alt", "Descrizione dell'immagine (alt)", maxlength=300, help="Descrivi cosa si vede, con parole chiave naturali."),
            F("cover_caption", "Didascalia", "textarea", rows=2),
            F("meta_title", "Title per Google", maxlength=200, counter=60, help="Circa 50–60 caratteri, con la parola chiave principale."),
            F("meta_description", "Meta description", "textarea", rows=2, counter=155, help="Circa 120–155 caratteri."),
            F("keywords", "Parole chiave dell'articolo", help="Separate da virgola.", maxlength=500),
            F("published", "Pubblicato", "bool"),
            F("is_sample", "Mostra l'etichetta «Articolo di esempio»", "bool"),
        ]),
    "serie": dict(
        model=VideoSeries, title="Serie di video", one="serie", order=lambda: [VideoSeries.sort, VideoSeries.id],
        cols=[("title", "Serie"), ("video_count", "Video"), ("cover_state", "Copertina"), ("published", "Pubblicata")],
        intro="Le serie compaiono come riquadri nella prima schermata di «Video Social». Una serie senza video non si vede. "
              "I video senza serie finiscono nella serie con indirizzo «vari».",
        fields=[
            F("title", "Titolo della serie", required=True, maxlength=200),
            F("slug", "Indirizzo (URL)", help="Lascialo vuoto: lo creo dal titolo. Diventa /video-social/…", maxlength=160),
            F("description", "Descrizione breve", "textarea", rows=2, help="Una o due frasi: compare nella pagina della serie e su Google."),
            F("cover_upload", "Copertina", "image",
              help="Carica la tua copertina (JPG o PNG, anche dal telefono). Formato consigliato verticale come le storie (9:16), ad esempio 1080×1920."),
            F("sort", "Posizione (numero più basso = prima)", "int"),
            F("published", "Pubblicata", "bool"),
        ]),
    "video": dict(
        model=Video, title="Video social", one="video", order=lambda: [Video.sort, Video.id],
        cols=[("title", "Titolo"), ("series_name", "Serie"), ("sort", "Posizione"), ("published", "Pubblicato")],
        fields=[
            F("title", "Titolo", required=True, maxlength=250),
            F("series_id", "Serie", "fk", choices=lambda: [("", "(nessuna: va in «Vari»)")] +
              [(str(x.id), x.title) for x in VideoSeries.query.order_by(VideoSeries.sort, VideoSeries.id).all()]),
            F("description", "Descrizione (testo letto da Google e dalle AI)", "textarea", rows=3),
            F("file", "File video", required=True, help="Percorso in static/ (es. video/stai-respirando.mp4) oppure link https:// diretto a un .mp4.", maxlength=300),
            F("poster", "Immagine di copertina", help="Es. video/stai-respirando.jpg", maxlength=300),
            F("upload_date", "Data di caricamento", "date"),
            F("sort", "Posizione nella serie (numero più basso = prima)", "int"),
            F("published", "Pubblicato", "bool"),
        ]),
    "eventi": dict(
        model=Event, title="Eventi", one="evento", order=lambda: [Event.starts_at.desc()],
        cols=[("title", "Titolo"), ("starts_at", "Data e ora"), ("published", "Pubblicato")],
        fields=[
            F("title", "Titolo", required=True, maxlength=250),
            F("starts_at", "Data e ora", "datetime", required=True),
            F("place", "Luogo", maxlength=250, help="Lascia vuoto se è online."),
            F("online", "Evento online", "bool"),
            F("seats", "Posti disponibili", "int"),
            F("description", "Descrizione", "textarea", rows=4),
            F("published", "Pubblicato", "bool"),
        ]),
    "aeo": dict(
        model=AeoPhrase, title="Frasi chiave AEO", one="frase chiave", order=lambda: [AeoPhrase.sort, AeoPhrase.id],
        cols=[("question", "Domanda"), ("words", "Parole"), ("pages_txt", "Pagine"), ("published", "Pubblicata")],
        fields=[
            F("question", "Domanda (come la scriverebbe una persona)", required=True, maxlength=300,
              help="Es. «Che cos'è l'oroscopo evolutivo?»"),
            F("answer", "Risposta diretta", "textarea", required=True, rows=6, words=True,
              help="Prima frase = risposta completa e citabile. In tutto 40–60 parole, tono semplice, senza promesse sanitarie."),
            F("group", "Scheda nella pagina Domande frequenti", "select", choices=GROUP_CHOICES),
            F("page_slugs", "Dove compare", "pages", help="Scegli le pagine che mostrano la domanda. Il markup FAQ per Google segue ciò che è visibile."),
            F("sort", "Posizione (numero più basso = prima)", "int"),
            F("published", "Pubblicata", "bool"),
        ]),
    "pagine": dict(
        model=PageSEO, title="SEO delle pagine", one="pagina", order=lambda: [PageSEO.id], no_create=True, no_delete=True,
        cols=[("label", "Pagina"), ("title", "Title"), ("seo_status", "Stato")],
        fields=[
            F("title", "Title (titolo che appare su Google)", maxlength=200, counter=60,
              help="Circa 50–60 caratteri. Parola chiave principale all'inizio, nome del brand alla fine."),
            F("meta_description", "Meta description", "textarea", rows=3, counter=155,
              help="Circa 120–155 caratteri: promessa chiara + parola chiave + invito all'azione."),
            F("keywords", "Parole chiave della pagina", help="Separate da virgola; 3–6 bastano.", maxlength=500),
        ]),
}

IDEAS = [
    "Che cosa sono i Nodi Lunari nell'astrologia evolutiva?",
    "Come si legge un tema natale?",
    "Come si fa una meditazione guidata a casa?",
    "Qual è la differenza tra meditazione guidata e mindfulness?",
    "Come funziona una meditazione di gruppo e cosa serve portare?",
    "Come si svolge una seduta di massaggio psicosomatico?",
    "Quanto dura un percorso di crescita personale?",
    "Cosa significa archetipo in astrologia?",
    "Come scegliere un'operatrice olistica?",
    "L'oroscopo evolutivo si può fare online?",
]


# ----------------------------------------------------------------------------- utilità
def slugify(text):
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:140] or "articolo"


def all_page_slugs():
    return [(p.slug, p.label) for p in PageSEO.query.order_by(PageSEO.id).all()]


def parse_value(f, form):
    k, name = f["kind"], f["name"]
    if k == "bool":
        return form.get(name) == "1"
    if k == "pages":
        return ",".join(form.getlist(name))
    raw = (form.get(name) or "").strip()
    if k == "fk":
        return int(raw) if raw.isdigit() else None
        return int(raw) if raw.lstrip("-").isdigit() else None
    if k == "date":
        return date.fromisoformat(raw) if raw else None
    if k == "datetime":
        return datetime.fromisoformat(raw) if raw else None
    return raw


def get_val(obj, f):
    if f["kind"] == "image":
        return ""
    v = getattr(obj, f["name"], None) if obj is not None else None
    if f["kind"] == "fk":
        return "" if v is None else str(v)
    if f["kind"] == "datetime" and v:
        return v.strftime("%Y-%m-%dT%H:%M")
    if f["kind"] == "date" and v:
        return v.isoformat()
    return "" if v is None else v


def seo_status(p):
    msgs = []
    t, d = len(p.title or ""), len(p.meta_description or "")
    if not t:
        msgs.append("manca il title")
    elif t > 65:
        msgs.append("title lungo")
    elif t < 30:
        msgs.append("title corto")
    if not d:
        msgs.append("manca la description")
    elif d > 160:
        msgs.append("description lunga")
    elif d < 70:
        msgs.append("description corta")
    if not (p.keywords or "").strip():
        msgs.append("senza parole chiave")
    return "ok" if not msgs else ", ".join(msgs)


def cell(obj, name):
    if name == "pages_txt":
        return ", ".join(obj.pages) or "—"
    if name == "seo_status":
        return seo_status(obj)
    if name == "cover_state":
        return "caricata" if obj.has_cover else "da caricare"
    v = getattr(obj, name, "")
    if isinstance(v, bool):
        return "sì" if v else "no"
    if isinstance(v, datetime):
        return v.strftime("%d/%m/%Y %H:%M")
    if isinstance(v, date):
        return v.strftime("%d/%m/%Y")
    return v if v is not None else ""


def keywords_list():
    row = Setting.query.filter_by(key="keywords").first()
    text = row.value if row and row.value else "\n".join(seo.CORE_KEYWORDS)
    return [k.strip() for k in text.splitlines() if k.strip()]


COVER_MAX_BYTES = 15 * 1024 * 1024


def read_cover(file):
    """Legge l'immagine caricata, la rimpicciolisce (al massimo 1080×1920 px) e la restituisce come (bytes, tipo).
    Solleva ValueError con un messaggio comprensibile se il file non va bene."""
    data = file.read(COVER_MAX_BYTES + 1)
    if len(data) > COVER_MAX_BYTES:
        raise ValueError("L'immagine è troppo grande (massimo 15 MB).")
    try:
        from PIL import Image, ImageOps
        im = Image.open(io.BytesIO(data))
        im = ImageOps.exif_transpose(im)
    except Exception:
        raise ValueError("Il file caricato non sembra un'immagine (usa JPG o PNG).")
    im.thumbnail((1080, 1920))
    out = io.BytesIO()
    if im.mode in ("RGBA", "LA", "P") and "transparency" in im.info or im.mode in ("RGBA", "LA"):
        im.save(out, "PNG", optimize=True)
        return out.getvalue(), "image/png"
    im.convert("RGB").save(out, "JPEG", quality=85, optimize=True, progressive=True)
    return out.getvalue(), "image/jpeg"


# ----------------------------------------------------------------------------- accesso
@admin_bp.before_request
def require_login():
    if request.endpoint in ("admin.login",):
        return None
    if not session.get("admin"):
        return redirect(url_for("admin.login"))
    return None


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    from app import too_many
    if not Config.ADMIN_PASSWORD:
        return render_template("admin/login.html", disabled=True, error=None)
    error = None
    if request.method == "POST":
        if too_many("login:" + (request.remote_addr or "?"), limit=8):
            error = "Troppi tentativi: riprova tra qualche minuto."
        else:
            u_ok = hmac.compare_digest(request.form.get("username", "").encode(), Config.ADMIN_USERNAME.encode())
            p_ok = hmac.compare_digest(request.form.get("password", "").encode(), Config.ADMIN_PASSWORD.encode())
            if u_ok and p_ok:
                session.clear()
                session["admin"] = True
                session["csrf"] = secrets.token_urlsafe(24)
                return redirect(url_for("admin.dashboard"))
            error = "Nome utente o password non corretti."
    return render_template("admin/login.html", disabled=False, error=error)


@admin_bp.route("/logout", methods=["POST"])
def logout():
    session.clear()
    return redirect(url_for("admin.login"))


# ----------------------------------------------------------------------------- cruscotto
def _upcoming_bookings():
    import booking
    return Booking.query.filter(Booking.day >= booking.today_local()).count()


@admin_bp.route("/")
def dashboard():
    pages = PageSEO.query.order_by(PageSEO.id).all()
    phrases = AeoPhrase.query.order_by(AeoPhrase.sort, AeoPhrase.id).all()
    live = [p for p in phrases if p.published]
    covered = set(s for p in live for s in p.pages)
    no_faq = [p for p in pages if p.slug not in covered and (p.slug.startswith("percorsi/") or p.slug in ("domande-frequenti", "la-visione"))]
    off_words = [p for p in live if not (30 <= p.words <= 75)]
    seo_issues = [(p, seo_status(p)) for p in pages if seo_status(p) != "ok"]
    # uso delle parole chiave nei testi del sito
    blob = " ".join([(p.title or "") + " " + (p.meta_description or "") for p in pages] +
                    [a.question + " " + a.answer for a in live] +
                    [(x.title or "") + " " + (x.excerpt or "") + " " + (x.body_html or "") for x in Post.query.filter_by(published=True).all()]).lower()
    usage = [(k, blob.count(k.lower())) for k in keywords_list()]
    stats = dict(
        leads=Lead.query.filter_by(handled=False).count(), bookings=_upcoming_bookings(), posts=Post.query.filter_by(published=True).count(),
        videos=Video.query.filter_by(published=True).count(), aeo=len(live), events=Event.query.filter_by(published=True).count())
    return render_template("admin/dashboard.html", stats=stats, seo_issues=seo_issues, no_faq=no_faq,
                           off_words=off_words, usage=usage, npages=len(pages))


# ----------------------------------------------------------------------------- parole chiave
@admin_bp.route("/parole-chiave", methods=["GET", "POST"])
def keywords():
    row = Setting.query.filter_by(key="keywords").first()
    if request.method == "POST":
        text = "\n".join(k.strip() for k in request.form.get("keywords", "").splitlines() if k.strip())
        if row is None:
            row = Setting(key="keywords", value=text)
            db.session.add(row)
        else:
            row.value = text
        db.session.commit()
        flash("Parole chiave salvate.", "ok")
        return redirect(url_for("admin.keywords"))
    return render_template("admin/keywords.html", text="\n".join(keywords_list()))


# ----------------------------------------------------------------------------- richieste dal modulo contatti
@admin_bp.route("/richieste")
def leads():
    import mailer
    rows = Lead.query.order_by(Lead.created_at.desc()).all()
    return render_template("admin/leads.html", rows=rows, mail_status=mailer.status())


@admin_bp.route("/richieste/email-prova", methods=["POST"])
def lead_test_email():
    import mailer
    ok, msg = mailer.send_test_email()
    flash(("Prova riuscita. " if ok else "Prova NON riuscita. ") + msg, "ok" if ok else "err")
    return redirect(url_for("admin.leads"))


@admin_bp.route("/richieste/<int:lid>/gestita", methods=["POST"])
def lead_toggle(lid):
    row = db.session.get(Lead, lid) or abort(404)
    row.handled = not row.handled
    db.session.commit()
    return redirect(url_for("admin.leads"))


@admin_bp.route("/richieste/<int:lid>/elimina", methods=["POST"])
def lead_delete(lid):
    row = db.session.get(Lead, lid) or abort(404)
    db.session.delete(row)
    db.session.commit()
    flash("Richiesta eliminata.", "ok")
    return redirect(url_for("admin.leads"))


# ----------------------------------------------------------------------------- agenda degli appuntamenti
@admin_bp.route("/agenda")
def agenda():
    import booking
    from datetime import timedelta
    today = booking.today_local()
    start = booking.parse_day(request.args.get("settimana")) or today
    start = start - timedelta(days=start.weekday())                # sempre dal lunedì
    days = [start + timedelta(days=i) for i in range(7)]
    rows = Booking.query.filter(Booking.day >= days[0], Booking.day <= days[-1]).order_by(Booking.day, Booking.time).all()
    blocked = {b.day for b in BlockedDay.query.filter(BlockedDay.day >= days[0], BlockedDay.day <= days[-1]).all()}
    cols = []
    for d in days:
        mine = [b for b in rows if b.day == d]
        bands = []
        for label, a, z, times in booking.fasce(d):
            items = [b for b in mine if b.time in times]
            bands.append(dict(label=label, start=a, end=z, bookings=items, free=len(times) - len(items)))
        cols.append(dict(day=d, title="%s %d %s" % booking.giorno_breve(d), bands=bands, blocked=d in blocked,
                         past=d < today, today=d == today, closed=not bands))
    upcoming = Booking.query.filter(Booking.day >= today).order_by(Booking.day, Booking.time).limit(1).first()
    week_label = "%d %s – %d %s %d" % (days[0].day, booking.MESI[days[0].month - 1], days[-1].day,
                                       booking.MESI[days[-1].month - 1], days[-1].year)
    return render_template("admin/agenda.html", cols=cols, week_label=week_label, n=len(rows),
                           free=sum(b["free"] for c in cols if not c["blocked"] and not c["past"] for b in c["bands"]),
                           upcoming=upcoming, upcoming_when=(booking.giorno_lungo(upcoming.day) + " alle " + upcoming.time) if upcoming else "",
                           prev=(days[0] - timedelta(days=7)).isoformat(), next=(days[0] + timedelta(days=7)).isoformat(),
                           this_week=today.isoformat(), week=days[0].isoformat())


@admin_bp.route("/agenda/giorno/<giorno>", methods=["POST"])
def agenda_block(giorno):
    import booking
    d = booking.parse_day(giorno) or abort(404)
    row = BlockedDay.query.filter_by(day=d).first()
    if row:
        db.session.delete(row)
        flash("%s è di nuovo prenotabile." % booking.giorno_lungo(d).capitalize(), "ok")
    else:
        db.session.add(BlockedDay(day=d))
        n = Booking.query.filter_by(day=d).count()
        flash("%s chiuso: dal sito non si può più prenotare.%s" % (booking.giorno_lungo(d).capitalize(),
              " Attenzione: ci sono già %d appuntamenti, restano validi finché non li annulli." % n if n else ""), "ok")
    db.session.commit()
    return redirect(url_for("admin.agenda", settimana=request.form.get("settimana") or d.isoformat()))


@admin_bp.route("/agenda/<int:bid>/annulla", methods=["POST"])
def agenda_cancel(bid):
    import threading
    from types import SimpleNamespace
    import mailer
    b = db.session.get(Booking, bid) or abort(404)
    copy = SimpleNamespace(day=b.day, time=b.time, name=b.name, email=b.email, phone=b.phone)
    week = request.form.get("settimana") or b.day.isoformat()
    db.session.delete(b)
    db.session.commit()
    if mailer.is_configured():
        threading.Thread(target=mailer.send_booking_cancelled, args=(copy, False), daemon=True).start()
        flash("Appuntamento di %s annullato: le ho mandato un'email per avvisarla." % copy.name, "ok")
    else:
        flash("Appuntamento di %s annullato. L'email non è configurata: avvisala tu." % copy.name, "ok")
    return redirect(url_for("admin.agenda", settimana=week))


# ----------------------------------------------------------------------------- iscritti alla newsletter
@admin_bp.route("/newsletter")
def subscribers():
    import newsletter
    rows = Subscriber.query.order_by(Subscriber.created_at.desc()).all()
    return render_template("admin/newsletter.html", rows=rows, ready=newsletter.mailchimp_ready())


@admin_bp.route("/newsletter.csv")
def subscribers_csv():
    rows = Subscriber.query.order_by(Subscriber.created_at).all()
    buf = io.StringIO()
    w = csv.writer(buf, delimiter=";")
    w.writerow(["email", "data iscrizione", "pagina", "consenso", "stato Mailchimp"])
    for r in rows:
        w.writerow([r.email, r.created_at.strftime("%d/%m/%Y %H:%M"), r.source, r.consent_version, r.mailchimp_status])
    return Response("\ufeff" + buf.getvalue(), mimetype="text/csv; charset=utf-8",
                    headers={"Content-Disposition": "attachment; filename=iscritti-newsletter.csv"})


@admin_bp.route("/newsletter/<int:sid>/elimina", methods=["POST"])
def subscriber_delete(sid):
    row = db.session.get(Subscriber, sid) or abort(404)
    db.session.delete(row)
    db.session.commit()
    flash("Iscritto eliminato dal sito. Se è presente su Mailchimp, toglilo anche da lì.", "ok")
    return redirect(url_for("admin.subscribers"))


# ----------------------------------------------------------------------------- elenco / modulo / elimina (generici)
def _ent(key):
    e = ENTITIES.get(key)
    if not e:
        abort(404)
    return e


@admin_bp.route("/<key>")
def listing(key):
    e = _ent(key)
    rows = e["model"].query.order_by(*e["order"]()).all()
    ideas = []
    if key == "aeo":
        have = {r.question.strip().lower() for r in rows}
        ideas = [i for i in IDEAS if i.lower() not in have]
    return render_template("admin/list.html", key=key, e=e, rows=rows, cell=cell, ideas=ideas)


@admin_bp.route("/<key>/nuovo", methods=["GET", "POST"])
def create(key):
    e = _ent(key)
    if e.get("no_create"):
        abort(404)
    return _form(key, e, None)


@admin_bp.route("/<key>/<int:oid>", methods=["GET", "POST"])
def edit(key, oid):
    e = _ent(key)
    obj = db.session.get(e["model"], oid) or abort(404)
    return _form(key, e, obj)


def _form(key, e, obj):
    fields = e["fields"]
    values = {}
    if request.method == "POST":
        errors = []
        parsed = {}
        cover = None
        for f in fields:
            if f["kind"] == "image":
                up = request.files.get(f["name"])
                if up and up.filename:
                    try:
                        cover = read_cover(up)
                    except ValueError as exc:
                        errors.append(str(exc))
                continue
            try:
                parsed[f["name"]] = parse_value(f, request.form)
            except ValueError:
                errors.append("Valore non valido in «%s»." % f["label"])
                continue
            if f.get("required") and parsed[f["name"]] in ("", None):
                errors.append("«%s» è obbligatorio." % f["label"])
        if not errors:
            new = obj is None
            if new:
                obj = e["model"]()
            for name, v in parsed.items():
                setattr(obj, name, v)
            if key == "serie":
                base = slugify(parsed.get("slug") or parsed["title"])
                slug, n = base, 2
                while True:
                    clash = VideoSeries.query.filter_by(slug=slug).first()
                    if clash is None or (not new and clash.id == obj.id):
                        break
                    slug, n = "%s-%d" % (base, n), n + 1
                obj.slug = slug
                if cover:
                    obj.cover_data, obj.cover_mime = cover
                    obj.updated_at = datetime.utcnow()
                elif request.form.get("cover_remove") == "1":
                    obj.cover_data, obj.cover_mime, obj.cover = None, "", ""
            if key == "blog":
                base = slugify(parsed.get("slug") or parsed["title"])
                slug, n = base, 2
                while True:
                    clash = Post.query.filter_by(slug=slug).first()
                    if clash is None or (not new and clash.id == obj.id):
                        break
                    slug, n = "%s-%d" % (base, n), n + 1
                obj.slug = slug
                if not obj.published_at:
                    obj.published_at = date.today()
            if new:
                db.session.add(obj)
            db.session.commit()
            flash("Salvato.", "ok")
            return redirect(url_for("admin.listing", key=key))
        for msg in errors:
            flash(msg, "err")
        values = {f["name"]: (request.form.getlist(f["name"]) if f["kind"] == "pages" else request.form.get(f["name"], "")) for f in fields}
        if key == "serie":
            flash("Se avevi scelto una copertina, selezionala di nuovo prima di salvare.", "err")
        values["__post"] = True
    else:
        for f in fields:
            values[f["name"]] = get_val(obj, f)
        if key == "aeo" and obj is None and request.args.get("q"):
            values["question"] = request.args["q"]
        if obj is None:
            for f in fields:
                if f["kind"] == "bool" and f["name"] == "published":
                    values["published"] = True
                if f["kind"] == "date" and not values.get(f["name"]):
                    values[f["name"]] = date.today().isoformat()
                if f["name"] == "sort" and values.get("sort", "") == "":
                    values["sort"] = 50
                if f["name"] == "reading_min":
                    values["reading_min"] = 5
    page_choices = all_page_slugs() if key == "aeo" else []
    selected = values.get("page_slugs", "")
    if isinstance(selected, str):
        selected = [s for s in selected.split(",") if s]
    fields = [dict(f, choices=f["choices"]()) if f["kind"] == "fk" else f for f in fields]
    return render_template("admin/form.html", key=key, e=e, obj=obj, values=values, fields=fields,
                           page_choices=page_choices, selected=selected)


@admin_bp.route("/<key>/<int:oid>/elimina", methods=["POST"])
def delete(key, oid):
    e = _ent(key)
    if e.get("no_delete"):
        abort(404)
    obj = db.session.get(e["model"], oid) or abort(404)
    db.session.delete(obj)
    db.session.commit()
    flash("Eliminato.", "ok")
    return redirect(url_for("admin.listing", key=key))
