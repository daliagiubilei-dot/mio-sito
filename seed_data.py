"""Riempie il database al primo avvio con i contenuti del prototipo."""
import json
import os
from datetime import date

from models import db, PageSEO, AeoPhrase, Video, VideoSeries, Setting
from seo import PAGE_DEFAULTS, CORE_KEYWORDS

SEED_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "seed")


def _read(name):
    with open(os.path.join(SEED_DIR, name), encoding="utf-8") as f:
        return f.read()


def _first_time(key):
    """True solo la prima volta per ogni gruppo di contenuti. Poi il gruppo non viene più ricreato,
    nemmeno se Dalia elimina tutto dal pannello (altrimenti i contenuti eliminati tornerebbero a ogni riavvio)."""
    flag = "seeded_" + key
    if Setting.query.filter_by(key=flag).first():
        return False
    db.session.add(Setting(key=flag, value="1"))
    return True


def seed_if_empty():
    try:
        if _first_time("pages") and PageSEO.query.count() == 0:
            for slug, (label, title, desc, kw) in PAGE_DEFAULTS.items():
                db.session.add(PageSEO(slug=slug, label=label, title=title, meta_description=desc, keywords=kw))
        if _first_time("keywords") and Setting.query.filter_by(key="keywords").first() is None:
            db.session.add(Setting(key="keywords", value="\n".join(CORE_KEYWORDS)))
        if _first_time("aeo") and AeoPhrase.query.count() == 0:
            for item in json.loads(_read("aeo.json")):
                db.session.add(AeoPhrase(question=item["question"], answer=item["answer"], group=item["group"],
                                         page_slugs=",".join(item["pages"]), sort=item["sort"], published=True))
        if _first_time("videos") and Video.query.count() == 0:
            db.session.add(Video(
                title="Come nasce Daliamae", sort=1, upload_date=date(2026, 10, 1),
                description="Da dove viene il nome e il progetto Daliamae, raccontato da Dalia.",
                file="video/come-nasce-daliamae.mp4", poster="video/come-nasce-daliamae.jpg"))
            db.session.add(Video(
                title="Stai respirando o credi solo di farlo?", sort=2, upload_date=date(2026, 10, 1),
                description="Un breve video sul respiro e sulla presenza.",
                file="video/stai-respirando.mp4", poster="video/stai-respirando.jpg"))
        db.session.commit()
    except Exception:          # più processi che partono insieme: il primo vince
        db.session.rollback()
    _add_posts()
    _add_video_series()
    _update_faq_progetto_animico()
    _update_seo_oroscopo()
    _update_massaggio_prossimamente()
    _update_titolo_talenti()
    _update_talenti_seo_parabola()
    _update_descrizioni_corte()
    _add_pagina_prenota()
    _link_colloquio_blog()
    _immagini_cupiello()


# ---------------------------------------------------------------- articoli aggiunti dal codice
# Ogni articolo viene inserito una sola volta (se non esiste già con lo stesso slug).
# Dopo, si modifica o si elimina dal pannello /admin/blog e non viene più ricreato.

CRISI_BUSSOLA_BODY = """
<p>Spesso guardiamo al blocco, al momento di transizione o al caos improvviso come a un errore da correggere, a un ingranaggio spezzato nella nostra vita. Ci sentiamo fuori asse, persi in un labirinto di aspettative — sul lavoro, nelle relazioni, nei traguardi da rispettare a tutti i costi. Cerchiamo risposte lampo, scorciatoie per spegnere il disagio, dimenticando che ciò che si affretta rischia di non radicarsi mai davvero.</p>

<figure class="post-pair">
  <img src="/static/img/blog/crisi-bussola-corsa.jpg" alt="Un coniglio bianco corre nel bosco guardando preoccupato il suo orologio da taschino" loading="lazy" width="720" height="1263">
  <img src="/static/img/blog/crisi-bussola-scoperta.jpg" alt="Il coniglio bianco si ferma e scopre che l'orologio è una bussola dorata con la scritta Crisi" loading="lazy" width="720" height="1253">
  <figcaption>Prima la corsa contro il tempo, poi la scoperta: l'orologio era una bussola.</figcaption>
</figure>

<p>Eppure, ogni cambiamento esteriore ha una radice profonda che risuona nel nostro spazio interiore. La crisi non è un ritardo sulla tabella di marcia, né una condanna da subire. È il momento esatto in cui il caos esteriore si placa quel tanto che basta per mostrarti uno specchio: la tua vera rotta.</p>

<blockquote>La crisi non è un ritardo sulla tabella di marcia: è lo specchio che ti mostra la tua vera rotta.</blockquote>

<p>Quando smetti di lottare contro la corrente e inizi a decifrare i simboli che il tuo stesso vissuto ti sta ponendo davanti, tutto si riconfigura. Ciò che prima ti spaventava — il vuoto, la fine di un ciclo, l'incertezza — si trasforma in materia viva, pronta a rigenerarsi.</p>

<p>Il microcosmo della tua esperienza quotidiana e il macrocosmo delle tue aspirazioni profonde tornano finalmente a parlarsi. Non devi decifrare questo linguaggio da solo o da sola.</p>

<p>✨ <strong>Vuoi fare chiarezza e ritrovare il tuo centro?</strong> <a href="/prenota">Prenota qui</a> il primo incontro orientativo: è completamente gratuito.</p>
"""

CUFFIE_GIUDIZIO_BODY = """
<p>"I giovani sono alienati", "Stanno sempre con le cuffie e la testa tra le nuvole", "Non sanno più comunicare". Quante volte lo abbiamo pensato (o detto)?</p>

<p><strong>Continuiamo a criticare invece di comprendere.</strong></p>

<p>Quelle cuffie sembrano un muro, ma forse sono solo un modo per cercare un po' di silenzio dentro un mondo che urla. Uno spazio tutto loro, dove nessuno li giudica.</p>

<p>Poi li vediamo riunirsi in centinaia per una aura battle, e li giudichiamo anche lì. Se si isolano, sbagliano. Se si incontrano, sbagliano.</p>

<p>Allora facciamo un passo indietro e chiediamoci: cosa cercano davvero?</p>

<h2>Che cosa significa "avere aura"</h2>

<p><strong>Aura</strong> significa "soffio". È quell'energia invisibile che ci circonda, quella che gli altri sentono prima ancora che apriamo bocca. Quando un ragazzo cerca di "avere aura", non sta inseguendo una sciocchezza: sta chiedendo di essere visto per ciò che è, non per la performance che offre.</p>

<h2>Il significato simbolico del "six seven"</h2>

<p>E quel famigerato <strong>"six seven"</strong> che ripetono ovunque? Il 6 è il cuore, il legame, l'appartenenza. Il 7 è la ricerca interiore, il mistero. Insieme fanno 13, il numero della trasformazione.</p>

<p>Forse è solo un tormentone passeggero. O forse, senza saperlo, stanno dando voce proprio a questo passaggio: dal bisogno di appartenere a un gruppo al bisogno di scoprire chi sono davvero.</p>

<blockquote>Ogni generazione ha le sue geografie interiori. Il nostro compito non è correggerle, ma decodificarle.</blockquote>

<p>Non serve guardarle con la sufficienza degli adulti. Togliamoci le nostre di cuffie, quelle del giudizio, della fretta, della presunzione di sapere già tutto, e proviamo ad ascoltare cosa ci stanno urlando in silenzio.</p>

<p>E tu, da che parte stai? Ti fermi a giudicare la superficie o provi a guardare cosa c'è dietro?</p>
"""


TALENTI_BODY = """
<p>Nel Vangelo, un padrone affida dei talenti ai suoi servi. Due li fanno fruttare. Il terzo, per paura, nasconde il suo sotto terra.</p>

<blockquote>«Ho avuto paura e sono andato a nascondere il tuo talento sotto terra.» (Matteo 25,25)</blockquote>

<p>Non ti verrà chiesto se sei stata buona o cattiva.<br>
Non ti verrà chiesto se ti sei comportata bene.<br>
Non ti verrà chiesto se sei stata all'altezza delle aspettative altrui.<br>
Non ti verrà chiesto se hai sempre fatto la cosa giusta.<br>
Non ti verrà chiesto se hai accontentato tutti.</p>

<p><strong>Ti verrà chiesto perché non sei stata ciò che solo tu potevi essere.</strong><br>
Perché hai nascosto il tuo talento.</p>

<p>Perché il tuo talento non è tuo, ti è stato affidato.<br>
È sacro e va onorato.</p>

<p>Non guardare il dito, destinazione Luna. 🚀🌙</p>

<p>▶️ Guarda il video di questa riflessione nella serie <a href="/video-social/pillole-per-l-anima">Pillole per l'anima</a>.</p>
"""

CUPIELLO_BODY = """
<p>“Te piace ’o presepe?”</p>

<p>Luca Cupiello lo chiede a suo figlio per tutta la commedia. Sembra la domanda buffa di un uomo fissato con il sughero e la colla. In realtà sta chiedendo un'altra cosa: ti piace il mondo come lo vedo io? C'è posto per me, nel tuo?</p>

<p><em>Natale in casa Cupiello</em> debutta a Napoli il 25 dicembre 1931. Si ride molto, eppure Eduardo diceva del terzo atto che era “pieno di amarezza dolorosa”, e raccontava di avere conosciuto davvero quella famiglia, che portava un altro cognome.</p>

<p>Quella che segue è la mia lettura. Eduardo racconta una casa di Napoli. Io, in quella casa, ci vedo tutti noi.</p>

<h2>Che brutta gente, in questa casa</h2>

<p>“Che brutta gente, nemiche del proprio sangue.” Lo dice Luca, nella versione televisiva del 1977. Si sente circondato: chi non ama il suo presepe gli è contro.</p>

<p>E a guardarli da fuori, verrebbe da dargli ragione.</p>

<ul>
  <li>✨ <strong>Luca</strong> è l'anima bambina: immagina un mondo in armonia, ma non sa ancora guardare l'ombra.</li>
  <li>🌍 <strong>Concetta</strong> è la terra: regge tutto, sa tutto e tace per proteggere. Nel nome porta l'Immacolata Concezione: è la madre che accoglie, anche quando nessuno accoglie lei.</li>
  <li>🔥 <strong>Ninuccia</strong> è il desiderio che rompe la forma: vuole lasciare il marito per l'uomo che ama.</li>
  <li>⚖️ <strong>Nicolino e Vittorio</strong> sono i due poli che la dividono: il dovere e la passione.</li>
  <li>🪞 <strong>Tommasino</strong> è il “no” che ci fa da specchio: rifiuta il presepe, ma vuole essere visto.</li>
</ul>

<p>Non c'è un colpevole, in casa Cupiello. Ci sono persone che si vogliono bene e non riescono a dirsi la verità.</p>

<p>Quante volte siamo stati noi i nemici del nostro sangue? Non per cattiveria. Per paura, per silenzio, per non voler vedere.</p>

<h2>Atto primo: il sonno</h2>

<p>La commedia si apre con un risveglio. Fa freddo, è presto, e Concetta cerca di tirare giù dal letto il marito. Luca apre gli occhi, ma si sveglia solo a metà: il suo primo pensiero è il presepe.</p>

<p>Intorno a lui la casa si muove in un'altra direzione. Tommasino ripete che il presepe non gli piace. Concetta ascolta, e non dice niente. Ninuccia arriva sconvolta: vuole lasciare il marito Nicolino per Vittorio, l'uomo che ama, e lo ha scritto in una lettera.</p>

<p>Concetta riesce a fermarla e a farsi dare quel foglio. Poi, disperata, chiede aiuto alla Madonna. E sviene.</p>

<p>Nello svenimento la lettera le cade. La trova Luca che, senza sapere nulla, la consegna proprio a Nicolino.</p>

<p>Sembra una disgrazia. E se fosse la risposta?</p>

<p>Concetta chiede aiuto, e l'aiuto arriva nel modo che lei temeva di più. Finché è cosciente, stringe il segreto e tiene insieme tutto. Quando si abbandona, la mano si apre. Come se il divino stesse liberando quella famiglia da ciò che la teneva prigioniera: i ruoli da recitare, la gente che sparla, un matrimonio fatto per interesse.</p>

<p>A volte preghiamo perché tutto resti in piedi. E la grazia arriva facendo cadere qualcosa. Ma ha un prezzo, e lo pagherà Luca.</p>

<p>Eppure è proprio lui a portarla. Per tutta la commedia sistema i pastori nel presepe, e non si accorge di essere uno di loro.</p>

<p>Il pastore è l'uomo semplice che accorre alla mangiatoia. Non ha studiato le stelle come i Magi, non sa spiegare che cosa sta succedendo. Va, e porta quello che ha tra le mani. Luca ha tra le mani una lettera, e la consegna.</p>

<p>È il gesto di chi si affida: sia fatta la tua volontà.</p>

<p>C'è in Luca una fiducia primordiale, quella del bambino che si lascia portare in braccio e non chiede dove si va. È la sua fragilità, perché non vede il pericolo. Ed è la sua grandezza, perché non smette mai di credere che ci sia un posto per tutti.</p>

<p>Ciò che nascondiamo trova sempre una strada verso la luce. E spesso usa le mani di chi non se ne accorge.</p>

<p>Nella confusione anche il presepe si rompe. Luca lo guarda, distrutto, e si rimette a costruirlo da capo. Non chiede che cosa sia successo alla sua famiglia. Aggiusta il cartone.</p>

<h2>Atto secondo: le due lettere</h2>

<p>È la Vigilia. In cucina il capitone scappa, e Concetta si fa male nel rincorrerlo. È una scena comica, ma racconta già tutto: qualcosa di vivo e sfuggente non vuole più restare dove lo hanno messo.</p>

<p>Poi c'è la letterina di Natale. Tommasino l'ha scritta per la mamma, e zio Pasqualino pretende di essere nominato tra le persone a cui si augura la salute. Ne nasce una discussione accanita, come se fosse la cosa più importante del mondo.</p>

<p>Intanto l'altra lettera, quella vera, sta già spezzando la casa.</p>

<h3>La forma e la sostanza</h3>

<p>Una lettera è la forma, l'altra è la sostanza. Ci si accapiglia sulla prima per non guardare la seconda.</p>

<p>Lo facciamo anche noi. Quante volte discutiamo di come una cosa è stata detta, per non ascoltare che cosa ci stavano dicendo? Quante volte curiamo la tavola, il regalo, la fotografia, e non chiediamo a chi ci siede accanto come sta?</p>

<h3>Vittorio Elia, lo specchio scomodo</h3>

<p>In casa c'è anche Vittorio. Luca, orgoglioso, gli mostra il presepe e le statuine nuove dei Re Magi. Vittorio gli fa i complimenti, ma con ironia. Luca capisce di essere preso in giro, e rimette i Re Magi nel pacchetto.</p>

<p>Vede chi ride del suo presepe. Non vede chi gli sta cambiando la casa. Anzi, è lui stesso a trattenerlo a cena e a presentarlo a Nicolino.</p>

<p>Ma anche Vittorio recita una parte. Ride dell'illusione di Luca, e intanto porta un segreto. Chi deride il sogno di un altro non è per questo più sveglio.</p>

<p>E poi c'è il suo nome, che nella commedia viene ripetuto più volte: Elia. Come il profeta del fuoco, quello che sale al cielo su un carro in fiamme e che, nella tradizione, arriva prima, a preparare la strada. Vittorio, invece, porta dentro la parola vittoria.</p>

<p>Un fuoco che vince. Ninuccia è il desiderio, lui è la scintilla. Entra in casa Cupiello come un ospite qualunque, e da quel momento niente può più restare fermo come una statuina del presepe.</p>

<p>Non è lui a distruggere quella casa. È lui che la scuote, e fa cadere ciò che stava in piedi solo per finta.</p>

<h3>I Re Magi</h3>

<p>I due uomini si scontrano ed escono per affrontarsi. Concetta resta lì, distrutta.</p>

<p>E in quel momento i Re Magi tornano. Questa volta non sono statuine: sono Luca, Tommasino e zio Pasqualino, travestiti, con i doni per lei. Cantano “Tu scendi dalle stelle” e si inginocchiano.</p>

<p>È una scena di una tristezza infinita. Nella stessa stanza ci sono due mondi: uno di cartone, dove è ancora Natale, e uno vero, dove tutto è appena crollato. Loro sono ancora nel presepe. Lei no. Lei sa.</p>

<p>Nel primo atto Concetta aveva chiesto aiuto alla Madonna. Ora i Magi si inginocchiano davanti a lei, come davanti alla madre nella capanna. Il suo nome lo diceva già, dall'inizio.</p>

<p>Ha cercato il sacro in alto, e il sacro era già lì, in una donna stanca che ama e che soffre. Loro si inginocchiano per gioco, e senza saperlo compiono il gesto più giusto.</p>

<p>I Magi sono quelli che escono, che lasciano tutto per cercare la luce. Luca non è uno di loro. Forse vorrebbe esserlo, e per una sera ne indossa i panni. Ma resta un pastore: la verità è lì, ha il volto di Concetta, e lui non la riconosce.</p>

<h2>Atto terzo: il rifugio</h2>

<p>La realtà bussa troppo forte, e Luca cade malato. Come se il corpo scegliesse per lui: non affrontare ciò che è fuori, restare dentro.</p>

<p>Lo ritroviamo a letto, con la mente ormai altrove. Aspetta Nicolino, e quando entra Vittorio lo scambia per lui. Gli prende la mano e la unisce a quella di Ninuccia. In quel gesto tocca la verità che non ha voluto guardare.</p>

<p>Intanto la casa si è riempita. Vicini, conoscenti, gente mai vista prima. Chi per affetto, chi per curiosità.</p>

<p>È la gente che guarda e che sparla. Adesso è entrata, e non c'è più niente da nascondere.</p>

<p>Luca non la sente. Non sappiamo se è pace, o se è solo lontano.</p>

<p>Ma quella stanza, a guardarla bene, è un presepe: un letto al posto della mangiatoia, e tutti intorno. Quello di cartone lo aveva costruito lui. Questo, vivo, si è fatto da solo.</p>

<p>Poi chiede ancora una volta a suo figlio: “Te piace ’o presepe?”</p>

<p>E Tommasino, finalmente, risponde: “Sì.”</p>

<p>Quel sì non è per il presepe. È per suo padre. Tommasino, che sembrava pensare solo a sé, esce da sé stesso per amore. Il cammino che Luca ha soltanto sognato, lo compie lui.</p>

<p>E Luca se ne va così, guardando un presepe immenso che vede solo lui.</p>

<p>O forse, finalmente, il pastore è arrivato alla mangiatoia.</p>

<h2>Una domanda per te</h2>

<p>Il presepe fuori è lo specchio di quello dentro. Non c'è niente di male nel costruirlo: abbiamo tutti bisogno di un luogo dove le cose stiano al loro posto. La domanda è se lo usiamo per cercare la luce, o per non vedere.</p>

<p>Prova a prenderti un momento di silenzio, in questi giorni di festa, e chiediti:</p>

<ul>
  <li>Di quale lettera sto discutendo, per non aprire l'altra?</li>
  <li>Chi, accanto a me, sa e tace?</li>
  <li>A chi potrei dire, oggi, un sì che non riguarda il presepe?</li>
</ul>

<p>Non guardare il dito, destinazione Luna.</p>

<p><em>Dalia, Daliamae</em></p>

<p><strong>P.S.</strong> I giapponesi hanno una parola, <em>amae</em>: il desiderio di essere accolti e amati con fiducia. È la parola che porto nel nome Daliamae. Ed è quello che Luca chiede a suo figlio, ogni volta che gli domanda: “Te piace ’o presepe?”</p>
"""

POSTS = [
    dict(
        slug="crisi-vera-bussola",
        title="E se la crisi fosse la tua vera bussola?",
        category="Crescita personale",
        excerpt="Il blocco, la transizione, il caos improvviso non sono errori da correggere: possono essere lo specchio che ti mostra la tua vera rotta.",
        lead="Come in alto, così dentro. Quante volte ti ritrovi a correre, inseguendo il ticchettio di un tempo che sembra non bastare mai, con il fiatone di chi sta cercando di incastrare la propria essenza in forme e standard che non ha scelto?",
        body_html=CRISI_BUSSOLA_BODY.strip(),
        cover="img/blog/crisi-bussola-cover.jpg",
        cover_alt="Coniglio bianco nel bosco che tiene tra le mani una bussola dorata con la scritta Crisi",
        published_at=date(2026, 10, 11),
        reading_min=3,
        meta_title="E se la crisi fosse la tua vera bussola? – Daliamae",
        meta_description="La crisi non è un errore da correggere: è lo specchio che mostra la tua vera rotta. Una riflessione di crescita personale e trasformazione interiore.",
        keywords="crescita personale, crescita interiore, trasformazione interiore, simbolismo, consapevolezza, crisi come opportunità, ascolto autentico",
    ),
    dict(
        slug="aura-battle-togliamoci-le-cuffie-del-giudizio",
        title="Aura battle: togliamoci le cuffie del giudizio",
        category="Crescita personale",
        excerpt="Centinaia di ragazzi riuniti per una aura battle, e noi a giudicarli. E se provassimo a capire cosa cercano davvero?",
        lead="Centinaia di ragazzi riuniti per una aura battle. E noi, ancora una volta, a giudicarli.",
        body_html=CUFFIE_GIUDIZIO_BODY.strip(),
        cover="img/blog/cuffie-giudizio-cover.jpg",
        cover_alt="Illustrazione: un ragazzo con le cuffie seduto su un muretto, dietro di lui una folla di ragazzi in cerchio durante una aura battle. In alto la scritta Togliamoci le cuffie del giudizio",
        published_at=date(2026, 10, 19),
        reading_min=3,
        meta_title="Aura battle: togliamoci le cuffie del giudizio – Daliamae",
        meta_description="Aura battle e six seven: cosa cercano davvero i ragazzi? Il significato di aura, la simbologia dei numeri 6 e 7 e l'invito a comprendere invece di giudicare.",
        keywords="aura battle, significato aura, six seven significato, adolescenti, generazione Z, giudizio, comprendere i giovani, numerologia, crescita personale",
    ),
    dict(
        slug="non-guardare-il-dito-destinazione-luna",
        title="Non guardare il dito, destinazione Luna",
        category="Crescita spirituale",
        excerpt="Non ti verrà chiesto se sei stata buona o se hai accontentato tutti. Ti verrà chiesto perché hai nascosto il tuo talento.",
        lead="Non ti verrà chiesto se hai accontentato tutti. Ti verrà chiesto se hai avuto il coraggio di essere ciò che solo tu potevi essere.",
        body_html=TALENTI_BODY.strip(),
        cover="img/blog/parabola-talenti-cover.jpg",
        cover_alt="Illustrazione ad acquerello: Dalia con il cagnolino Blanco, una luna piena e un razzo, con la scritta Non guardare il dito, destinazione Luna",
        published_at=date(2026, 11, 12),
        reading_min=2,
        meta_title="Non guardare il dito, destinazione Luna – La parabola dei talenti | Daliamae",
        meta_description="La parabola dei talenti riletta per la crescita personale: il tuo talento ti è stato affidato, è sacro e va onorato. Non nasconderlo per paura.",
        keywords="parabola dei talenti, significato parabola dei talenti, talento, non nascondere il tuo talento, crescita personale, crescita spirituale, paura, autenticità, Daliamae",
    ),
    dict(
        slug="natale-in-casa-cupiello-significato",
        title="Te piace ’o presepe? Le due lettere di casa Cupiello",
        category="Crescita personale",
        excerpt="Luca, Concetta e un presepe di cartone: una lettura simbolica di Natale in casa Cupiello, tra ciò che mostriamo e ciò che non vogliamo vedere.",
        lead="Un viaggio nei tre atti di Eduardo, tra ciò che mostriamo e ciò che non vogliamo vedere.",
        body_html=CUPIELLO_BODY.strip(),
        cover="img/blog/natale-in-casa-cupiello-presepe.jpg",
        cover_alt="Illustrazione ad acquerello ispirata a Natale in casa Cupiello: un uomo di cartone accanto al presepe, con il pastore, i Re Magi e due lettere",
        cover_caption="Luca, ancora nel presepe.",
        published_at=date(2026, 12, 26),
        reading_min=8,
        meta_title="Natale in casa Cupiello: significato e personaggi – Daliamae",
        meta_description="Il significato di Natale in casa Cupiello in una lettura simbolica: i tre atti, le due lettere, i Re Magi e ciò che non vogliamo vedere.",
        keywords="Natale in casa Cupiello, significato Natale in casa Cupiello, personaggi Natale in casa Cupiello, Eduardo De Filippo, te piace o presepe, Luca Cupiello, simbolismo, presepe, amae, crescita personale, Daliamae",
    ),
]


VIDEOS = [
    dict(
        key="cambio-di-prospettiva",
        title="Il cambio di prospettiva",
        description="Un breve video di Dalia sul cambio di prospettiva: guardare la stessa situazione da un altro punto di vista.",
        file="video/cambio-di-prospettiva.mp4",
        poster="video/cambio-di-prospettiva.jpg",
        upload_date=date(2026, 10, 11),
        sort=0,                      # 0 = primo della pagina Video Social
    ),
    dict(
        key="cambio-di-prospettiva-ep1",
        title="Cambio di prospettiva · Episodio 1: sempre in ritardo su una tabella di marcia che non hai scelto",
        description="Hai una casa, un lavoro, non ti manca niente, eppure ti senti sempre in ritardo. "
                    "Corri per stare al passo con i social, con gli altri, persino con chi ami. "
                    "E se il punto non fosse arrivare prima, ma essere consapevoli?",
        file="video/cambio-di-prospettiva-ep1.mp4",
        poster="video/cambio-di-prospettiva-ep1.jpg",
        upload_date=date(2026, 11, 2),
        sort=1,
        series="cambio-di-prospettiva",
    ),
    dict(
        key="cambio-di-prospettiva-ep2",
        title="Cambio di prospettiva · Episodio 2: e se la crisi non fosse un errore?",
        description="E se la crisi che stai vivendo fosse il modo che la vita ha per dare spazio a chi sei diventato? "
                    "Quando saltano gli equilibri (un lavoro, una relazione, un cambio di città) ci giudichiamo. "
                    "Ma il cambiamento non è una colpa da subire: è una trasformazione delle fondamenta della tua identità.",
        file="video/cambio-di-prospettiva-ep2.mp4",
        poster="video/cambio-di-prospettiva-ep2.jpg",
        upload_date=date(2026, 11, 2),
        sort=2,
        series="cambio-di-prospettiva",   # slug della serie in cui compare
    ),
    dict(
        key="cambio-di-prospettiva-ep3",
        title="Cambio di prospettiva · Episodio 3: ti senti bloccato davanti a una scelta?",
        description="Quando sei a un bivio, la paura di ferire gli altri o di perdere occasioni può diventare un blocco emotivo che ti paralizza. "
                    "Ma questo stallo non è una condanna: è una sosta per un cambio di prospettiva, "
                    "un'occasione per ritrovare la tua bussola interiore.",
        file="video/cambio-di-prospettiva-ep3.mp4",
        poster="video/cambio-di-prospettiva-ep3.jpg",
        upload_date=date(2026, 11, 16),
        sort=3,
        series="cambio-di-prospettiva",
    ),
    dict(
        key="cambio-di-prospettiva-ep4",
        title="Cambio di prospettiva · Episodio 4: dispersione mentale, perché hai la mente sempre altrove?",
        description="Mille schede aperte, mille cose iniziate e a fine giornata ti senti a pezzi. "
                    "Non è mancanza di concentrazione: è dispersione mentale, il segno di un disallineamento interiore. "
                    "Il rumore si spegne quando torni al centro e ricompatti la tua attenzione lavorando sulla tua energia interiore.",
        file="video/cambio-di-prospettiva-ep4.mp4",
        poster="video/cambio-di-prospettiva-ep4.jpg",
        upload_date=date(2026, 11, 23),
        sort=4,
        series="cambio-di-prospettiva",
    ),
    dict(
        key="pillole-ep1-talento",
        title="Pillole per l'anima · Il tuo talento ti è stato affidato",
        description="Non ti verrà chiesto se hai accontentato tutti, ma perché non sei stata ciò che solo tu potevi essere. Il tuo talento è sacro e va onorato. Non guardare il dito, destinazione Luna.",
        file="video/pillole-ep1-talento.mp4",
        poster="video/pillole-ep1-talento.jpg",
        upload_date=date(2026, 11, 12),
        sort=1,
        series="pillole-per-l-anima",
    ),
]


# Serie iniziali della pagina Video Social. Create una sola volta: poi si modificano dal pannello /admin/serie
# (titolo, descrizione, copertina, ordine). I video già presenti vengono assegnati alla loro serie.
VIDEO_SERIES = [
    ("la-storia-di-daliamae", "La storia di Daliamae", 1,
     "Il mito da cui nasce il nome: la dalia, il colibrì e un amore che ritorna. Da guardare in ordine, dal primo all'ultimo.",
     ["video/come-nasce-daliamae.mp4"]),
    ("pensiero-della-sera", "Pensiero della sera", 2, "Un pensiero breve per chiudere la giornata e tornare a te.", [],
     "img/serie/pensiero-della-sera.jpg"),
    ("cambio-di-prospettiva", "Cambio di prospettiva", 3,
     "Guardare la stessa situazione da un altro punto di vista: piccoli spostamenti che cambiano tutto.",
     ["video/cambio-di-prospettiva.mp4", "video/cambio-di-prospettiva-ep1.mp4",
      "video/cambio-di-prospettiva-ep2.mp4", "video/cambio-di-prospettiva-ep3.mp4",
      "video/cambio-di-prospettiva-ep4.mp4"],
     "img/serie/cambio-di-prospettiva.jpg"),
    ("le-notti-di-luna-piena", "Le notti di luna piena", 4, "Riflessioni e pratiche per le notti di luna piena.", []),
    ("ascoltiamoli", "Ascoltiamoli", 5,
     "I ragazzi di oggi, i loro linguaggi e le loro ricerche: per comprendere invece di giudicare.", [],
     "img/serie/ascoltiamoli.jpg"),
    ("vari", "Vari", 9, "Momenti, incontri e pensieri sparsi.", []),
]


def _add_video_series():
    try:
        if not _first_time("video_series") or VideoSeries.query.count():
            db.session.commit()
            return
        for slug, title, sort, desc, files, *cover in VIDEO_SERIES:
            se = VideoSeries(slug=slug, title=title, sort=sort, description=desc, published=True,
                             cover=cover[0] if cover else "")
            db.session.add(se)
            db.session.flush()
            for f in files:
                v = Video.query.filter_by(file=f).first()
                if v is not None and v.series_id is None:
                    v.series_id = se.id
        db.session.commit()
    except Exception:      # più processi che partono insieme: il primo vince
        db.session.rollback()


# Serie aggiunte dopo il primo avvio: create una sola volta, poi si modificano dal pannello /admin/serie.
NEW_SERIES = [
    ("pillole-per-l-anima", "Pillole per l'anima", 4,
     "Una pillola al giorno per l'anima: brevi video per ritrovare gioia, fiducia e il coraggio di essere te.",
     "img/serie/pillole-per-l-anima.jpg"),
]


def _add_new_series():
    for slug, title, sort, desc, cover in NEW_SERIES:
        try:
            if not _first_time("serie_" + slug) or VideoSeries.query.filter_by(slug=slug).first():
                db.session.commit()
                continue
            db.session.add(VideoSeries(slug=slug, title=title, sort=sort, description=desc,
                                       published=True, cover=cover))
            db.session.commit()
        except Exception:      # più processi che partono insieme: il primo vince
            db.session.rollback()


def _add_videos():
    for data in VIDEOS:
        data = dict(data)
        key = data.pop("key")
        series_slug = data.pop("series", None)
        try:
            if not _first_time("video_" + key) or Video.query.filter_by(file=data["file"]).first():
                db.session.commit()
                continue
            if series_slug:
                se = VideoSeries.query.filter_by(slug=series_slug).first()
                if se is not None:
                    data["series_id"] = se.id
            db.session.add(Video(published=True, **data))
            db.session.commit()
        except Exception:      # più processi che partono insieme: il primo vince
            db.session.rollback()


def _add_posts():
    _update_talenti_senza_parabola()
    _add_video_series()
    _add_new_series()
    _add_videos()
    from models import Post
    for data in POSTS:
        try:
            if not _first_time("post_" + data["slug"]) or Post.query.filter_by(slug=data["slug"]).first():
                db.session.commit()
                continue
            db.session.add(Post(published=True, is_sample=False, **data))
            db.session.commit()
        except Exception:      # più processi che partono insieme: il primo vince
            db.session.rollback()


# ---------------------------------------------------------------- FAQ: oroscopo evolutivo come progetto animico
# Aggiorna una sola volta le due risposte sull'oroscopo evolutivo, ma solo se nel pannello
# sono ancora identiche al testo originale (le modifiche fatte da Dalia non vengono toccate).
FAQ_PROGETTO_ANIMICO = [
    ("L'oroscopo evolutivo è una lettura del tema natale che lo interpreta come una mappa di potenzialità e schemi interiori, anziché come previsione di eventi. Aiuta a riconoscere le proprie inclinazioni, i blocchi ricorrenti e le direzioni di crescita, per vivere le scelte con più consapevolezza.",
     "L'oroscopo evolutivo legge il cielo di nascita come il progetto che la tua anima ha scelto prima di incarnarsi: non un destino scritto, ma la direzione che sei qui per abitare. Più che prevedere eventi, il tema natale diventa la mappa di questo progetto: aiuta a riconoscere le tue inclinazioni, i blocchi ricorrenti e le direzioni di crescita, per vivere le scelte con più consapevolezza."),
    ("L'oroscopo classico, come quello dei giornali, parla del segno solare e cerca di prevedere cosa accadrà. L'oroscopo evolutivo studia il tuo tema natale completo, calcolato su data, ora e luogo di nascita, e si concentra su chi sei e su come puoi crescere, non su cosa ti succederà.",
     "L'oroscopo classico, come quello dei giornali, parla del segno solare e cerca di prevedere cosa accadrà. L'oroscopo evolutivo studia il tuo tema natale completo, calcolato su data, ora e luogo di nascita, e lo legge come il progetto della tua anima: si concentra su chi sei, sulle tue inclinazioni e su come puoi crescere, non su cosa ti succederà."),
]


def _update_faq_progetto_animico():
    try:
        if not _first_time("faq_progetto_animico"):
            return
        for old, new in FAQ_PROGETTO_ANIMICO:
            for row in AeoPhrase.query.filter_by(answer=old).all():
                row.answer = new
        db.session.commit()
    except Exception:
        db.session.rollback()


# ---------------------------------------------------------------- SEO: descrizione oroscopo evolutivo
# Aggiorna una sola volta la meta description della pagina, solo se nel pannello è ancora quella originale.
SEO_OROSCOPO_OLD = "Oroscopo evolutivo: la lettura del tema natale come mappa di potenzialità e schemi interiori. Servono data, ora e luogo di nascita. Anche online."
SEO_OROSCOPO_NEW = "Oroscopo evolutivo: il tema natale letto come progetto della tua anima, per riconoscere le tue inclinazioni. Servono data, ora e luogo di nascita. Anche online."


def _update_seo_oroscopo():
    try:
        if not _first_time("seo_oroscopo_progetto_animico"):
            return
        row = PageSEO.query.filter_by(slug="percorsi/oroscopo-evolutivo").first()
        if row and row.meta_description in ("", SEO_OROSCOPO_OLD):
            row.meta_description = SEO_OROSCOPO_NEW
        db.session.commit()
    except Exception:
        db.session.rollback()


# ---------------------------------------------------------------- massaggio psicosomatico: "Prossimamente"
# Aggiorna una sola volta FAQ e SEO già salvati nel database, solo se sono ancora i testi originali
# (se Dalia li ha già cambiati dal pannello, restano come li ha scritti lei).
FAQ_MASSAGGIO_PROSSIMAMENTE = [
    [
        "No. Il massaggio psicosomatico è una pratica di benessere che usa un tocco consapevole per aiutarti a percepire e sciogliere le tensioni legate alle emozioni. Non è un trattamento sanitario o fisioterapico: in presenza di dolori, patologie o disturbi è necessario rivolgersi prima al proprio medico.",
        "No. Il massaggio psicosomatico, disponibile prossimamente, è una pratica di benessere che usa un tocco consapevole per aiutarti a percepire e sciogliere le tensioni legate alle emozioni. Non è un trattamento sanitario o fisioterapico: in presenza di dolori, patologie o disturbi è necessario rivolgersi prima al proprio medico."
    ],
    [
        "Non serve saperlo in anticipo. Nel primo contatto Dalia ascolta cosa stai vivendo e cosa cerchi, e insieme individuate la pratica più adatta: la lettura del tema natale per fare chiarezza, la meditazione per ritrovare calma, il percorso individuale per un cambiamento profondo, il massaggio per ripartire dal corpo.",
        "Non serve saperlo in anticipo. Nel primo contatto Dalia ascolta cosa stai vivendo e cosa cerchi, e insieme individuate la pratica più adatta: la lettura del tema natale per fare chiarezza, la meditazione per ritrovare calma, il percorso individuale per un cambiamento profondo, e, prossimamente, il massaggio per ripartire dal corpo."
    ],
    [
        "La lettura dell'oroscopo evolutivo e i percorsi individuali di consapevolezza si prestano anche all'incontro online, in videochiamata, ovunque tu sia in Italia. Il massaggio psicosomatico si svolge invece solo in presenza. Le modalità disponibili si concordano al momento della prenotazione.",
        "La lettura dell'oroscopo evolutivo e i percorsi individuali di consapevolezza si prestano anche all'incontro online, in videochiamata, ovunque tu sia in Italia. Il massaggio psicosomatico, disponibile prossimamente, si svolgerà invece solo in presenza. Le modalità disponibili si concordano al momento della prenotazione."
    ]
]

SEO_MASSAGGIO_PROSSIMAMENTE = [
    [
        "home",
        "Dalia Giubilei – Operatrice Olistica | Oroscopo Evolutivo",
        "Dalia Giubilei – Operatrice Olistica | Oroscopo Evolutivo",
        "Operatrice olistica: oroscopo evolutivo, meditazioni guidate, percorsi di crescita personale e massaggio psicosomatico per il tuo benessere olistico.",
        "Operatrice olistica: oroscopo evolutivo, meditazioni guidate, percorsi di crescita personale e, prossimamente, massaggio psicosomatico per il tuo benessere olistico."
    ],
    [
        "percorsi",
        "Pratiche e Percorsi | Oroscopo evolutivo e meditazione – Daliamae",
        "Pratiche e Percorsi | Oroscopo evolutivo e meditazione – Daliamae",
        "Oroscopo evolutivo, meditazioni guidate, percorsi individuali di crescita personale e massaggio psicosomatico: quattro strade per tornare al tuo centro.",
        "Oroscopo evolutivo, meditazioni guidate, percorsi individuali di crescita personale e, prossimamente, massaggio psicosomatico: quattro strade per tornare al tuo centro."
    ],
    [
        "percorsi/massaggio-psicosomatico",
        "Massaggio psicosomatico | Tocco consapevole – Daliamae",
        "Massaggio psicosomatico (prossimamente) – Daliamae",
        "Massaggio psicosomatico: un tocco consapevole per percepire e sciogliere le tensioni legate alle emozioni. Pratica di benessere, non sanitaria.",
        "Prossimamente: massaggio psicosomatico, un tocco consapevole per percepire e sciogliere le tensioni legate alle emozioni. Pratica di benessere, non sanitaria."
    ]
]


def _update_massaggio_prossimamente():
    try:
        if not _first_time("massaggio_prossimamente"):
            return
        for old, new in FAQ_MASSAGGIO_PROSSIMAMENTE:
            for row in AeoPhrase.query.filter_by(answer=old).all():
                row.answer = new
        for slug, old_t, new_t, old_d, new_d in SEO_MASSAGGIO_PROSSIMAMENTE:
            row = PageSEO.query.filter_by(slug=slug).first()
            if not row:
                continue
            if row.title in ("", old_t):
                row.title = new_t
            if row.meta_description in ("", old_d):
                row.meta_description = new_d
        db.session.commit()
    except Exception:
        db.session.rollback()


# ---------------------------------------------------------------- titolo dell'articolo sulla parabola dei talenti
# Aggiorna una sola volta titolo e meta title, solo se sono ancora quelli della prima pubblicazione.
def _update_titolo_talenti():
    try:
        if not _first_time("titolo_talenti_luna"):
            return
        from models import Post
        row = Post.query.filter_by(slug="parabola-dei-talenti-non-nascondere-il-tuo-talento").first()
        if row:
            if row.title == "La parabola dei talenti: non nascondere il tuo talento":
                row.title = "Non guardare il dito, destinazione Luna"
            if row.meta_title in ("", "La parabola dei talenti: non nascondere il tuo talento – Daliamae"):
                row.meta_title = "Non guardare il dito, destinazione Luna – La parabola dei talenti | Daliamae"
        db.session.commit()
    except Exception:
        db.session.rollback()


# ---------------------------------------------------------------- articolo «Non guardare il dito»: niente «parabola»
# Una sola volta: nuovo indirizzo, testi SEO e descrizione del video senza riferimenti religiosi
# (solo i campi ancora uguali a quelli della prima pubblicazione).
TALENTI_OLD = dict(
    lead=("Una parabola antica che parla di noi, oggi: della paura che ci spinge a nascondere proprio ciò che siamo venuti a portare.",),
    meta_title=("", "La parabola dei talenti: non nascondere il tuo talento – Daliamae",
                "Non guardare il dito, destinazione Luna – La parabola dei talenti | Daliamae"),
    meta_description=("", "La parabola dei talenti (Matteo 25) riletta per la crescita personale: il tuo talento ti è stato affidato, è sacro e va onorato. Non nasconderlo per paura."),
    keywords=("", "parabola dei talenti, Matteo 25, talento, crescita personale, crescita spirituale, paura, autenticità, Daliamae"),
    title=("La parabola dei talenti: non nascondere il tuo talento",),
)


def _update_talenti_senza_parabola():
    try:
        if not _first_time("talenti_senza_parabola"):
            db.session.commit()
            return
        from models import Post
        new = next(p for p in POSTS if p["slug"] == "non-guardare-il-dito-destinazione-luna")
        row = Post.query.filter_by(slug="parabola-dei-talenti-non-nascondere-il-tuo-talento").first()
        if row and not Post.query.filter_by(slug=new["slug"]).first():
            row.slug = new["slug"]
            for field, olds in TALENTI_OLD.items():
                if getattr(row, field) in olds:
                    setattr(row, field, new[field])
            # l'articolo con il nuovo indirizzo esiste già: non va reinserito
            db.session.add(Setting(key="seeded_post_" + new["slug"], value="1"))
        v = Video.query.filter_by(file="video/pillole-ep1-talento.mp4").first()
        if v and v.description.startswith("Dalla parabola dei talenti"):
            v.description = next(x for x in VIDEOS if x["key"] == "pillole-ep1-talento")["description"]
        db.session.commit()
    except Exception:
        db.session.rollback()


# ---------------------------------------------------------------- articolo «Non guardare il dito»: SEO con «parabola dei talenti»
# Nel testo visibile niente «parabola», ma per Google title, description e parole chiave la citano.
def _update_talenti_seo_parabola():
    try:
        if not _first_time("talenti_seo_parabola"):
            return
        from models import Post
        new = next(p for p in POSTS if p["slug"] == "non-guardare-il-dito-destinazione-luna")
        row = Post.query.filter_by(slug=new["slug"]).first()
        if row:
            for field, old in (("meta_title", 'Non guardare il dito, destinazione Luna – Daliamae'), ("meta_description", 'Il tuo talento non è tuo: ti è stato affidato. È sacro e va onorato. Una riflessione di crescita personale sulla paura che ci spinge a nasconderci.'), ("keywords", 'talento, non nascondere il tuo talento, crescita personale, crescita spirituale, paura, autenticità, coraggio di essere se stessi, Daliamae')):
                if getattr(row, field) in ("", old):
                    setattr(row, field, new[field])
        db.session.commit()
    except Exception:
        db.session.rollback()


# ---------------------------------------------------------------- descrizioni Google più corte (home e Pratiche e percorsi)
# Con «prossimamente» superavano i 160 caratteri e il pannello le segnalava come lunghe.
# Aggiorna una sola volta, solo se nel database c'è ancora il testo lungo.
DESCRIZIONI_CORTE = [
    ("home",
     "Operatrice olistica: oroscopo evolutivo, meditazioni guidate, percorsi di crescita personale e, prossimamente, massaggio psicosomatico per il tuo benessere olistico.",
     "Operatrice olistica: oroscopo evolutivo, meditazioni guidate e percorsi di crescita personale. Prossimamente anche massaggio psicosomatico."),
    ("percorsi",
     "Oroscopo evolutivo, meditazioni guidate, percorsi individuali di crescita personale e, prossimamente, massaggio psicosomatico: quattro strade per tornare al tuo centro.",
     "Oroscopo evolutivo, meditazioni guidate, percorsi di crescita personale e, prossimamente, massaggio psicosomatico: quattro strade verso il tuo centro."),
]


def _update_descrizioni_corte():
    try:
        if not _first_time("descrizioni_corte"):
            return
        for slug, old, new in DESCRIZIONI_CORTE:
            row = PageSEO.query.filter_by(slug=slug).first()
            if row and row.meta_description in ("", old):
                row.meta_description = new
        db.session.commit()
    except Exception:
        db.session.rollback()


# ---------------------------------------------------------------- pagina Prenota: la aggiunge alle «SEO delle pagine» del pannello
def _add_pagina_prenota():
    try:
        if not _first_time("pagina_prenota") or PageSEO.query.filter_by(slug="prenota").first():
            return
        label, title, desc, kw = PAGE_DEFAULTS["prenota"]
        db.session.add(PageSEO(slug="prenota", label=label, title=title, meta_description=desc, keywords=kw))
        db.session.commit()
    except Exception:
        db.session.rollback()


# ---------------------------------------------------------------- blog: il link al colloquio gratuito porta alla pagina Prenota
# Corregge una sola volta gli articoli già pubblicati, solo dove c'è ancora il vecchio link a Contatti.
COLLOQUIO_LINK_OLD = '<a href="/contatti?pratica=Percorso+1%3A1">Scrivimi</a>: il primo incontro orientativo è completamente gratuito.'
COLLOQUIO_LINK_NEW = '<a href="/prenota">Prenota qui</a> il primo incontro orientativo: è completamente gratuito.'


def _link_colloquio_blog():
    try:
        if not _first_time("link_colloquio_blog"):
            return
        from models import Post
        for row in Post.query.all():
            if row.body_html and COLLOQUIO_LINK_OLD in row.body_html:
                row.body_html = row.body_html.replace(COLLOQUIO_LINK_OLD, COLLOQUIO_LINK_NEW)
        db.session.commit()
    except Exception:
        db.session.rollback()


# ---------------------------------------------------------------- articolo su casa Cupiello: quattro immagini nel testo
# Inserisce una sola volta le immagini vicino ai titoli. Se Dalia ha cambiato o tolto un titolo dal pannello, quel punto viene saltato.
def _fig(name, alt, caption):
    return ('<figure class="post-fig">\n  <img src="/static/img/blog/%s" alt="%s" loading="lazy" width="1400" height="787">\n'
            '  <figcaption>%s</figcaption>\n</figure>' % (name, alt, caption))


CUPIELLO_FIGURE = [       # (testo di riferimento, immagine, True = dopo il testo / False = prima)
    ("<h2>Atto secondo: le due lettere</h2>",
     _fig("cupiello-atto-secondo-lettere.jpg",
          "Acquerello: sul tavolo una letterina di Natale con le stelline copre una busta sigillata, accanto a una candela e ai Re Magi",
          "La forma sopra, la sostanza sotto."), True),
    ("<h3>I Re Magi</h3>",
     _fig("cupiello-re-magi.jpg",
          "Acquerello: l'uomo di cartone con una corona dorata accanto ai tre Re Magi, davanti al presepe",
          "Per una sera ne indossa i panni."), True),
    ("<h2>Atto terzo: il rifugio</h2>",
     _fig("cupiello-atto-terzo-rifugio.jpg",
          "Acquerello: di notte l'uomo di cartone è piccolo come il pastore, davanti alla capanna illuminata",
          "Piccolo come i suoi pastori, davanti alla mangiatoia."), True),
    ("<p>Non guardare il dito, destinazione Luna.</p>",
     _fig("cupiello-luna.jpg",
          "Acquerello: dalla finestra la luna piena e una stella sul Vesuvio e sui tetti di Napoli",
          "Il cielo sopra casa Cupiello."), False),
]


def _con_immagini_cupiello(body):
    for anchor, fig, after in CUPIELLO_FIGURE:
        if body.count(anchor) == 1 and fig not in body:
            body = body.replace(anchor, anchor + "\n\n" + fig if after else fig + "\n\n" + anchor)
    return body


def _immagini_cupiello():
    try:
        if not _first_time("immagini_cupiello"):
            return
        from models import Post
        row = Post.query.filter_by(slug="natale-in-casa-cupiello-significato").first()
        if row and row.body_html:
            row.body_html = _con_immagini_cupiello(row.body_html)
        db.session.commit()
    except Exception:
        db.session.rollback()
