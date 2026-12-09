#!/usr/bin/env python3
"""Video TikTok 1080x1920 per una PROMOZIONE a prezzo scontato (nato il 4/12/2026 per Turbo Root WG, sacco da 20 kg).

Uso:  python3 kit/video_promo.py kit/promo/<id>.json            video intero (circa un minuto di calcolo)
      python3 kit/video_promo.py kit/promo/<id>.json --solo 0,1.2,4.6   solo i fotogrammi di quegli istanti (prova veloce)
Esce: reel_tiktok/<id>_promo_tiktok.mp4 (muto: la musica la mette Valerio dall'app) e kit/promo/<id>_didascalia.txt

Cinque scene, nell'ordine deciso da Valerio (problema, prodotto subito, poi la soluzione):
  A gancio      problema in 3-5 parole gia' nel primo fotogramma + sacco vero + bollino con il risparmio in euro
  B prodotto    nome, confezione e prezzo che scende (prezzo di prima barrato, prezzo in offerta, risparmio, prezzo al kg)
  C come lavora riquadro scuro che spiega come lavora il prodotto + tre titoli d'etichetta. Il riquadro ha due forme:
                lavora.passi (da 2 a 4 coppie [titolo, riga]) con lavora.titolo = spiegazione in righe numerate
                (dal 6/12/2026: Valerio ha fatto togliere il righello, "banner grande e poco utile");
                senza passi = il vecchio "Lo sapevi?" (label, grande, sotto) con il righello (lavora.righello)
  D dose        dose da etichetta e "conto gia' fatto" (quanto copre un sacco, quanto costa su 1.000 m2)
  E chiusura    prezzo ripetuto nell'ultimo fotogramma, contatto WhatsApp, banco, frase obbligatoria
Stile: sfondo chiaro sfumato del kit (colore del prodotto da kit/s4kit.py), logo del kit, Poppins, arancio Studio 4 per l'offerta.
Le animazioni dipendono solo dal tempo (JS render(t)); i fotogrammi li fa kit/render_frames.js con il Playwright di Node.

Gancio: gancio.titolo ha tre righe corte con <br> ed <em>; una riga piu' lunga e piu' piccola si scrive dentro <small>...</small>;
gancio.titolo_px (112 se manca) e' la grandezza del titolo.

Campi che dipendono da cosa dice Valerio (lasciarli vuoti se non l'ha detto, mai inventarli): prezzo.iva ("+ IVA 4%" accanto al prezzo grande),
prezzo.iva_perc (aliquota, es. 4) e prezzo.ivato_testo (es. "IVA inclusa": solo se c'e', sotto "+ IVA 4%" compare il totale IVA inclusa,
che lo script calcola da solo da prezzo.ora; Valerio il 4/12/2026 ha preferito non mostrarlo e scrivere "Pagamento alla consegna"),
prezzo.nota (riga piccola nel riquadro del prezzo, es. "prezzi + IVA 4%"), gancio.nastro (scadenza sotto il bollino), chiusura.validita,
prezzo.condizione e chiusura.condizione (a chi e' riservato il prezzo, es. "Prezzo riservato al pagamento contestuale all'acquisto":
una riga intera in fondo al riquadro del prezzo e una sotto la validita' nell'ultima schermata).
prezzo.iva_inclusa (true se Valerio ha detto che i prezzi sono IVA inclusa, come il 7/12/2026: "Turbo root 164 ivato (scontato) 197 ivato prezzo
normale"): prezzo.iva diventa "IVA inclusa", non si mette iva_perc, i prezzi di prima e ora sono quelli ivati e in nessun testo compare piu' "+ IVA"
o "piu' IVA"; fissa, chiusura.validita, dose.conto.riga4 e didascalia dicono "IVA inclusa".

REGOLA: prezzi e promozioni si pubblicano solo con l'ok scritto di Valerio. La specifica deve avere il campo "ok_prezzo"
con la richiesta scritta (data e parole); senza, lo script si ferma. Gli altri controlli sono quelli del kit
(produttori, parole assolute, consigli banali, dosi registrate in kit/prodotti.json, massimo 5 hashtag con #studio4srl).
"""
import sys, os, json, re, subprocess, shutil, html
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

KIT = Path(__file__).resolve().parent
REPO = KIT.parent
sys.path.insert(0, str(KIT))
import s4kit  # noqa: E402  (colori, frase obbligatoria, elenchi dei controlli)

LOGO = KIT / "assets" / "logo_s4.png"
W, H = 1080, 1920
ARANCIO = "#DF502E"   # arancio Studio 4: solo per gli elementi dell'offerta
VERDE = "#1B9A4B"     # verde Studio 4: pulsante del contatto


def esc(s):
    return html.escape(str(s), quote=False)


def euro(n):
    return f"{n:g}".replace(".", ",") + " €"


def num(n):
    return f"{n:g}".replace(".", ",")


def ivato(prezzo, perc):
    """Prezzo IVA inclusa, al centesimo, scritto all'italiana: ivato(164, 4) -> '170,56'."""
    v = (Decimal(str(prezzo)) * (Decimal(100) + Decimal(str(perc))) / Decimal(100)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{v:.2f}".replace(".", ",")


RE_PIU_IVA = re.compile(r"(?:\+|\bpiù\b|\bpiu\b)\s*iva\b", re.I)   # "+ IVA", "più IVA": prezzi al netto, vietati quando i prezzi sono IVA inclusa


def iva_html(pr):
    """Etichetta accanto al prezzo grande: "IVA inclusa" va su due righe (IVA sopra, inclusa sotto) per stare nel riquadro; "+ IVA 4%" resta su una."""
    t = pr.get("iva", "")
    if pr.get("iva_inclusa") and " " in t:
        a, b = t.split(" ", 1)
        return f'<span class="o">{esc(a)}</span><span class="o">{esc(b)}</span>'
    return esc(t)


def c_e(numero, testo):
    """True se nel testo c'e' proprio quel numero (non come pezzo di un numero piu' lungo: 190 non e' in 1.190 ne' in 190,50)."""
    return re.search(rf"(?<![\d.,]){re.escape(numero)}(?![\d]|[.,]\d)", testo) is not None


# ------------------------------------------------------------------ controlli sui testi
RE_CIFRA_PREZZO = re.compile(r"€|\beuro\b|\biva\b|\bsconto\b|\bscontat", re.I)


def controlla_senza_prezzi(sp):
    """Versione 'super offerta' (Valerio, 9/12/2026): nessun prezzo, nessuna cifra di sconto, nessuna IVA, in nessun testo."""
    err = []
    base = {k: v for k, v in sp.items() if k not in ("prezzo", "senza_prezzi", "ok_prezzo", "note_interne", "meta", "prodotto", "foto", "id", "colore", "tempi")}
    testo = s4kit.testo_piatto(base)
    for m in RE_CIFRA_PREZZO.finditer(testo):
        err.append(f"versione senza prezzi: nel testo c'e' '{m.group(0)}'")
    if re.search(r"\b\d+[.,]?\d*\s*(?:€|euro)", testo, re.I):
        err.append("versione senza prezzi: c'e' una cifra in euro")
    if not str(sp.get("richiesta", "")).strip():
        err.append("manca 'richiesta': data e parole di Valerio che chiedono il video senza prezzi")
    return err + _controlli_comuni(sp)


def _controlli_comuni(sp):
    """Liste del kit (produttori, parole assolute, dosi, hashtag, frase obbligatoria) senza la parte dei prezzi."""
    err = []
    testi = {k: v for k, v in sp.items() if k in ("capitoli", "gancio", "soluzione", "fissa", "lavora", "dose", "chiusura", "didascalia")}
    low = s4kit.testo_piatto(testi).lower()
    prodotti = json.loads((KIT / "prodotti.json").read_text())
    nomi = " ".join(prodotti[p]["nome"].lower() for p in prodotti)
    for p in s4kit.PRODUTTORI:
        if s4kit._parola(p, low) and not s4kit._parola(p, nomi):
            err.append(f"nome di produttore nel testo: '{p}'")
    for p in s4kit.ASSOLUTE:
        if s4kit._parola(p, low):
            err.append(f"linguaggio assoluto vietato: '{p}'")
    for p, msg in s4kit.PAROLE_NO.items():
        if s4kit._parola(p, low) and p not in ("offerta", "promo", "promozione"):
            err.append(msg)
    for p in s4kit.BANALI:
        if p in low:
            err.append(f"consiglio banale da togliere: '{p}'")
    if sp.get("prodotto") not in prodotti:
        err.append(f"prodotto '{sp.get('prodotto')}' non presente in kit/prodotti.json")
    else:
        ammesse = {s4kit._norm_dose(d) for d in prodotti[sp["prodotto"]].get("dosi", [])}
        for d in s4kit.RE_DOSE.findall(s4kit.testo_piatto(testi)):
            if s4kit._norm_dose(d) not in ammesse:
                err.append(f"dose '{d.strip()}' non registrata in kit/prodotti.json per '{sp['prodotto']}'")
    tag = re.findall(r"#\w+", sp.get("didascalia", ""))
    if len(tag) > 5:
        err.append(f"hashtag: {len(tag)} (TikTok ne accetta al massimo 5)")
    if "#studio4srl" not in tag:
        err.append("manca #studio4srl tra gli hashtag")
    if s4kit.DISC not in sp.get("didascalia", ""):
        err.append("nella didascalia manca la frase obbligatoria")
    return err


def controlla(sp):
    err = []
    if sp.get("senza_prezzi"):
        return controlla_senza_prezzi(sp)
    if not str(sp.get("ok_prezzo", "")).strip():
        err.append("manca 'ok_prezzo': prezzi e promozioni solo con l'ok scritto di Valerio (scrivi data e parole della richiesta)")
    testi = {k: v for k, v in sp.items() if k in ("capitoli", "gancio", "soluzione", "fissa", "lavora", "dose", "chiusura", "didascalia", "prezzo")}
    low = s4kit.testo_piatto(testi).lower()
    prodotti = json.loads((KIT / "prodotti.json").read_text())
    nomi = " ".join(prodotti[p]["nome"].lower() for p in prodotti)
    for p in s4kit.PRODUTTORI:
        if s4kit._parola(p, low) and not s4kit._parola(p, nomi):
            err.append(f"nome di produttore nel testo: '{p}'")
    for p in s4kit.ASSOLUTE:
        if s4kit._parola(p, low):
            err.append(f"linguaggio assoluto vietato: '{p}'")
    for p, msg in s4kit.PAROLE_NO.items():
        if s4kit._parola(p, low):
            err.append(msg)
    for p in s4kit.BANALI:
        if p in low:
            err.append(f"consiglio banale da togliere: '{p}'")
    for p in ("gratis", "omaggio", "saldi"):
        if s4kit._parola(p, low):
            err.append(f"parola da non usare in una promozione Studio 4: '{p}'")
    if sp.get("prodotto") not in prodotti:
        err.append(f"prodotto '{sp.get('prodotto')}' non presente in kit/prodotti.json")
    else:
        ammesse = {s4kit._norm_dose(d) for d in prodotti[sp["prodotto"]].get("dosi", [])}
        for d in s4kit.RE_DOSE.findall(s4kit.testo_piatto(testi)):
            if s4kit._norm_dose(d) not in ammesse:
                err.append(f"dose '{d.strip()}' non registrata in kit/prodotti.json per '{sp['prodotto']}'")
    passi = sp.get("lavora", {}).get("passi")
    if passi is not None:
        if not 2 <= len(passi) <= 4 or any(len(x) != 2 or not all(str(y).strip() for y in x) for x in passi):
            err.append("lavora.passi: da 2 a 4 coppie [titolo, riga], tutte scritte")
        if not str(sp["lavora"].get("titolo", "")).strip():
            err.append("lavora.titolo: con i passi serve il titolo del riquadro")
    pr = sp["prezzo"]
    if not pr["prima"] > pr["ora"] > 0:
        err.append("prezzo: 'prima' deve essere maggiore di 'ora'")
    else:
        # Se un prezzo viene corretto, nessun numero vecchio deve restare in giro: risparmio, prezzo al kg,
        # didascalia e richiesta scritta devono dire gli stessi numeri di 'prima' e 'ora'.
        prima, ora, diff = num(pr["prima"]), num(pr["ora"]), num(pr["prima"] - pr["ora"])
        if not c_e(diff, pr.get("risparmio", "")):
            err.append(f"prezzo.risparmio non dice {diff} € (prima {prima} €, ora {ora} €)")
        if pr.get("kg"):
            for cosa, n in (("ora", pr["ora"]), ("prima", pr["prima"])):
                al_kg = f"{n / pr['kg']:.2f}".replace(".", ",")
                if not c_e(al_kg, pr.get("al_kg", "")):
                    err.append(f"prezzo.al_kg non dice {al_kg} € al kg (prezzo di {cosa} diviso {num(pr['kg'])} kg)")
        dida = sp.get("didascalia", "")
        for cosa, n in (("il prezzo di prima", prima), ("il prezzo in offerta", ora), ("il risparmio", diff)):
            if dida and not c_e(n, dida):
                err.append(f"nella didascalia manca {cosa}: {n} €")
        for cosa, n in (("il prezzo di prima", prima), ("il prezzo in offerta", ora)):
            if not c_e(n, str(sp.get("ok_prezzo", ""))):
                err.append(f"'ok_prezzo' non nomina {cosa} ({n} €): la richiesta scritta deve dire gli stessi prezzi del video")
        for campo in ("fissa",):
            if sp.get(campo) and not c_e(ora, sp[campo]):
                err.append(f"'{campo}' non dice il prezzo in offerta ({ora} €)")
        if pr.get("iva_perc"):
            # aliquota detta da Valerio: il totale IVA inclusa lo calcola lo script, i testi che ne parlano devono dire lo stesso numero
            perc, tot = num(pr["iva_perc"]), ivato(pr["ora"], pr["iva_perc"])
            if not c_e(perc, pr.get("iva", "")):
                err.append(f"prezzo.iva non dice l'aliquota ({perc}%)")
            if "iva" not in str(sp.get("ok_prezzo", "")).lower():
                err.append("'ok_prezzo' non dice chi ha detto l'aliquota IVA (data e parole)")
            for nome, testo in (("didascalia", dida), ("chiusura.validita", sp["chiusura"].get("validita", "")),
                                ("fissa", sp.get("fissa", "")), ("prezzo.nota", pr.get("nota", ""))):
                if re.search(r"iva\s+inclusa|ivat[oi]\b", testo, re.I) and not c_e(tot, testo):
                    err.append(f"'{nome}' parla di prezzo IVA inclusa ma non dice {tot} € ({ora} € + {perc}%)")
        if pr.get("iva_inclusa"):
            # prezzi gia' IVA inclusa (Valerio, 7/12/2026): niente "+ IVA" o "piu' IVA" in giro, e dove c'e' un prezzo si dice "IVA inclusa"
            if pr.get("iva_perc"):
                err.append("prezzo: 'iva_inclusa' e 'iva_perc' insieme non vanno: o i prezzi sono IVA inclusa o sono piu' IVA")
            if not re.search(r"iva\s+inclusa", pr.get("iva", ""), re.I):
                err.append("prezzo.iva deve dire 'IVA inclusa' (i prezzi sono IVA inclusa)")
            if not re.search(r"ivat[oi]\b|iva\s+inclusa", str(sp.get("ok_prezzo", "")), re.I):
                err.append("'ok_prezzo' non dice che i prezzi sono IVA inclusa (data e parole di Valerio)")
            m_iva = RE_PIU_IVA.search(low)
            if m_iva:
                err.append(f"nel testo c'e' '{m_iva.group(0)}' ma i prezzi sono IVA inclusa")
            for nome, testo in (("didascalia", dida), ("chiusura.validita", sp["chiusura"].get("validita", "")), ("fissa", sp.get("fissa", "")),
                                ("dose.conto.riga4", sp["dose"]["conto"].get("riga4", ""))):
                if testo and not re.search(r"iva\s+inclusa", testo, re.I):
                    err.append(f"'{nome}' non dice 'IVA inclusa'")
    tag = re.findall(r"#\w+", sp.get("didascalia", ""))
    if len(tag) > 5:
        err.append(f"hashtag: {len(tag)} (TikTok ne accetta al massimo 5)")
    if "#studio4srl" not in tag:
        err.append("manca #studio4srl tra gli hashtag")
    if s4kit.DISC not in sp.get("didascalia", ""):
        err.append("nella didascalia manca la frase obbligatoria")
    return err


# ------------------------------------------------------------------ pagina
PAGINA = r"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{font-family:P;src:url(%%F400%%);font-weight:400}
@font-face{font-family:P;src:url(%%F500%%);font-weight:500}
@font-face{font-family:P;src:url(%%F700%%);font-weight:700}
*{box-sizing:border-box;margin:0;padding:0}
:root{--acc:%%ACC%%;--dark:%%DARK%%;--bg1:%%BG1%%;--bg2:%%BG2%%;--hl:%%HL%%;--pr:%%PR%%;--s4:%%S4%%;--muto:#55632f}
body{width:1080px;height:1920px;overflow:hidden;position:relative;font-family:P,'Noto Color Emoji',sans-serif;color:var(--dark);
 background:linear-gradient(160deg,var(--bg1) 0%,var(--bg2) 100%)}
.abs{position:absolute}
em{font-style:normal;color:var(--acc)}
.bgc{position:absolute;border-radius:50%;background:var(--acc);opacity:.09}
.scene{position:absolute;left:0;top:0;width:1080px;height:1920px}
.tag{left:60px;top:182px;font-size:27px;font-weight:700;letter-spacing:3.5px;color:var(--acc);text-transform:uppercase;white-space:nowrap}
.tag i{display:inline-block;width:15px;height:15px;border-radius:50%;background:var(--acc);margin-right:14px}
#logo{left:790px;top:150px;width:230px}
/* elementi che passano dal gancio alla scena del prodotto */
#ci{left:0;top:0;border-radius:50%;background:var(--acc)}
#sk{left:0;top:0;filter:drop-shadow(0 26px 34px rgba(30,40,5,.30))}
#st{left:0;top:0;width:320px;height:320px;border-radius:50%;background:var(--pr);color:#fff;display:flex;flex-direction:column;align-items:center;
 justify-content:center;text-align:center;border:9px solid #fff;box-shadow:0 20px 44px rgba(110,35,10,.38)}
#st .a{font-size:28px;font-weight:700;letter-spacing:5px;margin-top:6px}
#st .b{font-size:98px;font-weight:700;letter-spacing:-3px;line-height:1.08;white-space:nowrap}
#st .c{font-size:25px;font-weight:700}
#st .d{position:absolute;left:50%;bottom:-34px;transform:translateX(-50%);background:var(--dark);color:#fff;font-size:26px;font-weight:700;
 padding:9px 24px;border-radius:32px;border:5px solid #fff;white-space:nowrap;box-shadow:0 8px 18px rgba(30,40,5,.28)}
#st .d:empty{display:none}
.iva{display:inline-block;vertical-align:baseline;font-size:.3em;letter-spacing:0;margin-left:.2em;font-weight:700;white-space:nowrap;line-height:1;text-align:left}
.iva:empty{display:none}
.iva .o,.iva .p,.iva .q{display:block}
.iva .p{font-size:.72em;margin-top:.16em}
.iva .q{font-size:.5em;font-weight:500;margin-top:.12em}
#new .iva .p,#new .iva .q{color:#fff}
#priceE .iva .p{color:var(--dark)}
#priceE .iva .q{color:var(--muto)}
/* A gancio */
#ht{left:60px;top:292px;width:960px;font-size:%%G_PX%%px;font-weight:700;line-height:1.04;letter-spacing:-3px}
#ht small{display:block;font-size:.62em;line-height:1.1;letter-spacing:-1.5px;margin-top:.26em}
#hp{left:60px;top:668px;background:var(--dark);color:#fff;font-weight:700;font-size:34px;padding:20px 38px;border-radius:44px;white-space:nowrap;transform-origin:left center}
/* B prodotto e prezzo */
#nameB{left:0;width:1080px;top:903px;text-align:center;font-size:88px;font-weight:700;letter-spacing:-2px}
#subB{left:0;width:1080px;top:1013px;text-align:center;font-size:33px;font-weight:700;color:var(--acc)}
#px{left:60px;top:1076px;width:880px;height:432px;background:var(--dark);border-radius:44px;color:#fff}
#px .l{position:absolute;left:48px;top:38px;font-size:22px;font-weight:700;letter-spacing:3.5px;color:var(--hl);text-transform:uppercase}
#old{position:absolute;left:50px;top:82px;font-size:64px;font-weight:500;color:rgba(255,255,255,.86);white-space:nowrap}
#strike{position:absolute;left:-10px;top:50%;height:7px;margin-top:-2px;border-radius:4px;background:var(--pr);transform:rotate(-7deg);transform-origin:left center;width:0}
#new{position:absolute;left:44px;top:154px;font-size:%%B_PX%%px;font-weight:700;line-height:1;letter-spacing:-6px;white-space:nowrap;transform-origin:left 70%}
#newn{display:inline-block;text-align:left}
#save{position:absolute;right:40px;top:86px;background:var(--pr);color:#fff;font-size:34px;font-weight:700;padding:15px 30px;border-radius:44px;white-space:nowrap}
#perkg{position:absolute;left:50px;top:364px;font-size:30px;font-weight:500;color:var(--hl);white-space:nowrap}
#nota{position:absolute;right:44px;top:366px;font-size:27px;font-weight:700;color:#fff;white-space:nowrap}
#cond{position:absolute;left:50px;top:384px;font-size:26px;font-weight:700;color:#fff;white-space:nowrap}
#px.due .l{top:30px}
#px.due #old{top:74px}
#px.due #save{top:78px}
#px.due #new{top:146px}
#px.due #perkg{top:338px}
#px.due #nota{top:340px}
/* etichetta fissa dell'offerta (scene C e D) */
#fissa{left:60px;top:236px;background:var(--pr);color:#fff;font-size:28px;font-weight:700;padding:12px 26px;border-radius:40px;white-space:nowrap}
/* C come lavora */
#ls{left:60px;top:322px;width:960px;background:var(--dark);border-radius:44px;padding:42px 48px 44px;color:#fff}
#ls .l,#dz .l{font-size:22px;font-weight:700;letter-spacing:3.5px;color:var(--hl);text-transform:uppercase}
#ls .big{font-size:58px;font-weight:700;line-height:1.12;letter-spacing:-1.2px;margin-top:14px}
#ls .s{font-size:31px;font-weight:500;color:#eef4da;margin-top:20px;line-height:1.3}
#ls.pp{padding:38px 46px 44px}
#ls .tit{font-size:46px;font-weight:700;line-height:1.1;letter-spacing:-1px;white-space:nowrap}
#ls em{color:var(--hl)}
.pr{display:flex;gap:26px;align-items:center;margin-top:28px}
.pr .n{flex:none;width:66px;height:66px;border-radius:50%;background:var(--hl);color:var(--dark);font-size:35px;font-weight:700;display:flex;
 align-items:center;justify-content:center}
.pr .x{flex:1;min-width:0}
.pr .t{font-size:43px;font-weight:700;line-height:1.12;letter-spacing:-.8px;white-space:nowrap}
.pr .d{font-size:28px;font-weight:500;color:#eef4da;margin-top:5px;line-height:1.22;white-space:nowrap}
#rul{position:relative;height:118px;margin-top:32px;width:820px}
#rbar{position:absolute;left:0;top:46px;width:760px;height:12px;border-radius:6px;background:rgba(255,255,255,.22)}
#rfill{position:absolute;left:0;top:46px;height:12px;border-radius:6px;background:var(--pr);width:0}
.tk{position:absolute;top:66px;width:3px;height:10px;margin-left:-1px;background:rgba(255,255,255,.45)}
.tk.g{height:18px;background:rgba(255,255,255,.85)}
#rdot{position:absolute;top:27px;left:-25px;width:50px;height:50px;border-radius:50%;background:#fff;color:var(--dark);font-size:28px;font-weight:700;
 display:flex;align-items:center;justify-content:center;box-shadow:0 4px 12px rgba(0,0,0,.4)}
.rl{position:absolute;top:90px;font-size:23px;font-weight:700;color:rgba(255,255,255,.78);white-space:nowrap}
#rmm{position:absolute;left:268px;top:-6px;font-size:31px;font-weight:700;color:#fff;white-space:nowrap}
#rmm b{color:#ffb39f}
.card{position:absolute;left:60px;width:880px;height:152px;background:#fff;border-radius:36px;display:flex;align-items:center;gap:28px;padding:0 36px;
 box-shadow:0 8px 30px rgba(45,58,11,.10)}
.card .ic{width:86px;height:86px;border-radius:24px;background:var(--hl);display:flex;align-items:center;justify-content:center;font-size:46px;font-weight:700;
 color:var(--dark);flex:none}
.ct{font-size:42px;font-weight:700;line-height:1.1;letter-spacing:-.5px}
.ct sub{font-size:62%;vertical-align:baseline;position:relative;top:.28em;letter-spacing:0}
.cd{font-size:28px;font-weight:500;color:var(--muto);margin-top:6px;line-height:1.2}
#pillC{left:64px;top:1346px;font-weight:700;font-size:27px;color:var(--muto);white-space:nowrap}
/* D dose e conto */
#dz{left:60px;top:322px;width:960px;height:318px;background:var(--dark);border-radius:44px;padding:42px 48px;color:#fff}
#dz .big{font-size:128px;font-weight:700;letter-spacing:-4px;line-height:1.08;margin-top:4px;white-space:nowrap}
#dz .s{font-size:32px;font-weight:500;color:#eef4da;margin-top:2px}
#fert{left:60px;top:668px;width:880px;height:120px;background:#fff;border-radius:34px;padding:0 30px;display:flex;align-items:center;gap:24px;font-size:33px;
 font-weight:700;box-shadow:0 8px 30px rgba(45,58,11,.10)}
#fert .ic{width:72px;height:72px;border-radius:36px;background:var(--hl);display:flex;align-items:center;justify-content:center;font-size:36px;flex:none}
#fert b{color:var(--acc)}
#conto{left:60px;top:816px;width:880px;height:560px;background:#fff;border-radius:44px;box-shadow:0 14px 40px rgba(45,58,11,.14);border:5px solid var(--pr)}
#skD{position:absolute;left:34px;top:58px;height:432px;filter:drop-shadow(0 12px 16px rgba(30,40,5,.25))}
#ctx{position:absolute;left:326px;top:56px;width:500px}
#ctx .l{font-size:22px;font-weight:700;letter-spacing:3.5px;color:var(--pr);text-transform:uppercase}
#ctx .r1{font-size:55px;font-weight:700;letter-spacing:-1.2px;line-height:1.1;margin-top:12px;white-space:nowrap}
#ctx .s1{font-size:29px;font-weight:500;color:var(--muto);margin-top:4px}
#ctx hr{border:0;border-top:2px solid #e3e8d2;margin:30px 0 28px}
#ctx .r2{font-size:31px;font-weight:700;color:var(--muto)}
#ctx .r3{font-size:44px;font-weight:700;letter-spacing:-1px;line-height:1.18;margin-top:8px;white-space:nowrap}
#ctx .r4{font-size:44px;font-weight:700;letter-spacing:-1px;line-height:1.18;color:var(--pr);white-space:nowrap}
/* E chiusura */
#skE{left:66px;top:300px;height:540px;filter:drop-shadow(0 18px 24px rgba(30,40,5,.28))}
#lcard{left:430px;top:300px;width:590px;height:184px;background:#fff;border-radius:40px;display:flex;align-items:center;justify-content:center;
 box-shadow:0 16px 44px rgba(45,58,11,.12)}
#lcard img{width:440px}
#nameE{left:430px;top:512px;font-size:64px;font-weight:700;letter-spacing:-1.5px;white-space:nowrap}
#subE{left:432px;top:596px;font-size:36px;font-weight:700;color:var(--acc);white-space:nowrap}
#priceE{left:424px;top:646px;font-size:%%E_PX%%px;font-weight:700;letter-spacing:-5px;line-height:1.05;color:var(--pr);white-space:nowrap;transform-origin:left 70%}
#insE{left:432px;top:826px;font-size:38px;font-weight:500;color:var(--muto);white-space:nowrap}
#insE s{position:relative;text-decoration:none;font-weight:700;color:var(--dark);margin-left:6px}
#insE s:after{content:"";position:absolute;left:-6px;right:-6px;top:52%;height:5px;border-radius:3px;background:var(--pr);transform:rotate(-7deg)}
#cta{left:60px;top:930px;width:880px;height:196px;background:var(--s4);border-radius:48px;color:#fff;display:flex;flex-direction:column;align-items:center;
 justify-content:center;box-shadow:0 18px 44px rgba(15,90,45,.30)}
#cta .a{font-size:38px;font-weight:700}
#cta .b{font-size:76px;font-weight:700;letter-spacing:-1px;line-height:1.1}
#bancoE{left:60px;top:1166px;width:880px;font-size:38px;font-weight:700;line-height:1.22;letter-spacing:-.5px}
#spedE{left:60px;top:1228px;width:880px;font-size:34px;font-weight:700;color:var(--muto);white-space:nowrap}
#valE{left:60px;top:1290px;width:880px;font-size:28px;font-weight:700;color:var(--pr);white-space:nowrap}
#condE{left:60px;top:1338px;width:880px;font-size:28px;font-weight:700;color:var(--pr);white-space:nowrap}
#legE{left:60px;top:1398px;width:880px;font-size:24px;line-height:1.35;color:var(--muto);border-top:2px solid rgba(45,58,11,.18);padding-top:20px}
</style></head><body>
<div class="bgc" id="g0" style="left:-260px;top:1050px;width:760px;height:760px"></div>
<div class="bgc" id="g1" style="left:640px;top:380px;width:640px;height:640px"></div>
<div class="bgc" id="g2" style="left:80px;top:1500px;width:520px;height:520px;opacity:.06"></div>

<div id="ci" class="abs"></div>
<img id="sk" class="abs" src="%%FOTO%%">
<div id="st" class="abs"><span class="a">%%BOL_A%%</span><span class="b">%%BOL_B%%</span><span class="c">%%BOL_C%%</span><span class="d">%%BOL_D%%</span></div>

<div id="ht" class="abs">%%G_TITOLO%%</div>
<div id="hp" class="abs">%%G_PILL%%</div>

<div id="sB" class="scene">
 <div id="nameB" class="abs">%%S_NOME%%</div><div id="subB" class="abs">%%S_SUB%%</div>
 <div id="px" class="abs%%P_DUE%%"><div class="l">%%P_ETI%%</div>
  <div id="old"%%OLD_HIDE%%>%%P_PRIMA%%<i id="strike"></i></div>
  <div id="new">%%P_NEW%%</div>
  <div id="save">%%P_RISP%%</div><div id="perkg">%%P_KG%%</div><div id="nota">%%P_NOTA%%</div><div id="cond">%%P_COND%%</div>
 </div>
</div>

<div id="fissa" class="abs">%%FISSA%%</div>

<div id="sC" class="scene">
 %%L_BOX%%
 %%L_CARDS%%
 <div id="pillC" class="abs">%%L_PILL%%</div>
</div>

<div id="sD" class="scene">
 <div id="dz" class="abs"><div class="l">%%D_LABEL%%</div><div class="big" id="bigD">%%D_GRANDE%%</div><div class="s">%%D_SOTTO%%</div></div>
 <div id="fert" class="abs"><div class="ic">%%D_CHIP_I%%</div><div>%%D_CHIP_T%%</div></div>
 <div id="conto" class="abs"><img id="skD" src="%%FOTO%%">
  <div id="ctx"><div class="l">%%C_LABEL%%</div><div class="r1" id="cr1">%%C_R1%%</div><div class="s1" id="cs1">%%C_S1%%</div><hr id="chr">
   <div class="r2" id="cr2">%%C_R2%%</div><div class="r3" id="cr3">%%C_R3%%</div><div class="r4" id="cr4">%%C_R4%%</div></div>
 </div>
</div>

<div id="sE" class="scene">
 <img id="skE" class="abs" src="%%FOTO%%">
 <div id="lcard" class="abs"><img src="%%LOGO%%"></div>
 <div id="nameE" class="abs">%%E_NOME%%</div><div id="subE" class="abs">%%E_SUB%%</div>
 <div id="priceE" class="abs">%%E_PRICE%%</div>
 <div id="insE" class="abs">%%E_INS%%</div>
 <div id="cta" class="abs"><div class="a">%%E_CTA1%%</div><div class="b">%%E_CTA2%%</div></div>
 <div id="bancoE" class="abs">%%E_BANCO%%</div><div id="spedE" class="abs">%%E_SPED%%</div><div id="valE" class="abs">%%E_VAL%%</div><div id="condE" class="abs">%%E_COND%%</div>
 <div id="legE" class="abs">%%E_LEG%%</div>
</div>

%%TAGS%%
<img id="logo" class="abs" src="%%LOGO%%">
<script>
const T=%%TEMPI%%, PRIMA=%%N_PRIMA%%, ORA=%%N_ORA%%, NCARD=%%NCARD%%, MM=%%L_MM%%, NP=%%NPASSI%%, SENZA=%%SENZA%%;
const E=x=>x<0?0:x>1?1:1-Math.pow(1-x,3), L=(a,b,u)=>a+(b-a)*u, cl=x=>Math.max(0,Math.min(1,x));
const IO=x=>{x=cl(x);return x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2};
const back=x=>{x=cl(x);const c1=1.70158,c3=c1+1;return 1+c3*Math.pow(x-1,3)+c1*Math.pow(x-1,2)};
const bump=(t,t0,d)=>Math.sin(Math.PI*cl((t-t0)/d));
const $=id=>document.getElementById(id);
function ap(el,t,t0,dur=0.5,dy=36){const u=E((t-t0)/dur);el.style.opacity=u;el.style.transform=`translateY(${(1-u)*dy}px)`;}
function pop(el,t,t0,dur=0.5){const u=cl((t-t0)/dur);el.style.opacity=cl((t-t0)/0.12);el.style.transform=`scale(${u<=0?0:back(u)})`;}
const sk=$('sk'), RAP=()=>sk.naturalWidth/sk.naturalHeight;
// testi lunghi: si stringono quanto basta per stare su una riga sola (misurati a ogni fotogramma, a caratteri caricati)
function stringi(el,base,maxw){el.style.fontSize=base+'px';const w=el.scrollWidth;if(w>maxw)el.style.fontSize=(base*maxw/w)+'px';}
// righe sorelle (titoli o righe piccole dei passi): se una non sta, si stringono tutte uguali
function uguali(sel,base){const els=[...document.querySelectorAll(sel)];let k=1;
 for(const el of els){el.style.fontSize=base+'px';const w=el.scrollWidth,m=el.clientWidth;if(w>m)k=Math.min(k,m/w);}
 if(k<1)for(const el of els)el.style.fontSize=(base*k*0.995)+'px';}
function adatta(){
 uguali('#ls .tit',46); uguali('.pr .t',43); uguali('.pr .d',28);
 const pk=$('perkg'),no=$('nota'); pk.style.fontSize='30px'; no.style.fontSize='27px';
 const w1=pk.offsetWidth,w2=no.offsetWidth,disp=880-50-44-40;      // riga in fondo al riquadro del prezzo: prezzo al kg a sinistra, nota a destra
 if(w1+w2>disp){const k=disp/(w1+w2); pk.style.fontSize=(30*k)+'px'; no.style.fontSize=(27*k)+'px';}
 stringi($('spedE'),34,880); stringi($('valE'),28,880); stringi($('condE'),28,880); stringi($('cond'),26,880-50-44);
}
function render(t){
 adatta();
 const b=T.b,c=T.c,d=T.d,e=T.e;
 // sfondo: i cerchi si spostano piano
 $('g0').style.transform=`translate(${12*Math.sin(t*0.5)}px,${-14*Math.cos(t*0.42)}px)`;
 $('g1').style.transform=`translate(${-10*Math.cos(t*0.45)}px,${12*Math.sin(t*0.38)}px)`;
 $('g2').style.transform=`translate(${9*Math.sin(t*0.33+1)}px,${8*Math.cos(t*0.5)}px)`;
 // intestazione: l'etichetta cambia a ogni capitolo; nella chiusura resta solo il logo grande
 const tt=[0,b,c,d,e];
 for(let i=0;i<4;i++){const el=$('tag'+i); el.style.opacity=cl((t-tt[i]-0.05)/0.25)*(1-cl((t-tt[i+1]+0.2)/0.25)); if(i==0&&t<0.3)el.style.opacity=1-cl((t-tt[1]+0.2)/0.25);}
 $('logo').style.opacity=1-cl((t-e+0.2)/0.25);
 // ---- sacco, cerchio e bollino: dal gancio (A) alla scena del prodotto (B), poi escono a sinistra
 const m=IO((t-(b-0.15))/0.75);                 // 0 = gancio, 1 = prodotto
 const out=E((t-(c-0.05))/0.55);                // uscita di B
 const ox=-out*1250;
 const vis=t<c+0.6?1:0;
 const zoom=1+0.035*cl(t/b);                    // il sacco si avvicina piano durante il gancio
 const hS=L(1010*zoom,600,m), wS=hS*RAP(), cxS=540, topS=L(756-(1010*zoom-1010)/2,288,m)+ (m>=1?3*Math.sin((t-b)*1.6):0);
 sk.style.height=hS+'px'; sk.style.left=(cxS-wS/2)+'px'; sk.style.top=topS+'px'; sk.style.transform=`translateX(${ox}px)`; sk.style.opacity=vis;
 const dC=L(860,560,m), cyC=L(1312,590,m), ci=$('ci');
 ci.style.width=dC+'px'; ci.style.height=dC+'px'; ci.style.left=(540-dC/2)+'px'; ci.style.top=(cyC-dC/2)+'px'; ci.style.transform=`translateX(${ox}px)`; ci.style.opacity=vis;
 const st=$('st'), sS=L(1,0.62,m)*(1+0.13*bump(t,0.25,0.5)+0.06*bump(t,b+1.0,0.4)), sx=L(792,818,m), sy=L(820,372,m), rot=-8+2.4*Math.sin(t*3.6);
 st.style.transform=`translate(${sx-160+ox}px,${sy-160}px) rotate(${rot}deg) scale(${sS})`; st.style.opacity=vis;
 // ---- A gancio: tutto visibile dal primo fotogramma (e' la copertina): problema, nome del prodotto, sacco e bollino
 const ao=1-E((t-(b-0.3))/0.35), ht=$('ht'), hp=$('hp');
 ht.style.opacity=ao; ht.style.transform=`translateX(${-(1-ao)*90}px)`;
 hp.style.opacity=ao; hp.style.transform=`translateX(${-(1-ao)*90}px) scale(${1+0.07*bump(t,0.75,0.45)})`;   // la riga col nome c'e' da subito e 'batte' una volta
 // ---- B prodotto e prezzo
 const sB=$('sB'); sB.style.opacity=(t<b-0.1||t>c+0.6)?0:1; sB.style.transform=`translateX(${ox}px)`;
 ap($('nameB'),t,b+0.35); ap($('subB'),t,b+0.55);
 ap($('px'),t,b+0.6,0.5,46);
 const k0=b+1.35, k1=b+2.15;                    // il prezzo scende da PRIMA a ORA
 const ku=IO((t-k0)/(k1-k0)); if(!SENZA) $('newn').textContent=Math.round(L(PRIMA,ORA,ku));
 const larg=$('new').offsetWidth, amp=Math.max(0.02,Math.min(0.09,(880-44-16-larg)/larg));   // il colpo non deve far uscire "+ IVA 4%" dal riquadro
 $('new').style.transform=`scale(${1+amp*bump(t,k1-0.05,0.38)})`;
 if(!SENZA){$('old').style.opacity=E((t-(k0-0.15))/0.3);} $('strike').style.width=(E((t-(k0+0.05))/0.4)*112)+'%';
 pop($('save'),t,k1+0.05,0.45);
 for(const el of document.querySelectorAll('#new .iva .p,#new .iva .q')) el.style.opacity=E((t-(k1+0.3))/0.35);   // il totale IVA inclusa arriva a conto finito
 ap($('perkg'),t,k1+0.5,0.4,16); ap($('nota'),t,k1+0.5,0.4,16); ap($('cond'),t,k1+0.62,0.4,16);
 // ---- etichetta fissa dell'offerta nelle scene C e D
 const fi=$('fissa'); fi.style.opacity=E((t-(c+0.35))/0.4)*(1-cl((t-(e-0.25))/0.25)); fi.style.transform=`translateY(${(1-E((t-(c+0.35))/0.4))*-14}px)`;
 // ---- C come lavora
 const sC=$('sC'), ci_=E((t-c)/0.55), co=E((t-(d-0.05))/0.5);
 sC.style.opacity=(t<c||t>d+0.55)?0:1; sC.style.transform=`translateX(${(1-ci_)*1200-co*1250}px)`;
 if($('rdot')){const ru=IO((t-(c+0.6))/2.4)*MM*76;   // vecchio righello: il fosforo avanza piano e si ferma dopo pochi millimetri
  $('rdot').style.left=(ru-25)+'px'; $('rfill').style.width=ru+'px'; ap($('rmm'),t,c+2.7,0.4,10);}
 for(let i=0;i<NP;i++){const el=$('p'+i), t0=c+0.7+i*0.7;   // righe numerate: una ogni 0,7 s, il numero 'scatta'
  ap(el,t,t0,0.45,26); el.firstChild.style.transform=`scale(${t<t0+0.08?0:back((t-(t0+0.08))/0.45)})`;}
 const tc=NP?c+0.7+NP*0.7+0.1:c+1.2, sc=NP?0.3:0.4;   // le schede dei titoli arrivano dopo le righe
 const y0=$('ls').offsetTop+$('ls').offsetHeight+26;
 for(let i=0;i<NCARD;i++){const el=$('c'+i); el.style.top=(y0+i*168)+'px'; ap(el,t,tc+i*sc);}
 const pc=$('pillC'); pc.style.top=(y0+NCARD*168+10)+'px'; ap(pc,t,tc+NCARD*sc+0.1);
 // ---- D dose e conto
 const sD=$('sD'), di=E((t-d)/0.55), dox=E((t-(e-0.3))/0.35);
 sD.style.opacity=(t<d||t>e+0.1)?0:(1-dox); sD.style.transform=`translate(${(1-di)*1200}px,${dox*50}px)`;
 $('bigD').style.opacity=E((t-(d+0.35))/0.4);
 ap($('fert'),t,d+0.9); ap($('conto'),t,d+1.35,0.5,44);
 ap($('cr1'),t,d+1.7,0.4,18); ap($('cs1'),t,d+1.8,0.4,18); $('chr').style.opacity=E((t-(d+2.05))/0.3);
 ap($('cr2'),t,d+2.1,0.4,18); ap($('cr3'),t,d+2.2,0.4,18); ap($('cr4'),t,d+2.45,0.4,18);
 // ---- E chiusura: prodotto, prezzo e contatto nello stesso fotogramma
 const sE=$('sE'); sE.style.opacity=t>=e-0.05?1:0;
 ap($('skE'),t,e,0.5,40); ap($('lcard'),t,e+0.1,0.5,30); ap($('nameE'),t,e+0.3); ap($('subE'),t,e+0.4);
 const pe=$('priceE'); pe.style.opacity=cl((t-(e+0.55))/0.12); pe.style.transform=`scale(${t<e+0.55?0:back((t-(e+0.55))/0.5)})`;
 ap($('insE'),t,e+0.85,0.4,18);
 const ct=$('cta'), cu=cl((t-(e+1.1))/0.5); ct.style.opacity=cl((t-(e+1.1))/0.12);
 ct.style.transform=`scale(${(t<e+1.1?0:back(cu))*(1+0.035*bump((t-(e+1.9))%1.1,0,0.5)*(t>e+1.9?1:0))})`;
 ap($('bancoE'),t,e+1.4); ap($('spedE'),t,e+1.55); ap($('valE'),t,e+1.6); ap($('condE'),t,e+1.65); ap($('legE'),t,e+1.6,0.4,0);
}
render(0);
</script></body></html>"""


def box_lavora(la):
    """Riquadro scuro della scena C. Con 'passi': titolo e righe numerate [titolo, riga]. Senza: il "Lo sapevi?" con il righello."""
    if la.get("passi"):
        righe = "".join(
            f'<div class="pr" id="p{i}"><div class="n">{i + 1}</div><div class="x"><div class="t">{t}</div><div class="d">{d}</div></div></div>'
            for i, (t, d) in enumerate(la["passi"]))
        return f'<div id="ls" class="abs pp"><div class="tit">{la["titolo"]}</div>{righe}</div>'
    tacche = "".join(f'<i class="tk{" g" if i % 5 == 0 else ""}" style="left:{i * 76}px"></i>' for i in range(11))
    return (f'<div id="ls" class="abs"><div class="l">{esc(la["label"])}</div><div class="big">{esc(la["grande"])}</div>'
            f'<div id="rul"><div id="rbar"></div><div id="rfill"></div>{tacche}<div class="rl" style="left:-7px">0</div>'
            f'<div class="rl" style="left:350px">5 mm</div><div class="rl" style="left:733px">1 cm</div><div id="rdot">P</div>'
            f'<div id="rmm">{la["righello"]["testo"]}</div></div><div class="s">{esc(la["sotto"])}</div></div>')


def build_html(sp):
    a, d, b1, b2, hl = s4kit._pal(sp.get("colore", "studio4"))
    senza = bool(sp.get("senza_prezzi"))
    pr = sp["prezzo"] if not senza else {"prima": 2, "ora": 1, "etichetta": sp["offerta"]["etichetta"], "risparmio": sp["offerta"]["pill"],
                                          "al_kg": "", "nota": "", "condizione": sp["offerta"].get("condizione", "")}
    g, s, la, do, ch = sp["gancio"], sp["soluzione"], sp["lavora"], sp["dose"], sp["chiusura"]
    co = do["conto"]
    foto = (REPO / sp["foto"]).resolve()
    if not foto.exists():
        raise SystemExit(f"foto non trovata: {foto}")
    cards = "".join(
        f'<div class="card" id="c{i}"><div class="ic">{esc(ic)}</div><div><div class="ct">{t}</div><div class="cd">{esc(x)}</div></div></div>'
        for i, (ic, t, x) in enumerate(la["voci"]))
    tags = "".join(f'<div class="tag abs" id="tag{i}"><i></i>{esc(c)}</div>' for i, c in enumerate(sp["capitoli"][:4]))
    iva = esc(pr.get("iva", ""))
    lunga = len(pr.get("iva", "")) > 6   # "+ IVA 4%" e' piu' larga di "+ IVA": il prezzo grande si stringe un po'
    if iva and pr.get("iva_perc") and pr.get("ivato_testo"):   # sotto "+ IVA 4%" il totale IVA inclusa, calcolato qui
        iva = (f'<span class="o">{iva}</span><span class="p">{ivato(pr["ora"], pr["iva_perc"])} €</span>'
               f'<span class="q">{esc(pr["ivato_testo"])}</span>')
    elif iva and pr.get("iva_inclusa"):   # prezzi gia' IVA inclusa: "IVA" sopra e "inclusa" sotto, a destra del prezzo
        iva = iva_html(pr)
    if senza:   # niente prezzi: "SUPER OFFERTA" al posto del prezzo grande, nel riquadro e nella chiusura
        o = sp["offerta"]
        p_new = f'<span id="newn" style="font-size:{o.get("px_b", 132)}px;line-height:1.02;letter-spacing:-3px;display:block;margin-top:{o.get("top_b", 0)}px">{o["grande"]}</span>'
        e_price = f'<span style="font-size:{o.get("px_e", 92)}px;line-height:1.02;letter-spacing:-2px;display:block">{o["grande"]}</span>'
        e_ins, old_hide, e_px = esc(o["chiusura_sotto"]), ' style="display:none"', "92"
    else:
        p_new = f'<span id="newn">{pr["prima"]:g}</span> €<span class="iva" style="color:var(--hl)">{iva}</span>'
        e_price, e_ins, old_hide, e_px = f'{esc(euro(pr["ora"]))}<span class="iva">{iva}</span>', f'{esc(ch["invece"])} <s>{esc(euro(pr["prima"]))}</s>', "", None
    v = {
        "P_NEW": p_new, "E_PRICE": e_price, "E_INS": e_ins, "OLD_HIDE": old_hide, "SENZA": "true" if senza else "false",
        "F400": (KIT / "fonts" / "Poppins-Regular.ttf").as_uri(), "F500": (KIT / "fonts" / "Poppins-Medium.ttf").as_uri(),
        "F700": (KIT / "fonts" / "Poppins-Bold.ttf").as_uri(),
        "ACC": a, "DARK": d, "BG1": b1, "BG2": b2, "HL": hl, "PR": ARANCIO, "S4": VERDE,
        "FOTO": foto.as_uri(), "LOGO": LOGO.as_uri(),
        "BOL_A": esc(g["bollino"][0]), "BOL_B": esc(sp["offerta"]["bollino_b"]) if senza else "−" + esc(euro(pr["prima"] - pr["ora"])), "BOL_C": esc(g["bollino"][1]),
        "BOL_D": esc(g.get("nastro", "")), "P_IVA": iva, "E_PX": "150" if lunga else "156" if pr.get("iva") else "176",
        "B_PX": "200" if lunga else "212",
        "G_TITOLO": g["titolo"], "G_PX": f'{g.get("titolo_px", 112):g}', "G_PILL": esc(g["pill"]),
        "S_NOME": esc(s["nome"]), "S_SUB": esc(s["sub"]),
        "P_ETI": esc(pr["etichetta"]), "P_PRIMA": esc(euro(pr["prima"])), "P_PRIMA_N": f"{pr['prima']:g}", "P_ORA": esc(euro(pr["ora"])),
        "P_RISP": esc(pr["risparmio"]), "P_KG": esc(pr.get("al_kg", "")), "P_NOTA": esc(pr.get("nota", "")),
        "P_COND": esc(pr.get("condizione", "")), "P_DUE": " due" if pr.get("condizione") else "", "E_COND": esc(ch.get("condizione", "")),
        "FISSA": esc(sp["fissa"]),
        "L_BOX": box_lavora(la), "L_CARDS": cards, "L_PILL": esc(la["pill"]),
        "L_MM": f'{la.get("righello", {}).get("mm", 0):g}', "NPASSI": str(len(la.get("passi", []))),
        "D_LABEL": esc(do["label"]), "D_GRANDE": esc(do["grande"]), "D_SOTTO": esc(do["sotto"]), "D_CHIP_I": esc(do["chip"][0]), "D_CHIP_T": do["chip"][1],
        "C_LABEL": esc(co["label"]), "C_R1": esc(co["riga1"]), "C_S1": esc(co["sotto1"]), "C_R2": esc(co["riga2"]), "C_R3": esc(co["riga3"]),
        "C_R4": esc(co["riga4"]),
        "E_NOME": esc(ch["nome"]), "E_SUB": esc(ch["sub"]), "E_INVECE": esc(ch["invece"]), "E_CTA1": esc(ch["cta1"]), "E_CTA2": esc(ch["cta2"]),
        "E_BANCO": ch["banco"], "E_SPED": esc(ch["spedizione"]), "E_VAL": esc(ch.get("validita", "")), "E_LEG": esc(ch["legale"]),
        "TAGS": tags, "TEMPI": json.dumps(sp["tempi"]), "N_PRIMA": f"{pr['prima']:g}", "N_ORA": f"{pr['ora']:g}", "NCARD": str(len(la["voci"])),
    }
    out = PAGINA
    for k, val in v.items():
        out = out.replace(f"%%{k}%%", val)
    resto = re.findall(r"%%[A-Z0-9_]+%%", out)
    if resto:
        raise SystemExit(f"segnaposto non riempiti: {sorted(set(resto))}")
    return out


def node_env():
    env = dict(os.environ)
    if not env.get("NODE_PATH"):
        try:
            env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True, check=True).stdout.strip()
        except Exception:
            pass
    return env


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    spec = Path(sys.argv[1]); sp = json.loads(spec.read_text())
    err = controlla(sp)
    if err:
        raise SystemExit("CONTROLLI NON SUPERATI:\n- " + "\n- ".join(err))
    fps = int(sys.argv[sys.argv.index("--fps") + 1]) if "--fps" in sys.argv else 30
    dur = float(sp["tempi"]["fine"])
    tmp = Path("/tmp/promo_" + sp["id"]); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
    hp = tmp / "p.html"; hp.write_text(build_html(sp))
    rend = ["node", str(KIT / "render_frames.js"), str(hp), str(tmp), str(fps)]
    if "--solo" in sys.argv:
        idx = [int(round(float(x) * fps)) for x in sys.argv[sys.argv.index("--solo") + 1].split(",")]
        subprocess.run(rend + ["lista:" + ",".join(map(str, idx)), "4"], check=True, env=node_env())
        print("fotogrammi di prova:", [f"{tmp}/f_{i:05d}.jpg" for i in idx]); return
    n = int(round(dur * fps))
    subprocess.run(rend + [str(n), "4"], check=True, env=node_env())
    out = REPO / "reel_tiktok" / f"{sp['id']}_promo_tiktok.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", f"{tmp}/f_%05d.jpg", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono",
                    "-t", f"{n / fps:.3f}", "-c:v", "libx264", "-preset", "slow", "-crf", "16", "-pix_fmt", "yuv420p", "-r", str(fps),
                    "-c:a", "aac", "-b:a", "32k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
    (spec.parent / f"{sp['id']}_didascalia.txt").write_text(sp.get("didascalia", ""))
    print("video:", out, f"({n} fotogrammi, {n / fps:.1f} s)")


if __name__ == "__main__":
    main()
