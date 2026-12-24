"""Sito Daliamae – applicazione Flask.

Avvio in locale:   python app.py
Avvio su Railway:  gunicorn app:app   (vedi Procfile)
"""
import hmac
import json
import logging
import os
import secrets
import threading

import validators
import time
from collections import defaultdict
from datetime import date, datetime
from types import SimpleNamespace

from flask import (Flask, abort, flash, jsonify, make_response, redirect, render_template, request,
                   session, url_for)
from markupsafe import Markup
from werkzeug.middleware.proxy_fix import ProxyFix

import booking
import mailer
import newsletter
import seo
from config import Config, SITE
from content import ELEMENTS, POLARITIES, POLARITY, FAQ_GROUPS, INTERESTS, SERVICES, SIGN_DEEP, SIGN_MEDIA, SIGNS
from models import (AeoPhrase, BlockedDay, Booking, Event, Lead, Post, PageSEO, Setting, Subscriber, Video, VideoSeries, db, static_or_url,
                    upgrade_schema)
from seed_data import seed_if_empty

# Campagna di Natale: 50 € fino al 6 gennaio compreso, poi il prezzo sale a 80 €.
# Dal 7 la pagina si chiude da sola: il link Nexi incassa ancora 50 €, per i 80 € ne serve uno nuovo.
NATALE_FINO = date(2027, 1, 6)
NATALE_PAY_URL = "https://xpay.nexigroup.com/hpp/nexi/pbl/1921fe3b-0df8-4bef-98df-043fd070115b_934a6941"
NATALE_VERSIONI = {"digitale": "Oroscopo evolutivo digitale – 50 €"}


def natale_attivo():
    return date.today() <= NATALE_FINO


log = logging.getLogger("daliamae")
# I messaggi del sito (email inviate, errori) devono comparire nei log di Railway
_h = logging.StreamHandler()
_h.setFormatter(logging.Formatter("[%(asctime)s] [%(levelname)s] %(name)s: %(message)s"))
log.addHandler(_h)
log.setLevel(logging.INFO)
log.propagate = False

MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
        "settembre", "ottobre", "novembre", "dicembre"]

_hits = defaultdict(list)       # limitatore semplice per IP (moduli e login)


def too_many(key, limit=6, window=600):
    now = time.time()
    _hits[key] = [t for t in _hits[key] if now - t < window]
    if len(_hits[key]) >= limit:
        return True
    _hits[key].append(now)
    return False


def create_app():
    app = Flask(__name__)
    app.config.from_object(Config)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    db.init_app(app)

    from admin import admin_bp
    app.register_blueprint(admin_bp)

    with app.app_context():
        db.create_all()
        upgrade_schema()
        seed_if_empty()
        # Con gunicorn --preload questo codice gira prima di creare i processi: chiudiamo le connessioni al database
        # aperte qui, così ogni processo apre le sue (connessioni SSL condivise causano "bad record mac").
        db.engine.dispose()
    log.info(mailer.status()[1])

    # ------------------------------------------------------------------ utilità per i template
    @app.template_filter("tojson_ld")
    def tojson_ld(value):
        return Markup(json.dumps(value, ensure_ascii=False).replace("<", "\\u003c"))

    @app.template_filter("it_month")
    def it_month(d):
        return "%s %d" % (MESI[d.month - 1].capitalize(), d.year) if d else ""

    @app.template_filter("it_date")
    def it_date(d):
        return "%d %s %d" % (d.day, MESI[d.month - 1], d.year) if d else ""

    @app.template_filter("it_datetime")
    def it_datetime(d):
        return "%d %s %d, ore %02d:%02d" % (d.day, MESI[d.month - 1], d.year, d.hour, d.minute) if d else ""

    def csrf_token():
        if "csrf" not in session:
            session["csrf"] = secrets.token_urlsafe(24)
        return session["csrf"]

    def faqs_for(slug):
        rows = AeoPhrase.query.filter_by(published=True).order_by(AeoPhrase.sort, AeoPhrase.id).all()
        return [r for r in rows if slug in r.pages]

    def asset(path):
        """Indirizzo di un file statico con un numero di versione: quando il file cambia, i browser lo ricaricano
        subito invece di tenere in memoria per giorni la versione vecchia."""
        url = url_for("static", filename=path)
        try:
            return "%s?v=%d" % (url, os.path.getmtime(os.path.join(app.static_folder, path)))
        except OSError:
            return url

    @app.context_processor
    def inject():
        return {"site": SITE, "csrf_token": csrf_token, "asset": asset, "nl_consent": newsletter.CONSENT_TEXT,
                "aeo_first": lambda slug: (faqs_for(slug) or [None])[0],
                "google_verification": Config.GOOGLE_SITE_VERIFICATION,
                "natale_attivo": natale_attivo(),
                # decorazioni natalizie: per ora visibili solo in anteprima (?anteprima=natale)
                "xmas_deco": natale_attivo() and (request.args.get("anteprima") == "natale" or request.cookies.get("anteprima") == "natale"),
                "static_exists": lambda path: os.path.isfile(os.path.join(app.static_folder, path))}

    # ------------------------------------------------------------------ sicurezza di base
    @app.before_request
    def check_csrf():
        if request.method == "POST" and session.get("admin") and request.path.startswith("/admin/serie"):
            request.max_content_length = 16 * 1024 * 1024   # copertine delle serie caricate dal telefono
        if request.method == "POST":
            sent = request.form.get("csrf", "")
            if not sent or not hmac.compare_digest(sent, session.get("csrf", "")):
                abort(400)

    @app.after_request
    def headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        if request.path.startswith("/admin"):
            resp.headers["Cache-Control"] = "no-store"
            resp.headers["X-Robots-Tag"] = "noindex, nofollow"
        a = request.args.get("anteprima")
        if a == "natale":
            resp.set_cookie("anteprima", "natale", max_age=7 * 86400, samesite="Lax", secure=request.is_secure)
        elif a == "no":
            resp.delete_cookie("anteprima")
        return resp

    # ------------------------------------------------------------------ SEO: metadati e dati strutturati
    def base_url():
        return Config.SITE_URL or request.url_root.rstrip("/")

    def keywords_list():
        row = Setting.query.filter_by(key="keywords").first()
        text = row.value if row and row.value else "\n".join(seo.CORE_KEYWORDS)
        return [k.strip() for k in text.splitlines() if k.strip()]

    def meta_for(slug, **over):
        row = PageSEO.query.filter_by(slug=slug).first()
        d = seo.PAGE_DEFAULTS.get(slug)
        title = (row.title if row and row.title else (d[1] if d else SITE["name"]))
        desc = (row.meta_description if row and row.meta_description else (d[2] if d else ""))
        kw = (row.keywords if row and row.keywords else (d[3] if d else ""))
        path = "/" if slug == "home" else "/" + slug
        meta = {"title": title, "description": desc, "keywords": kw, "robots": "index, follow, max-snippet:-1, max-image-preview:large",
                "canonical": base_url() + path, "og_type": "website",
                "image": base_url() + url_for("static", filename="img/og-default.jpg")}
        meta.update(over)
        return meta

    def render(template, slug, ld_extra=(), meta_over=None, **ctx):
        meta = meta_for(slug, **(meta_over or {}))
        ld = [seo.ld_organization(SITE, base_url(), keywords_list())]
        if slug == "home":
            ld.append(seo.ld_website(SITE, base_url()))
        else:
            ld.append(seo.ld_breadcrumb(base_url(), [(ctx.pop("crumb", None) or meta_for(slug)["title"].split("|")[0].strip(), meta["canonical"])]))
        ld.extend(ld_extra)
        return render_template(template, meta=meta, ld=ld, **ctx)

    # ------------------------------------------------------------------ pagine
    @app.route("/")
    def home():
        # sezione «Novità»: si aggiorna da sola con l'ultimo articolo e l'ultimo video pubblicati
        latest_post = Post.query.filter_by(published=True).order_by(Post.published_at.desc(), Post.id.desc()).first()
        latest_video = Video.query.filter_by(published=True).order_by(Video.upload_date.desc(), Video.id.desc()).first()
        cards = tarot_cards()
        return render("home.html", "home", latest_post=latest_post, latest_video=latest_video,
                      tarot=cards, tarot_month=cards[_sun_sign_index()])

    @app.route("/la-visione")
    def visione():
        return render("visione.html", "la-visione", crumb="La Visione")

    @app.route("/chi-sono")
    def chi_sono():
        return render("chi_sono.html", "chi-sono", crumb="Chi sono")

    @app.route("/percorsi")
    def percorsi():
        return render("percorsi.html", "percorsi", crumb="Pratiche e Percorsi")

    @app.route("/percorsi/<slug>")
    def service(slug):
        svc = SERVICES.get(slug)
        if not svc:
            abort(404)
        key = "percorsi/" + slug
        faqs = faqs_for(key)
        meta = meta_for(key)
        ld = [seo.ld_service(svc, meta["canonical"], base_url())]
        if faqs:
            ld.append(seo.ld_faq(faqs))
        others = [dict(slug=s, name=v["name"]) for s, v in SERVICES.items() if s != slug]
        return render("service.html", key, ld_extra=ld, crumb=svc["name"], svc=svc, faqs=faqs, others=others,
                      faq_title="Domande su " + svc["name"].lower())

    def _media(m):
        """Immagine/video di un archetipo, solo se il file c'è davvero in static/."""
        if not m or not os.path.isfile(os.path.join(app.static_folder, m["img"])):
            return None
        out = {"img": asset(m["img"]), "alt": m.get("alt", "")}
        if m.get("pos"):
            out["pos"] = m["pos"]
        if m.get("video") and os.path.isfile(os.path.join(app.static_folder, m["video"])):
            out["video"] = asset(m["video"])
            if m.get("audio"):
                out["audio"] = True
        if m.get("fig") and os.path.isfile(os.path.join(app.static_folder, m["fig"])):
            out["fig"] = asset(m["fig"])
        return out

    def _signs():
        return [dict(symbol=s[0], name=s[1], element=s[2], archetype=s[3], text=s[4],
                     polarity=POLARITY[s[2]], pol_sym=POLARITIES[POLARITY[s[2]]][0],
                     period=SIGN_DEEP[s[1]][0], gift=SIGN_DEEP[s[1]][1], question=SIGN_DEEP[s[1]][2],
                     media=_media(SIGN_MEDIA.get(s[1]))) for s in SIGNS]

    # inizio di ogni segno (mese, giorno), nello stesso ordine di SIGNS: serve per sapere in che segno è il Sole oggi
    SIGN_STARTS = [(3, 21), (4, 20), (5, 21), (6, 21), (7, 23), (8, 23), (9, 23), (10, 23), (11, 22), (12, 22), (1, 20), (2, 19)]

    def _sun_sign_index(d=None):
        d = d or date.today()
        best = None
        for i, (m, g) in enumerate(SIGN_STARTS):
            if (d.month, d.day) >= (m, g) and (best is None or (m, g) > SIGN_STARTS[best]):
                best = i
        return 9 if best is None else best          # prima del 20 gennaio è ancora Capricorno

    def tarot_cards():
        """Le carte per la sezione «Il cielo di questo mese» della Home."""
        out = []
        for i, s in enumerate(_signs()):
            out.append({"n": i + 1, "sym": s["symbol"], "name": s["name"], "el": s["element"], "arc": s["archetype"],
                        "q": s["question"], "start": list(SIGN_STARTS[i]),
                        "fig": (s["media"] or {}).get("fig", ""),
                        "href": url_for("archetipi") + "#" + s["name"].lower()})
        return out

    @app.route("/archetipi-astrologici")
    def archetipi():
        signs = _signs()
        return render("archetipi.html", "archetipi-astrologici", crumb="Archetipi astrologici", signs=signs,
                      elements=ELEMENTS, polarities={k: v[1] for k, v in POLARITIES.items()})

    @app.route("/eventi")
    def eventi():
        now = datetime.utcnow()
        evs = [e for e in Event.query.filter_by(published=True).order_by(Event.starts_at).all() if e.starts_at >= now]
        meta = meta_for("eventi")
        ld = [seo.ld_event(e, meta["canonical"], base_url()) for e in evs]
        return render("eventi.html", "eventi", ld_extra=ld, crumb="Eventi", events=evs)

    @app.route("/blog")
    def blog():
        posts = Post.query.filter_by(published=True).order_by(Post.published_at.desc(), Post.id.desc()).all()
        return render("blog.html", "blog", crumb="Blog", posts=posts)

    @app.route("/blog/<slug>")
    def post(slug):
        p = Post.query.filter_by(slug=slug, published=True).first()
        if not p:
            abort(404)
        url = base_url() + "/blog/" + p.slug
        image = (base_url() + p.cover_url) if p.cover and p.cover_url.startswith("/") else (p.cover_url or None)
        over = {"title": p.meta_title or (p.title + " – Daliamae"),
                "description": p.meta_description or p.excerpt[:155],
                "keywords": p.keywords, "canonical": url, "og_type": "article"}
        if image:
            over["image"] = image
        meta = meta_for("blog", **over)
        ld = [seo.ld_article(p, url, image, base_url()),
              seo.ld_breadcrumb(base_url(), [("Blog", base_url() + "/blog"), (p.title, url)])]
        return render_template("blog_post.html", meta=meta, ld=[seo.ld_organization(SITE, base_url(), keywords_list())] + ld, post=p)

    def _video_ld(vids, page_url):
        ld = []
        for v in vids:
            f = static_or_url(v.file)
            f = base_url() + f if f.startswith("/") else f
            pu = static_or_url(v.poster)
            pu = base_url() + pu if pu.startswith("/") else pu
            ld.append(seo.ld_video(v, f, pu, page_url))
        return ld

    def _series_list():
        """Serie pubblicate con almeno un video. I video senza serie finiscono in «Vari»."""
        series = VideoSeries.query.filter_by(published=True).order_by(VideoSeries.sort, VideoSeries.id).all()
        loose = Video.query.filter_by(published=True, series_id=None).count()
        out = []
        for se in series:
            n = se.video_count + (loose if se.slug == "vari" else 0)
            if n:
                out.append((se, n))
        return out

    @app.route("/video-social")
    def video_social():
        series = _series_list()
        return render("video_social.html", "video-social", crumb="Video Social", series=series)

    @app.route("/video-social/<slug>")
    def video_serie(slug):
        se = VideoSeries.query.filter_by(slug=slug, published=True).first() or abort(404)
        vids = [v for v in se.videos if v.published]
        if slug == "vari":
            vids += Video.query.filter_by(published=True, series_id=None).order_by(Video.sort, Video.id).all()
        if not vids:
            abort(404)
        url = base_url() + "/video-social/" + se.slug
        over = {"title": "%s – Video Social | Daliamae" % se.title, "canonical": url}
        if se.description:
            over["description"] = se.description[:155]
        if se.has_cover:
            cu = se.cover_url
            over["image"] = base_url() + cu if cu.startswith("/") else cu
        ld = _video_ld(vids, url) + [seo.ld_breadcrumb(base_url(), [("Video Social", base_url() + "/video-social"), (se.title, url)])]
        others = [x for x, n in _series_list() if x.id != se.id]
        return render_template("video_serie.html", meta=meta_for("video-social", **over),
                               ld=[seo.ld_organization(SITE, base_url(), keywords_list())] + ld,
                               serie=se, videos=vids, others=others)

    @app.route("/video-social/serie/<int:sid>/copertina")
    def serie_cover(sid):
        se = db.session.get(VideoSeries, sid)
        if not se or not se.cover_data:
            abort(404)
        resp = make_response(se.cover_data)
        resp.headers["Content-Type"] = se.cover_mime or "image/jpeg"
        resp.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return resp

    @app.route("/domande-frequenti")
    def domande():
        faqs = faqs_for("domande-frequenti")
        groups = []
        for key, label in FAQ_GROUPS:
            items = [f for f in faqs if f.group == key]
            if items:
                groups.append({"key": key, "label": label, "faqs": items})
        rest = [f for f in faqs if f.group not in dict(FAQ_GROUPS)]
        if rest:
            groups.append({"key": "altro", "label": "Altre domande", "faqs": rest})
        return render("domande.html", "domande-frequenti", ld_extra=[seo.ld_faq(faqs)] if faqs else [],
                      crumb="Domande frequenti", groups=groups)

    @app.route("/contatti", methods=["GET", "POST"])
    def contatti():
        form, error = {}, None
        if request.method == "POST":
            form = request.form
            ip = request.remote_addr or "?"
            if form.get("website"):                      # campo trappola per i bot
                log.warning("Modulo contatti scartato come bot (campo trappola compilato)")
                return redirect(url_for("contatti", inviato=1))
            if too_many("lead:" + ip, limit=5):
                error = "Hai inviato troppe richieste: riprova tra qualche minuto."
            elif not (form.get("nome", "").strip() and form.get("contatto", "").strip() and form.get("consenso")):
                error = "Compila nome e recapito e acconsenti al trattamento dei dati."
            elif validators.check_contact(form["contatto"])[1]:
                error = validators.check_contact(form["contatto"])[1]
            else:
                contact = validators.check_contact(form["contatto"])[0]
                lead = Lead(name=form["nome"].strip()[:120], contact=contact[:200],
                            interest=form.get("pratica", "")[:120], message=form.get("messaggio", "").strip()[:2000],
                            consent=True)
                db.session.add(lead)
                db.session.commit()
                notify(lead)
                return redirect(url_for("contatti", inviato=1))
        else:
            pr = request.args.get("pratica", "")
            if pr in INTERESTS:
                form = {"pratica": pr}
        return render("contatti.html", "contatti", crumb="Contatti", form=form, error=error,
                      sent=bool(request.args.get("inviato")), interests=INTERESTS)

    @app.route("/newsletter", methods=["POST"])
    def newsletter_signup():
        form = request.form
        back = request.referrer or url_for("home")
        if form.get("website"):                                   # campo trappola per i bot
            return redirect(url_for("newsletter_thanks"))
        email = (form.get("email") or "").strip().lower()[:200]
        if too_many("nl:" + (request.remote_addr or "?"), limit=5):
            flash("Troppi tentativi: riprova tra qualche minuto.", "err")
            return redirect(back)
        if not newsletter.EMAIL_RE.match(email) or not form.get("consenso"):
            flash("Inserisci un indirizzo email valido e accetta il consenso per iscriverti.", "err")
            return redirect(back)
        email_err = validators.check_email(email)[1]
        if email_err:
            flash(email_err, "err")
            return redirect(back)
        sub = Subscriber.query.filter_by(email=email).first()
        is_new = sub is None
        if sub is None:
            sub = Subscriber(email=email, source=(request.form.get("source") or "")[:200],
                             consent_version=newsletter.CONSENT_VERSION)
            db.session.add(sub)
        ok, status, err = newsletter.subscribe_mailchimp(email)
        sub.mailchimp_status, sub.mailchimp_error = status, err
        db.session.commit()
        if is_new and mailer.is_configured():                   # avviso via email, in secondo piano
            threading.Thread(target=mailer.send_subscriber_email, args=(email, sub.source, status),
                             daemon=True).start()
        session["nl_confirm"] = bool(ok)
        return redirect(url_for("newsletter_thanks"))

    @app.route("/newsletter/grazie")
    def newsletter_thanks():
        meta = {"title": "Iscrizione alla newsletter – Daliamae", "description": "Grazie per l'iscrizione.",
                "keywords": "", "robots": "noindex", "canonical": base_url() + "/newsletter/grazie",
                "og_type": "website", "image": base_url() + url_for("static", filename="img/og-default.jpg")}
        return render_template("newsletter_grazie.html", meta=meta, ld=[], confirm=session.pop("nl_confirm", False))

    def notify(lead):
        """Avvisa Dalia via email (solo se la posta è configurata). Parte in secondo piano: il sito non aspetta."""
        log.info("Nuova richiesta dal modulo contatti (id %s)", lead.id)
        if not mailer.is_configured():
            log.warning(mailer.status()[1])
            return
        threading.Thread(target=mailer.send_lead_email, args=(lead,), daemon=True).start()

    # ------------------------------------------------------------------ Meditazione io bambino (10 gennaio)
    @app.route("/meditazione-io-bambino", methods=["GET", "POST"])
    def meditazione():
        form, error = {}, None
        if request.method == "POST":
            form = request.form
            ip = request.remote_addr or "?"
            if form.get("website"):                      # campo trappola per i bot
                return redirect(url_for("meditazione", iscritto=1) + "#iscriviti")
            if too_many("med:" + ip, limit=5):
                error = "Hai inviato troppe richieste: riprova tra qualche minuto."
            elif not (form.get("nome", "").strip() and form.get("email", "").strip() and form.get("consenso")):
                error = "Compila nome ed email e acconsenti al trattamento dei dati."
            elif validators.check_email(form["email"].strip())[1]:
                error = validators.check_email(form["email"].strip())[1]
            else:
                lead = Lead(name=form["nome"].strip()[:120], contact=form["email"].strip().lower()[:200],
                            interest="Meditazione io bambino 10 gennaio",
                            message="Iscrizione alla meditazione guidata online gratuita di domenica 10 gennaio "
                                    "alle 21 (Abbracciare la scintilla, su Google Meet). Mandale il link per collegarsi.",
                            consent=True)
                db.session.add(lead)
                db.session.commit()
                notify(lead)
                return redirect(url_for("meditazione", iscritto=1) + "#iscriviti")
        return render("meditazione.html", "meditazione-io-bambino", crumb="Abbracciare la scintilla", form=form,
                      error=error, sent=bool(request.args.get("iscritto")),
                      meta_over={"image": base_url() + url_for("static", filename="img/meditazione/scintilla.jpg")})

    # ------------------------------------------------------------------ Natale: la chiave che aspettavi
    @app.route("/natale", methods=["GET", "POST"])
    def natale():
        if not natale_attivo():
            return redirect(url_for("percorsi"))
        form, error = {}, None
        if request.method == "POST":
            form = request.form
            ip = request.remote_addr or "?"
            versione = NATALE_VERSIONI.get(form.get("versione", ""), "")
            if form.get("website"):                      # campo trappola per i bot
                return redirect(url_for("natale"))
            if too_many("natale:" + ip, limit=6):
                error = "Hai inviato troppe richieste: riprova tra qualche minuto."
            elif not (form.get("nome", "").strip() and form.get("email", "").strip()
                      and form.get("consenso") and versione):
                error = "Compila nome ed email e acconsenti al trattamento dei dati."
            elif validators.check_email(form["email"].strip())[1]:
                error = validators.check_email(form["email"].strip())[1]
            else:
                nome = (form["nome"].strip() + " " + form.get("cognome", "").strip()).strip()[:120]
                lead = Lead(name=nome, contact=form["email"].strip().lower()[:200], interest="Natale: " + versione,
                            message="Ha scelto: %s.\nDopo il modulo è passato/a alla pagina di pagamento Nexi "
                                    "(controlla su Nexi se il pagamento è andato a buon fine)." % versione,
                            consent=True)
                db.session.add(lead)
                db.session.commit()
                notify(lead)
                return redirect(NATALE_PAY_URL)
        return render("natale.html", "natale", crumb="Regalo di Natale", form=form, error=error,
                      versioni=NATALE_VERSIONI, fino=NATALE_FINO)

    # ------------------------------------------------------------------ prenotazioni (colloquio gratuito online)
    def _presi(day):
        return {b.time for b in Booking.query.filter_by(day=day).all()}

    def _giorno_libero(day):
        if day not in booking.giorni_prenotabili() or BlockedDay.query.filter_by(day=day).first():
            return []
        return booking.orari_liberi(day, _presi(day))

    def _riepilogo():
        """Testo con gli appuntamenti dei prossimi 7 giorni, da mettere in fondo alle email per Dalia."""
        from datetime import timedelta
        oggi = booking.today_local()
        rows = Booking.query.filter(Booking.day >= oggi, Booking.day <= oggi + timedelta(days=6)) \
            .order_by(Booking.day, Booking.time).all()
        lines = ["", "", "———  I tuoi appuntamenti dei prossimi 7 giorni  ———"]
        if not rows:
            lines.append("Nessun appuntamento.")
        last = None
        for b in rows:
            if b.day != last:
                lines += ["", booking.giorno_lungo(b.day).capitalize()]
                last = b.day
            lines.append("  %s  %s · %s" % (b.time, b.name, b.phone or b.email))
        lines += ["", "Totale: %d" % len(rows)]
        return "\n".join(lines)

    @app.route("/prenota", methods=["GET", "POST"])
    def prenota():
        form, error = {}, None
        if request.method == "POST":
            form = request.form
            ip = request.remote_addr or "?"
            day = booking.parse_day(form.get("giorno"))
            ora = (form.get("ora") or "").strip()
            if form.get("website"):                                  # campo trappola per i bot
                log.warning("Prenotazione scartata come bot (campo trappola compilato)")
                return redirect(url_for("prenota"))
            name = form.get("nome", "").strip()
            email, email_err = validators.check_email(form.get("email", ""))
            phone = form.get("telefono", "").strip()
            digits = phone.replace(" ", "").replace(".", "").replace("-", "").replace("/", "")
            if digits.startswith("00"):
                digits = "+" + digits[2:]
            liberi = [t for _, _, _, ts in _giorno_libero(day) for t in ts] if day else []
            if too_many("book:" + ip, limit=5):
                error = "Hai fatto troppi tentativi: riprova tra qualche minuto."
            elif not day or ora not in liberi:
                error = "Quell'orario non è più disponibile: scegline un altro."
            elif not (name and form.get("consenso")):
                error = "Scrivi il tuo nome e acconsenti al trattamento dei dati."
            elif email_err:
                error = email_err
            elif not validators.PHONE_RE.match(digits):
                error = "Scrivi un numero di telefono completo, così posso contattarti se serve."
            else:
                b = Booking(day=day, time=ora, service=booking.SERVIZIO, name=name[:120], email=email[:200],
                            phone=phone[:40], message=form.get("messaggio", "").strip()[:2000], consent=True,
                            token=secrets.token_urlsafe(24))
                db.session.add(b)
                try:
                    db.session.commit()
                except Exception:
                    db.session.rollback()
                    error = "Qualcuno ha appena prenotato quell'orario: scegline un altro."
                else:
                    log.info("Nuova prenotazione (id %s) per %s %s", b.id, b.day, b.time)
                    cancel_url = base_url() + url_for("prenota_annulla", token=b.token)
                    if mailer.is_configured():
                        copy = SimpleNamespace(day=b.day, time=b.time, service=b.service, name=b.name, email=b.email,
                                               phone=b.phone, message=b.message)
                        threading.Thread(target=mailer.send_booking_emails, args=(copy, cancel_url, _riepilogo()),
                                         daemon=True).start()
                    else:
                        log.warning(mailer.status()[1])
                    session["booked"] = {"quando": booking.giorno_lungo(b.day) + " alle " + b.time, "nome": b.name}
                    return redirect(url_for("prenota_confermata"))
        day = booking.parse_day(form.get("giorno") if form else request.args.get("giorno"))
        days = []
        for d in booking.giorni_prenotabili():
            if _giorno_libero(d):
                dow, num, mon = booking.giorno_breve(d)
                days.append({"iso": d.isoformat(), "dow": dow, "num": num, "mon": mon, "long": booking.giorno_lungo(d),
                             "on": d == day})
        slots = _giorno_libero(day) if day else []
        return render("prenota.html", "prenota", crumb="Prenota", days=days, slots=slots, form=form, error=error,
                      day=day.isoformat() if slots else "", day_long=booking.giorno_lungo(day) if slots else "",
                      picked=(form.get("ora") if form else ""))

    @app.route("/prenota/confermata")
    def prenota_confermata():
        info = session.pop("booked", None)
        if not info:
            return redirect(url_for("prenota"))
        meta = meta_for("prenota", title="Prenotazione confermata – Daliamae", robots="noindex",
                        canonical=base_url() + "/prenota/confermata")
        return render_template("prenota_ok.html", meta=meta, ld=[], info=info)

    @app.route("/prenota/annulla/<token>", methods=["GET", "POST"])
    def prenota_annulla(token):
        b = Booking.query.filter_by(token=token).first()
        meta = meta_for("prenota", title="Annulla il colloquio – Daliamae", robots="noindex",
                        canonical=base_url() + "/prenota")
        done = False
        if b and request.method == "POST":
            info = SimpleNamespace(day=b.day, time=b.time, name=b.name, email=b.email, phone=b.phone)
            db.session.delete(b)
            db.session.commit()
            if mailer.is_configured():
                threading.Thread(target=mailer.send_booking_cancelled, args=(info, True, _riepilogo()),
                                 daemon=True).start()
            log.info("Prenotazione annullata dalla persona")
            done, b = True, None
        when = (booking.giorno_lungo(b.day) + " alle " + b.time) if b else ""
        return render_template("prenota_annulla.html", meta=meta, ld=[], b=b, when=when, done=done)

    # ------------------------------------------------------------------ file per motori di ricerca e AI
    @app.route("/favicon.ico")
    def favicon():
        from flask import send_from_directory
        return send_from_directory(app.static_folder, "favicon.ico", mimetype="image/x-icon", max_age=604800)

    @app.route("/robots.txt")
    def robots():
        txt = "User-agent: *\nAllow: /\nDisallow: /admin\n\nSitemap: %s/sitemap.xml\n" % base_url()
        return make_response(txt, 200, {"Content-Type": "text/plain; charset=utf-8"})

    @app.route("/sitemap.xml")
    def sitemap():
        urls = [("/", None)]
        for slug in ("la-visione", "chi-sono", "percorsi", "archetipi-astrologici", "eventi", "blog",
                     "video-social", "domande-frequenti", "contatti", "prenota"):
            urls.append(("/" + slug, None))
        if natale_attivo():
            urls.append(("/natale", None))
        if datetime.utcnow() < datetime(2027, 1, 11):
            urls.append(("/meditazione-io-bambino", None))
        urls += [("/percorsi/" + s, None) for s in SERVICES]
        urls += [("/video-social/" + se.slug, None) for se, n in _series_list()]
        for p in Post.query.filter_by(published=True).all():
            urls.append(("/blog/" + p.slug, (p.updated_at or datetime.utcnow()).date().isoformat()))
        body = "".join("<url><loc>%s%s</loc>%s</url>" % (base_url(), u, "<lastmod>%s</lastmod>" % m if m else "") for u, m in urls)
        xml = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">%s</urlset>' % body
        return make_response(xml, 200, {"Content-Type": "application/xml; charset=utf-8"})

    @app.route("/llms.txt")
    def llms():
        """Riassunto del sito per gli assistenti AI, costruito dalle frasi chiave AEO del pannello."""
        lines = ["# Daliamae – Dalia Giubilei, operatrice olistica", "",
                 "> Oroscopo evolutivo, meditazioni guidate, percorsi di crescita personale e, prossimamente, massaggio psicosomatico. "
                 "Attività di benessere ai sensi della Legge 4/2013, non sanitaria.", "", "## Pagine principali"]
        for slug, svc in SERVICES.items():
            lines.append("- [%s](%s/percorsi/%s): %s" % (svc["name"], base_url(), slug, svc["intro"]))
        lines += ["- [Domande frequenti](%s/domande-frequenti)" % base_url(), "- [Blog](%s/blog)" % base_url(),
                  "- [Contatti](%s/contatti)" % base_url(), "", "## Domande e risposte"]
        for f in AeoPhrase.query.filter_by(published=True).order_by(AeoPhrase.sort, AeoPhrase.id).all():
            lines += ["", "**%s**" % f.question, f.answer]
        return make_response("\n".join(lines) + "\n", 200, {"Content-Type": "text/plain; charset=utf-8"})

    @app.route("/healthz")
    def healthz():
        return jsonify(status="ok")

    @app.errorhandler(404)
    def not_found(e):
        meta = {"title": "Pagina non trovata – Daliamae", "description": "La pagina che cerchi non esiste.",
                "keywords": "", "robots": "noindex", "canonical": base_url() + request.path, "og_type": "website",
                "image": base_url() + url_for("static", filename="img/og-default.jpg")}
        return render_template("404.html", meta=meta, ld=[]), 404

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=True, port=5000)
