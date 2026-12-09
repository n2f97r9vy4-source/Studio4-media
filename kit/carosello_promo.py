#!/usr/bin/env python3
"""Versione per Instagram e Facebook di una PROMOZIONE a prezzo scontato (nata il 5/12/2026 per Turbo Root WG, sacco da 20 kg).

Uso:  python3 kit/carosello_promo.py kit/promo/<id>.json
Esce, in kit/promo/<id>_meta/:
  <id>_meta_1.jpg ... _5.jpg   carosello 1080x1350 (su Instagram carosello, su Facebook album di foto)
  <id>_meta_storia.jpg         storia 1080x1920, con lo spazio vuoto per l'adesivo del link a WhatsApp
  <id>_meta_didascalia.txt     didascalia (Instagram e Facebook) e riga col link da aggiungere solo su Facebook

Legge la stessa specifica del video (kit/video_promo.py): prezzi, IVA, scadenza, condizione di pagamento, bollino e contatto
vengono dai campi "prezzo", "gancio" e "chiusura" del video, quindi una correzione fatta li' vale anche qui.
In piu' usa la sezione "meta":
  copertina   tag, titolo (<br>, <em>, <small> come nel video), nome, sub, voci[] (righe con la spunta), cta, scorri
  slide[]     da 1 a 3 slide del kit (tipi di kit/s4kit.py: sapevi, schede, dose, grande, elenco...); una deve essere "sapevi"
              (nei testi <span class='nb'>...</span> tiene insieme un intervallo, es. 1,5–2 kg; <i class='el'>P</i> fa l'icona di una scheda)
  chiusura    tag (il resto viene da "chiusura" del video)
  storia      titolo, etichetta, cta, numero
  didascalia  testo per Instagram e Facebook (massimo 5 hashtag: e' il limite di Instagram da dicembre 2025)
  facebook_riga   riga da aggiungere solo su Facebook, con il link wa.me (su Instagram i link in didascalia non si toccano)

Le cinque immagini:
  1 copertina con l'offerta intera (titolo, sacco, bollino, prezzo, scadenza, condizione, contatto): molti vedono solo la prima.
    Il bollino qui non ha il nastro con la scadenza (gancio.nastro): la scadenza e' gia' in testa al riquadro del prezzo.
    Titolo, prodotto e prezzo stanno nel quadrato centrale (da 135 a 1215 px in altezza): e' la parte che resta
    quando un'anteprima viene ritagliata al centro.
  2-4 le slide del kit, nello stile dei caroselli gia' pubblicati (una e' "Lo sapevi?")
  5 come averlo: prezzo, contatto WhatsApp, banco, spedizione, scadenza, condizione, frase obbligatoria
Stile: quello del kit (kit/s4kit.py: sfondo, logo, Poppins, colore del prodotto); arancio Studio 4 solo per l'offerta.
Le immagini le fa kit/render_slides.js con il Playwright di Node.

REGOLA: prezzi e promozioni si pubblicano solo con l'ok scritto di Valerio (campo "ok_prezzo" della specifica).
I controlli del video valgono anche qui; in piu' si controllano i testi della sezione "meta".
"""
import sys, json, re, subprocess, shutil
from pathlib import Path

KIT = Path(__file__).resolve().parent
REPO = KIT.parent
sys.path.insert(0, str(KIT))
import s4kit            # noqa: E402  (stile, slide del kit, frase obbligatoria, elenchi dei controlli)
import video_promo as vp  # noqa: E402  (controlli sui prezzi, colori dell'offerta, ambiente di Node)

esc, euro, num = vp.esc, vp.euro, vp.num
MAX_SLIDE = 5          # Valerio: caroselli di prodotto di 5 slide al massimo
MAX_DIDASCALIA = 2200  # caratteri accettati da Instagram


# ------------------------------------------------------------------ controlli
def controlla_meta(sp):
    err = vp.controlla(sp)
    m = sp.get("meta")
    if not m:
        return err + ["manca la sezione 'meta' (copertina, slide, chiusura, storia, didascalia)"]
    pr, ch = sp["prezzo"], sp["chiusura"]
    slide = m.get("slide", [])
    if not 1 <= len(slide) <= MAX_SLIDE - 2:
        err.append(f"meta.slide: servono da 1 a {MAX_SLIDE - 2} slide (con copertina e chiusura il carosello arriva a {MAX_SLIDE})")
    for s in slide:
        if s.get("tipo") not in s4kit.SLIDE:
            err.append(f"meta.slide: tipo sconosciuto '{s.get('tipo')}' (disponibili: {', '.join(s4kit.SLIDE)})")
    if not any(s.get("tipo") == "sapevi" for s in slide):
        err.append("meta.slide: manca la slide 'Lo sapevi?' (tipo 'sapevi')")
    testi = {k: m.get(k) for k in ("copertina", "slide", "chiusura", "storia", "didascalia", "facebook_riga")}
    piatto = s4kit.testo_piatto(testi)
    low = piatto.lower()
    prodotti = json.loads((KIT / "prodotti.json").read_text())
    nomi = " ".join(prodotti[p]["nome"].lower() for p in prodotti)
    for p in s4kit.PRODUTTORI:
        if s4kit._parola(p, low) and not s4kit._parola(p, nomi):
            err.append(f"meta: nome di produttore nel testo: '{p}'")
    for p in s4kit.ASSOLUTE:
        if s4kit._parola(p, low):
            err.append(f"meta: linguaggio assoluto vietato: '{p}'")
    for p, msg in s4kit.PAROLE_NO.items():
        if s4kit._parola(p, low):
            err.append("meta: " + msg)
    for p in s4kit.BANALI:
        if p in low:
            err.append(f"meta: consiglio banale da togliere: '{p}'")
    for p in ("gratis", "omaggio", "saldi"):
        if s4kit._parola(p, low):
            err.append(f"meta: parola da non usare in una promozione Studio 4: '{p}'")
    if sp.get("prodotto") in prodotti:
        ammesse = {s4kit._norm_dose(d) for d in prodotti[sp["prodotto"]].get("dosi", [])}
        for d in s4kit.RE_DOSE.findall(piatto):
            if s4kit._norm_dose(d) not in ammesse:
                err.append(f"meta: dose '{d.strip()}' non registrata in kit/prodotti.json per '{sp['prodotto']}'")
    dida = m.get("didascalia", "")
    prima, ora, diff = num(pr["prima"]), num(pr["ora"]), num(pr["prima"] - pr["ora"])
    for cosa, n in (("il prezzo di prima", prima), ("il prezzo in offerta", ora), ("il risparmio", diff)):
        if not vp.c_e(n, dida):
            err.append(f"meta.didascalia: manca {cosa}: {n} €")
    if pr.get("iva_perc") and not re.search(rf"iva\s+(al\s+)?{re.escape(num(pr['iva_perc']))}\s*%", dida, re.I):
        err.append(f"meta.didascalia: non dice l'IVA al {num(pr['iva_perc'])}%")
    if pr.get("iva_inclusa"):
        # prezzi IVA inclusa (Valerio, 7/12/2026): nessun "+ IVA" o "piu' IVA" nei testi del post, e dove c'e' un prezzo si dice "IVA inclusa"
        m_iva = vp.RE_PIU_IVA.search(low)
        if m_iva:
            err.append(f"meta: '{m_iva.group(0)}' nel testo ma i prezzi sono IVA inclusa")
        if not re.search(r"iva\s+inclusa", dida, re.I):
            err.append("meta.didascalia: non dice 'IVA inclusa'")
        for s in slide:
            t = s4kit.testo_piatto(s)
            if s.get("tipo") == "dose" and "€" in t and not re.search(r"iva\s+inclusa", t, re.I):
                err.append("meta.slide: la slide della dose parla di euro ma non dice 'IVA inclusa'")
    for campo in ("condizione",):
        if ch.get(campo) and ch[campo] not in dida:
            err.append(f"meta.didascalia: manca la condizione dell'offerta ('{ch[campo]}')")
    tag = re.findall(r"#\w+", dida)
    if len(tag) > 5:
        err.append(f"meta.didascalia: {len(tag)} hashtag (Instagram ne accetta al massimo 5)")
    if "#studio4srl" not in tag:
        err.append("meta.didascalia: manca #studio4srl tra gli hashtag")
    if s4kit.DISC not in dida:
        err.append("meta.didascalia: manca la frase obbligatoria")
    if len(dida) > MAX_DIDASCALIA:
        err.append(f"meta.didascalia: {len(dida)} caratteri (Instagram ne accetta {MAX_DIDASCALIA})")
    # il link di WhatsApp deve portare allo stesso numero scritto nelle immagini
    cifre = re.sub(r"\D", "", ch.get("cta2", ""))
    riga = m.get("facebook_riga", "")
    if riga:
        wa = re.search(r"https://wa\.me/(\d+)", riga)
        if not wa:
            err.append("meta.facebook_riga: manca il link https://wa.me/<numero>")
        elif not cifre or not wa.group(1).endswith(cifre):
            err.append(f"meta.facebook_riga: il link porta al numero {wa.group(1)}, nelle immagini c'e' {ch.get('cta2', '')}")
    for dove, testo in (("copertina.cta", m.get("copertina", {}).get("cta", "")), ("storia.numero", m.get("storia", {}).get("numero", ""))):
        if cifre and cifre not in re.sub(r"\D", "", testo):
            err.append(f"meta.{dove}: non dice il numero di 'chiusura.cta2' ({ch.get('cta2', '')})")
    return err


# ------------------------------------------------------------------ pagine
CSS_PROMO = """
.s sub{font-size:62%;vertical-align:baseline;position:relative;top:.28em;letter-spacing:0}
.pa{position:absolute}
.nb{white-space:nowrap}
.el{display:inline-flex;width:66px;height:66px;border-radius:18px;background:var(--hl);color:var(--dark);font-style:normal;font-weight:700;font-size:32px;
 align-items:center;justify-content:center;letter-spacing:-.5px}
.iva{display:inline-block;font-size:.3em;letter-spacing:0;margin-left:.2em;font-weight:700;white-space:nowrap;line-height:1}
.iva .o{display:block;text-align:left}
/* 1 · copertina con l'offerta */
.pt{left:80px;top:146px;width:920px;font-size:86px;font-weight:700;line-height:1.04;letter-spacing:-2.8px}
.pt small{display:block;font-size:.62em;line-height:1.1;letter-spacing:-1.4px;margin-top:.24em}
.pn{left:80px;top:446px;font-size:64px;font-weight:700;letter-spacing:-1.6px;white-space:nowrap}
.ps{left:82px;top:536px;font-size:27px;font-weight:700;color:var(--acc);white-space:nowrap}
.pv{left:80px;top:596px;display:flex;flex-direction:column;gap:14px;align-items:flex-start}
.pv div{background:#fff;border-radius:24px;padding:13px 24px;font-size:28px;font-weight:700;line-height:1.2;white-space:nowrap;
 box-shadow:0 10px 28px rgba(0,0,0,.08)}
.pv b{color:var(--acc);margin-right:12px}
.pci{left:643px;top:462px;width:300px;height:300px;border-radius:50%;background:var(--acc)}
.psk{left:672px;top:404px;height:400px;filter:drop-shadow(0 18px 24px rgba(0,0,0,.30))}
.pst{left:824px;top:364px;width:184px;height:184px;border-radius:50%;background:var(--pr);color:#fff;display:flex;flex-direction:column;align-items:center;
 justify-content:center;text-align:center;border:6px solid #fff;box-shadow:0 14px 30px rgba(110,35,10,.36);transform:rotate(8deg)}
.pst .a{font-size:17px;font-weight:700;letter-spacing:3px;margin-top:4px}
.pst .b{font-size:57px;font-weight:700;letter-spacing:-2px;line-height:1.08;white-space:nowrap}
.pst .c{font-size:15px;font-weight:700}
.ppx{left:80px;top:816px;width:920px;height:392px;background:var(--dark);border-radius:42px;color:#fff}
.ppx .l{position:absolute;left:46px;top:30px;font-size:21px;font-weight:700;letter-spacing:3.4px;color:var(--hl);text-transform:uppercase;white-space:nowrap}
.ppx .old{position:absolute;left:48px;top:64px;font-size:56px;font-weight:500;color:rgba(255,255,255,.86);white-space:nowrap}
.ppx .old i{position:absolute;left:-9px;top:50%;width:112%;height:6px;margin-top:-2px;border-radius:3px;background:var(--pr);transform:rotate(-7deg);transform-origin:left center}
.ppx .save{position:absolute;right:42px;top:68px;background:var(--pr);color:#fff;font-size:31px;font-weight:700;padding:13px 28px;border-radius:40px;white-space:nowrap}
.ppx .new{position:absolute;left:42px;top:140px;font-size:168px;font-weight:700;line-height:1;letter-spacing:-5px;white-space:nowrap}
.ppx .new .iva{color:var(--hl)}
.ppx .kg{position:absolute;left:48px;top:302px;font-size:28px;font-weight:500;color:var(--hl);white-space:nowrap}
.ppx .cond{position:absolute;left:48px;top:340px;font-size:25px;font-weight:700;color:#fff;white-space:nowrap}
.pcta{left:80px;top:1230px;background:var(--s4);color:#fff;font-size:33px;font-weight:700;padding:19px 34px;border-radius:44px;white-space:nowrap;
 box-shadow:0 12px 28px rgba(15,90,45,.26)}
.psw{right:80px;top:1252px;font-size:29px;font-weight:700;color:var(--acc);white-space:nowrap}
/* 5 · come averlo */
.esk{left:84px;top:150px;height:510px;filter:drop-shadow(0 18px 24px rgba(0,0,0,.28))}
.en{left:440px;top:176px;font-size:62px;font-weight:700;letter-spacing:-1.5px;white-space:nowrap}
.es{left:442px;top:260px;font-size:33px;font-weight:700;color:var(--acc);white-space:nowrap}
.ep{left:432px;top:314px;font-size:140px;font-weight:700;letter-spacing:-5px;line-height:1.05;color:var(--pr);white-space:nowrap}
.ep .iva{color:var(--dark)}
.ei{left:442px;top:492px;font-size:36px;font-weight:500;color:var(--dark);opacity:.78;white-space:nowrap}
.ei s{position:relative;text-decoration:none;font-weight:700;margin-left:6px}
.ei s:after{content:"";position:absolute;left:-6px;right:-6px;top:52%;height:5px;border-radius:3px;background:var(--pr);transform:rotate(-7deg)}
.ecta{left:80px;top:706px;width:920px;height:200px;background:var(--s4);border-radius:46px;color:#fff;display:flex;flex-direction:column;align-items:center;
 justify-content:center;box-shadow:0 16px 40px rgba(15,90,45,.28)}
.ecta .a{font-size:37px;font-weight:700}
.ecta .b{font-size:74px;font-weight:700;letter-spacing:-1px;line-height:1.1}
.eb{left:80px;top:946px;width:920px;font-size:37px;font-weight:700;line-height:1.22;letter-spacing:-.5px}
.esp{left:80px;top:1006px;font-size:33px;font-weight:700;color:var(--dark);opacity:.72;white-space:nowrap}
.ev{left:80px;top:1078px;font-size:28px;font-weight:700;color:var(--pr);white-space:nowrap}
.ec{left:80px;top:1124px;font-size:28px;font-weight:700;color:var(--pr);white-space:nowrap}
.edisc{left:80px;right:80px;bottom:50px}
"""

# testi su una riga che si stringono se non entrano, poi la regola del kit per le slide del kit, poi il controllo dei bordi
JS_ADATTA = """
window.__adatta = () => {
  const strette = [];
  document.querySelectorAll('[data-maxw]').forEach(el => {
    const base = parseFloat(getComputedStyle(el).fontSize), w = el.scrollWidth, m = parseFloat(el.dataset.maxw);
    if (w > m) { el.style.fontSize = (base * m / w) + 'px'; strette.push([el.className, Math.round(100 * m / w) / 100]); }
  });
  const fit = (%%JS_FIT%%)();
  const fuori = [];
  document.querySelectorAll('[data-in]').forEach(el => {
    const c = el.closest(el.dataset.in); if (!c) return;
    const a = el.getBoundingClientRect(), b = c.getBoundingClientRect(), mg = parseFloat(el.dataset.mg || '0');
    const d = Math.max(b.left + mg - a.left, a.right - (b.right - mg), b.top - a.top, a.bottom - b.bottom);
    if (d > 1) fuori.push([el.className, Math.round(d)]);
  });
  return { fit, strette, fuori };
};
"""


def _vars(sp):
    a, d, b1, b2, hl = s4kit._pal(sp.get("colore", "studio4"))
    return f"--acc:{a};--dark:{d};--bg1:{b1};--bg2:{b2};--hl:{hl};--pr:{vp.ARANCIO};--s4:{vp.VERDE}"


def _foto(sp):
    foto = (REPO / sp["foto"]).resolve()
    if not foto.exists():
        raise SystemExit(f"foto non trovata: {foto}")
    return foto.as_uri()


def _testa(tag, n, tot):
    return (f'<div class="tag"><span class="dot"></span>{esc(tag)}</div>'
            f'<img class="logo" src="{s4kit.LOGO.as_uri()}"><div class="num">{n}/{tot}</div>')


def html_carosello(sp):
    m, pr, g, ch = sp["meta"], sp["prezzo"], sp["gancio"], sp["chiusura"]
    cv, slide = m["copertina"], m["slide"]
    tot = len(slide) + 2
    var, foto = _vars(sp), _foto(sp)
    iva = f'<span class="iva">{vp.iva_html(pr)}</span>' if pr.get("iva") else ""
    out = []
    # 1 · copertina con l'offerta
    voci = "".join(f'<div data-maxw="540"><b>✓</b>{v}</div>' for v in cv.get("voci", []))
    cond = f'<div class="cond" data-maxw="824">{esc(pr["condizione"])}</div>' if pr.get("condizione") else ""
    out.append(
        f'<div class="s" style="{var}">{_testa(cv["tag"], 1, tot)}'
        f'<div class="pa pt" data-in=".s" data-mg="80">{cv["titolo"]}</div>'
        f'<div class="pa pn" data-maxw="545">{esc(cv["nome"])}</div><div class="pa ps" data-maxw="545">{esc(cv["sub"])}</div><div class="pa pv">{voci}</div>'
        f'<div class="pa pci"></div><img class="pa psk" src="{foto}">'
        f'<div class="pa pst"><span class="a">{esc(g["bollino"][0])}</span><span class="b">−{esc(euro(pr["prima"] - pr["ora"]))}</span>'
        f'<span class="c">{esc(g["bollino"][1])}</span></div>'
        f'<div class="pa ppx"><div class="l">{esc(pr["etichetta"])}</div><div class="old">{esc(euro(pr["prima"]))}<i></i></div>'
        f'<div class="save">{esc(pr["risparmio"])}</div><div class="new" data-in=".ppx" data-mg="40">{esc(euro(pr["ora"]))}{iva}</div>'
        f'<div class="kg" data-maxw="824">{esc(pr.get("al_kg", ""))}</div>{cond}</div>'
        f'<div class="pa pcta" data-maxw="{760 if cv.get("scorri") else 920}">{esc(cv["cta"])}</div>'
        + (f'<div class="pa psw">{esc(cv["scorri"])}</div>' if cv.get("scorri") else "") + "</div>")
    # 2-4 · slide del kit, con le stesse cornici di s4kit.html_carosello
    for i, s in enumerate(slide):
        tag = s.get("tag", s4kit.TAG_DEFAULT[s["tipo"]])
        fonte = s.get("fonte", "").strip()
        out.append(
            f'<div class="s" style="{var}">{_testa(tag, i + 2, tot)}'
            f'<div class="col"><div class="fit fitbox" data-min="0.78" data-max="1.22"><div class="zz">{s4kit.SLIDE[s["tipo"]](s)}</div></div>'
            f'<div class="disc">{esc(fonte) + " " if fonte else ""}{s4kit.DISC}</div></div></div>')
    # 5 · come averlo
    cond = f'<div class="pa ec" data-maxw="920">{esc(ch["condizione"])}</div>' if ch.get("condizione") else ""
    out.append(
        f'<div class="s" style="{var}">{_testa(m["chiusura"]["tag"], tot, tot)}'
        f'<img class="pa esk" src="{foto}"><div class="pa en" data-maxw="560">{esc(ch["nome"])}</div><div class="pa es">{esc(ch["sub"])}</div>'
        f'<div class="pa ep" data-in=".s" data-mg="80">{esc(euro(pr["ora"]))}{iva}</div>'
        f'<div class="pa ei">{esc(ch["invece"])} <s>{esc(euro(pr["prima"]))}</s></div>'
        f'<div class="pa ecta"><div class="a">{esc(ch["cta1"])}</div><div class="b">{esc(ch["cta2"])}</div></div>'
        f'<div class="pa eb">{ch["banco"]}</div><div class="pa esp" data-maxw="920">{esc(ch["spedizione"])}</div>'
        f'<div class="pa ev" data-maxw="920">{esc(ch.get("validita", ""))}</div>{cond}'
        f'<div class="pa edisc disc">{s4kit.DISC}</div></div>')
    js = JS_ADATTA.replace("%%JS_FIT%%", s4kit.JS_FIT)
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{s4kit.CSS_POST}{CSS_PROMO}</style></head>"
            f"<body>{''.join(out)}<script>{js}</script></body></html>")


CSS_STORIA_PROMO = s4kit.FONT + """
*{margin:0;box-sizing:border-box}
body{width:1080px;height:1920px;position:relative;overflow:hidden;font-family:P,'Noto Color Emoji',sans-serif;color:#fff}
.pa{position:absolute}
.logo{top:60px;right:60px;background:transparent;border-radius:18px;padding:12px 16px;line-height:0}.logo img{width:230px}
h1{left:70px;top:236px;width:940px;font-size:92px;line-height:1.04;font-weight:700;letter-spacing:-2.6px}
h1 em{font-style:normal;color:var(--hl)}
h1 small{display:block;font-size:.62em;line-height:1.1;letter-spacing:-1.4px;margin-top:.24em}
.ci{left:214px;top:596px;width:560px;height:560px;border-radius:50%;background:rgba(255,255,255,.14)}
.sk{left:300px;top:548px;height:640px;filter:drop-shadow(0 26px 30px rgba(0,0,0,.38))}
.st{left:640px;top:570px;width:300px;height:300px;border-radius:50%;background:var(--pr);color:#fff;display:flex;flex-direction:column;align-items:center;
 justify-content:center;text-align:center;border:8px solid #fff;box-shadow:0 18px 38px rgba(0,0,0,.34);transform:rotate(8deg)}
.st .a{font-size:27px;font-weight:700;letter-spacing:4.8px;margin-top:6px}
.st .b{font-size:94px;font-weight:700;letter-spacing:-3px;line-height:1.08;white-space:nowrap}
.st .c{font-size:24px;font-weight:700}
.box{left:70px;top:1222px;width:940px;height:300px;background:rgba(255,255,255,.97);color:var(--dk);border-radius:36px}
.box .lab{position:absolute;left:42px;top:30px;font-size:25px;font-weight:700;color:var(--pr);letter-spacing:2px;text-transform:uppercase;white-space:nowrap}
.box .big{position:absolute;left:38px;top:66px;font-size:140px;font-weight:700;line-height:1.05;letter-spacing:-4.5px;white-space:nowrap}
.box .big .iva{display:inline-block;font-size:.3em;letter-spacing:0;margin-left:.2em;font-weight:700;color:var(--ac);line-height:1}
.box .big .iva .o{display:block;text-align:left}
.box .old{position:absolute;right:44px;top:92px;text-align:right;font-size:30px;font-weight:500;line-height:1.25;opacity:.85}
.box .old s{position:relative;display:block;text-decoration:none;font-size:50px;font-weight:700}
.box .old s:after{content:"";position:absolute;left:-8px;right:-8px;top:52%;height:6px;border-radius:3px;background:var(--pr);transform:rotate(-7deg)}
.box .sm{position:absolute;left:42px;top:232px;font-size:28px;font-weight:700;white-space:nowrap}
.cta{left:70px;top:1556px;width:940px;text-align:center;font-size:44px;font-weight:700;white-space:nowrap}
.cta b{color:var(--hl)}
"""

JS_ADATTA_STORIA = """
window.__adatta = () => {
  const strette = [];
  document.querySelectorAll('[data-maxw]').forEach(el => {
    const base = parseFloat(getComputedStyle(el).fontSize), w = el.scrollWidth, m = parseFloat(el.dataset.maxw);
    if (w > m) { el.style.fontSize = (base * m / w) + 'px'; strette.push([el.className, Math.round(100 * m / w) / 100]); }
  });
  return { fit: [], strette, fuori: [] };
};
"""


def html_storia(sp):
    """Storia nello stile del kit (fondo sfumato nel colore del prodotto, logo bianco senza sfondo). Tutto sta fra 230 e 1600 px:
    sopra e sotto l'app mette i suoi comandi; fra 1610 e 1760 px resta lo spazio vuoto per l'adesivo del link."""
    if sp.get("senza_prezzi"):
        return html_storia_senza_prezzi(sp)
    m, pr, g = sp["meta"], sp["prezzo"], sp["gancio"]
    st = m["storia"]
    a, d, _, _, hl = s4kit._pal(sp.get("colore", "studio4"))
    iva = f'<span class="iva">{vp.iva_html(pr)}</span>' if pr.get("iva") else ""
    cond = f'<div class="sm" data-maxw="856">{esc(pr["condizione"])}</div>' if pr.get("condizione") else ""
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS_STORIA_PROMO}</style></head>"
            f'<body style="background:linear-gradient(170deg,{a},{d});--ac:{a};--dk:{d};--hl:{hl};--pr:{vp.ARANCIO};--s4:{vp.VERDE}">'
            f'<div class="pa logo"><img src="{s4kit.LOGO_BIANCO.as_uri()}"></div><h1 class="pa">{st["titolo"]}</h1>'
            f'<div class="pa ci"></div><img class="pa sk" src="{_foto(sp)}">'
            f'<div class="pa st"><span class="a">{esc(g["bollino"][0])}</span><span class="b">−{esc(euro(pr["prima"] - pr["ora"]))}</span>'
            f'<span class="c">{esc(g["bollino"][1])}</span></div>'
            f'<div class="pa box"><div class="lab" data-maxw="856">{esc(st["etichetta"])}</div>'
            f'<div class="big">{esc(euro(pr["ora"]))}{iva}</div>'
            f'<div class="old">{esc(sp["chiusura"]["invece"])}<s>{esc(euro(pr["prima"]))}</s></div>{cond}</div>'
            f'<div class="pa cta" data-maxw="940">{esc(st["cta"])} <b>{esc(st["numero"])}</b></div>'
            f"<script>{JS_ADATTA_STORIA}</script></body></html>")


def html_storia_senza_prezzi(sp):
    """Storia della 'super offerta' (Valerio, 9/12/2026): nessun prezzo, al posto delle cifre "SUPER OFFERTA".
    Come il video: fondo chiaro sfumato del kit e logo a colori senza sfondo ("Con i loghi uguali al video e senza prezzo")."""
    st, g, o = sp["meta"]["storia"], sp["gancio"], sp["offerta"]
    a, d, b1, b2, hl = s4kit._pal(sp.get("colore", "studio4"))
    cond = f'<div class="sm" data-maxw="856">{esc(o["condizione"])}</div>' if o.get("condizione") else ""
    extra = (".chiaro{color:var(--dk)}.chiaro h1 em{color:var(--ac)}.chiaro .ci{background:var(--ac);opacity:.95}"
             ".chiaro .box{background:var(--dk);color:#fff}.chiaro .box .lab{color:var(--hl)}"
             ".box .big.su{font-size:104px;letter-spacing:-3px;top:62px;color:#fff}"
             ".box .chiedi{position:absolute;left:42px;top:182px;font-size:32px;font-weight:700;white-space:nowrap;background:var(--pr);color:#fff;"
             "padding:6px 22px;border-radius:30px}"
             ".chiaro .box .sm{top:244px;font-size:26px}"
             ".chiaro .cta{background:var(--s4);color:#fff;border-radius:40px;padding:14px 0;top:1538px;font-size:38px;box-shadow:0 14px 34px rgba(15,90,45,.28)}"
             ".chiaro .cta b{color:#fff}")
    return (f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS_STORIA_PROMO}{extra}</style></head>"
            f'<body class="chiaro" style="background:linear-gradient(160deg,{b1} 0%,{b2} 100%);--ac:{a};--dk:{d};--hl:{hl};--pr:{vp.ARANCIO};--s4:{vp.VERDE}">'
            f'<div class="pa logo"><img src="{s4kit.LOGO.as_uri()}"></div><h1 class="pa">{st["titolo"]}</h1>'
            f'<div class="pa ci"></div><img class="pa sk" src="{_foto(sp)}">'
            f'<div class="pa st"><span class="a">{esc(g["bollino"][0])}</span><span class="b">{esc(o["bollino_b"])}</span>'
            f'<span class="c">{esc(g["bollino"][1])}</span></div>'
            f'<div class="pa box"><div class="lab" data-maxw="856">{esc(st["etichetta"])}</div>'
            f'<div class="big su" data-maxw="864">{o["grande"].replace("<br>", " ")}</div>'
            f'<div class="chiedi" data-maxw="856">{esc(o["chiusura_sotto"])}</div>{cond}</div>'
            f'<div class="pa cta" data-maxw="880">{esc(st["cta"])} <b>{esc(st["numero"])}</b></div>'
            f"<script>{JS_ADATTA_STORIA}</script></body></html>")


# ------------------------------------------------------------------ resa
def rendi(html, cartella, prefisso, w, h, selettore):
    from PIL import Image
    pagina = cartella / f"{prefisso}.html"
    s4kit.controlla_logo(html)
    pagina.write_text(html, encoding="utf-8")
    r = subprocess.run(["node", str(KIT / "render_slides.js"), str(pagina), str(cartella), prefisso, str(w), str(h), selettore],
                       check=True, capture_output=True, text=True, env=vp.node_env())
    esito = json.loads(r.stdout.strip().splitlines()[-1])
    fatti = []
    for i in range(1, esito["immagini"] + 1):
        png = cartella / f"{prefisso}_{i}.png"
        jpg = png.with_suffix(".jpg")
        Image.open(png).convert("RGB").save(jpg, quality=92)
        png.unlink()
        fatti.append(jpg)
    return fatti, esito["adatta"] or {}


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    spec = Path(sys.argv[1]); sp = json.loads(spec.read_text())
    if sp.get("senza_prezzi"):   # versione senza prezzi: per ora solo la storia (Valerio 9/12/2026)
        err = vp.controlla(sp)
        if "4394" not in sp["meta"]["storia"]["numero"].replace(" ", "") or vp.RE_CIFRA_PREZZO.search(s4kit.testo_piatto(sp["meta"])):
            err.append("storia: numero WhatsApp diverso da 393 666 4394 o cifre di prezzo nel testo")
        if err:
            raise SystemExit("CONTROLLI NON SUPERATI:\n- " + "\n- ".join(err))
        tmp = Path("/tmp/promo_meta_" + sp["id"]); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
        out = spec.parent / f"{sp['id']}_meta"; out.mkdir(exist_ok=True)
        storia, ads = rendi(html_storia(sp), tmp, "s", 1080, 1920, "body")
        for cls, k in ads.get("strette", []):
            print(f"nota: nella storia '{cls}' e' stata stretta (scala {k})")
        print("storia:", shutil.copyfile(storia[0], out / f"{sp['id']}_meta_storia.jpg"))
        return
    err = controlla_meta(sp)
    if err:
        raise SystemExit("CONTROLLI NON SUPERATI:\n- " + "\n- ".join(err))
    tmp = Path("/tmp/promo_meta_" + sp["id"]); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
    out = spec.parent / f"{sp['id']}_meta"; out.mkdir(exist_ok=True)
    problemi = []
    slide, ad = rendi(html_carosello(sp), tmp, "c", 1080, 1350, ".s")
    for n, (ok, k) in enumerate(ad.get("fit", [])):
        if not ok:
            problemi.append(f"slide {n + 2}: troppo testo, non entra nemmeno rimpicciolito. Accorcia.")
        elif k < 0.86:
            print(f"AVVISO slide {n + 2}: testo molto fitto (scala {k}). Meglio accorciare.")
    for cls, px in ad.get("fuori", []):
        problemi.append(f"carosello: '{cls}' esce dal suo spazio di {px} px")
    for cls, k in ad.get("strette", []):
        print(f"nota: nel carosello '{cls}' e' stata stretta (scala {k})")
    storia, ads = rendi(html_storia(sp), tmp, "s", 1080, 1920, "body")
    for cls, k in ads.get("strette", []):
        print(f"nota: nella storia '{cls}' e' stata stretta (scala {k})")
    if problemi:
        raise SystemExit("IMMAGINI DA RIFARE:\n- " + "\n- ".join(problemi))
    fatti = []
    for i, f in enumerate(slide, 1):
        fatti.append(shutil.copyfile(f, out / f"{sp['id']}_meta_{i}.jpg"))
    fatti.append(shutil.copyfile(storia[0], out / f"{sp['id']}_meta_storia.jpg"))
    m = sp["meta"]
    testo = m["didascalia"] + ("\n\n--- Solo su Facebook, aggiungi questa riga dopo il numero di WhatsApp ---\n" + m["facebook_riga"] if m.get("facebook_riga") else "") + "\n"
    (out / f"{sp['id']}_meta_didascalia.txt").write_text(testo, encoding="utf-8")
    print("immagini:", *[str(f) for f in fatti], sep="\n  ")
    n_tag = len(re.findall(r"#\w+", m["didascalia"]))
    print(f"didascalia: {len(m['didascalia'])} caratteri, {n_tag} hashtag")


if __name__ == "__main__":
    main()
