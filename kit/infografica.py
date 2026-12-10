#!/usr/bin/env python3
"""STUDIO 4 MEDIA — infografica a immagine singola 1080x1920 per Reel Instagram e TikTok.

Una tabella "chi controlla cosa": a sinistra il prodotto (foto scontornata del kit), a destra le foto di insetti e malattie
che ha in etichetta. Esce come immagine (png) e come video muto in cui le righe compaiono una alla volta e poi l'immagine resta ferma.

Uso:  python3 kit/infografica.py kit/infografiche/<id>.json [--prova] [--solo-immagine]
      --prova           scrive solo /tmp/infografica_<id>/prova.jpg con la zona sicura e i ritagli disegnati sopra
      --solo-immagine   non monta il video

Scrive infografiche/<id>.png, infografiche/<id>.mp4 e kit/infografiche/<id>_didascalia.txt.

Impaginazione (correzioni di Valerio del 10/12/2026: "scritte con caratteri uguali. Metti bene il risalto del titolo, dividi bene
gli spazi e usa le giuste proporzioni, le giuste grandezze dei testi"):
  - un solo carattere, Poppins dritto (il kit ha Regular, Medium e Bold: niente corsivi, che il browser disegnerebbe finti);
  - poche grandezze fisse, uguali in tutte le infografiche: titolo 100 su due righe, sottotitolo e nomi dei prodotti 30,
    scritte e note delle caselle 22, testo 20. Nessuna scritta viene rimpicciolita per farla entrare: se non entra il programma
    si ferma e si cambia la parola o la griglia;
  - griglia regolare: le stesse colonne in ogni riga, caselle uguali, le righe si dividono in parti uguali lo spazio;
  - poco testo nell'immagine: il resto va in didascalia. Al massimo 6 righe.

Regole (bacheca e note di progetto), controllate qui e bloccanti:
  - titolo, righe, striscia e invito stanno nella zona che Instagram e TikTok non coprono (ZONA), con 30 px di margine dentro il
    ritaglio 4:5 del feed; sopra e sotto restano le onde di sfondo, la frase obbligatoria e i crediti delle foto;
  - logo sempre senza sfondo bianco, senza riquadro e senza ombra (Valerio 9/12/2026);
  - mai nomi dei produttori, mai parole assolute, mai prezzi, "nematodi" e non "galle", numero WhatsApp 393 666 4394;
  - foto prodotto solo da kit/assets/foto (scontorni fatti con kit/scontorna.py);
  - ogni foto di insetto o malattia deve avere autore e licenza in kit/infografiche/foto/crediti.json (solo CC0 o CC BY);
  - didascalia: frase obbligatoria sui fitosanitari, al massimo 5 hashtag nell'ultima riga, autori delle foto CC BY.
I dati (colture, avversità, serra o campo, miscele) si rileggono sulle etichette prima di scrivere la scheda: il programma non può farlo.
"""
import html as H
import json, random, re, shutil, subprocess, sys
from pathlib import Path
from PIL import Image, ImageDraw

KIT = Path(__file__).resolve().parent
REPO = KIT.parent
sys.path.insert(0, str(KIT))
import s4kit as K  # noqa: E402

W, HH = 1080, 1920
X0, X1 = 90, 970            # colonna dei contenuti: a destra restano liberi i pulsanti di Instagram e TikTok
Y0, Y1 = 315, 1500          # titolo, righe, striscia, logo e invito
ZONA = {"x0": X0 - 1, "x1": X1 + 1, "y0": Y0 - 1, "y1": Y1 + 1}
FEED_45 = (285, 1635)       # ritaglio 4:5 dell'anteprima nel feed di Instagram
GRIGLIA_34 = (240, 1680)    # ritaglio 3:4 della griglia del profilo
FPS = 30
MAX_RIGHE = 6
FOTO_AVV = KIT / "infografiche" / "foto"
LICENZE_OK = ("CC0", "CC BY")
RE_LOGO_FONDO = re.compile(r"(#lcard|#logo|\.logo)[^{]*\{[^}]*(background(-color)?:\s*(#fff\b|#ffffff|white|rgba?\(255,\s*255,\s*255)|box-shadow|drop-shadow)", re.I)


def controlla_logo(html):
    m = RE_LOGO_FONDO.search(html)
    if m:
        raise SystemExit(f"logo con sfondo bianco, riquadro o ombra ({m.group(0)[:80]}...): il logo va sempre senza sfondo")


def e(s):
    """Testo della scheda -> HTML: si scrive in chiaro, | per andare a capo. Niente corsivi: un solo carattere."""
    return H.escape(str(s), quote=False).replace("*", "").replace("|", "<br>")


def colora(s):
    """[parola] verde, {parola} in evidenza: per l'invito e la striscia."""
    return e(s).replace("[", "<b>").replace("]", "</b>").replace("{", "<strong>").replace("}", "</strong>")


# Scala dei caratteri (px): titolo 100 · sottotitolo e nomi dei prodotti 30 · invito 24 · scritte e note delle caselle 22 ·
# testo 20 · righe piccole dentro le caselle 16 · frase obbligatoria 14 · crediti 12.
CSS = K.FONT + """
*{box-sizing:border-box;margin:0;padding:0}
:root{--acc:#1B9A4B;--dark:#0E3B22;--ora:#DF502E;--carta:#FFFFFF;--bordo:#D2E4D6;--tenue:#3F5A48}
body{width:1080px;height:1920px;position:relative;overflow:hidden;font-family:P,sans-serif;font-style:normal;color:var(--dark);
 background:linear-gradient(180deg,#F5FAF5 0%,#EAF5EC 50%,#DDEFE1 100%)}
i,em{font-style:normal}
#z{position:absolute;left:90px;top:315px;width:880px;height:1185px;display:flex;flex-direction:column}
h1{flex:none;display:flex;flex-direction:column;align-items:flex-start;gap:6px;font-weight:700;font-size:var(--t1,100px);line-height:1;
 letter-spacing:-.025em;white-space:nowrap}
h1 span{display:block}
h1 .b,h1 .o{color:#fff;background:var(--acc);border-radius:.19em;padding:.03em .17em 0;margin-left:-.02em}
h1 .o{background:var(--ora)}
.sub{flex:none;font-weight:700;font-size:30px;line-height:1.2;color:var(--ora);margin-top:12px;letter-spacing:-.3px;white-space:nowrap;display:flex;
 align-items:center;justify-content:space-between}
.leg{display:flex;align-items:center;gap:8px;font-weight:700;font-size:20px;letter-spacing:0;color:var(--dark)}
.leg i{display:inline-block;width:14px;height:14px;border-radius:50%;background:var(--acc)}
.leg i.a{background:var(--ora);margin-left:12px}
.rows{flex:1 1 0;min-height:0;display:flex;flex-direction:column;gap:8px;margin-top:16px}
.row{position:relative;flex:1 1 0;min-height:0;display:flex;align-items:stretch;background:var(--carta);border:1.5px solid var(--bordo);border-radius:22px;
 box-shadow:0 6px 16px rgba(14,59,34,.10);overflow:hidden}
.row::before{content:"";position:absolute;left:0;top:0;bottom:0;width:8px;background:var(--fascia,var(--acc))}
.pr{flex:none;width:112px;display:flex;align-items:center;justify-content:center;padding:8px 2px 8px 20px}
.pr img,.pp .ph img{max-width:100%;max-height:100%;object-fit:contain;filter:drop-shadow(0 6px 7px rgba(0,0,0,.26))}
.tx{flex:none;width:278px;display:flex;flex-direction:column;justify-content:center;padding-left:10px}
.pn,.n1,.n2{font-weight:700;font-size:30px;line-height:1.1;letter-spacing:-.4px;white-space:nowrap}
.pn{color:var(--ora)}
.og,.cl{font-weight:500;font-size:20px;line-height:1.2;letter-spacing:-.2px;color:var(--dark);margin-top:4px}
.tl{flex:1 1 0;min-width:0;display:flex;gap:8px;padding:8px 8px 8px 6px}
.t{position:relative;flex:1 1 0;min-width:0;border-radius:14px;overflow:hidden;background:#dfe9e0}
.t .ph{position:absolute;inset:0;display:flex;gap:2px;background:#fff}
.t .ph img{flex:1 1 0;min-width:0;height:100%;object-fit:cover}
.t>span{position:absolute;left:0;right:0;bottom:0;z-index:2;color:#fff;font-weight:700;font-size:22px;line-height:1.06;text-align:center;letter-spacing:-.3px;
 padding:26px 4px 9px;background:linear-gradient(180deg,rgba(6,30,16,0) 0%,rgba(6,30,16,.62) 38%,rgba(6,30,16,.93) 100%);text-shadow:0 1px 3px rgba(0,0,0,.55)}
.t small{display:block;font-weight:500;font-size:16px;line-height:1.1;letter-spacing:0;margin-top:2px}
.t.ins>span,.t.mal>span{padding-bottom:13px}
.t.ins::after,.t.mal::after{content:"";position:absolute;left:0;right:0;bottom:0;height:6px;z-index:3;background:#35D07F}
.t.mal::after{background:#FF8456}
.nt{flex:1 1 0;min-width:0;border-radius:14px;background:#EDF7EF;outline:2px dashed #8FC79F;outline-offset:-2px;display:flex;align-items:center;justify-content:center;
 text-align:center;font-weight:700;font-size:22px;line-height:1.14;letter-spacing:-.3px;color:var(--dark);overflow:hidden}
.nt div{text-wrap:balance;padding:6px 10px}
.pp{flex:none;display:flex;align-items:center;justify-content:center;padding:8px 0 8px 20px}
.pp .ph{height:100%;display:flex;align-items:center;justify-content:center}
.pp .piu{flex:none;width:26px;height:26px;border-radius:50%;background:var(--dark);color:#fff;font-weight:700;font-size:22px;line-height:27px;text-align:center;
 margin:0 -3px;z-index:2}
.nu{flex:none;width:58px;display:flex;align-items:center;justify-content:center;padding-left:12px;font-weight:700;font-size:54px;letter-spacing:-2px;color:var(--acc)}
.tx2{flex:none;display:flex;flex-direction:column;justify-content:center;padding-left:12px;min-width:0}
.cl{white-space:nowrap}
.n1{color:var(--acc)}
.n2{color:var(--ora)}
.n2 em{color:var(--dark);margin:0 7px 0 0}
.n1 em{color:var(--dark);margin:0 7px}
.sa{font-weight:700;font-size:17px;line-height:1.2;letter-spacing:-.1px;color:var(--tenue);margin-top:3px;white-space:nowrap}
.pc{font-weight:500;font-size:20px;line-height:1.2;letter-spacing:-.2px;color:var(--dark);margin-top:5px;text-wrap:balance}
.strip{flex:none;margin-top:8px;min-height:60px;border-radius:16px;background:var(--dark);color:#fff;padding:7px 18px 6px;font-weight:500;font-size:20px;line-height:1.18;
 letter-spacing:-.2px;display:flex;align-items:center;gap:15px;overflow:hidden}
.strip .et{flex:none;font-weight:700;font-size:16px;letter-spacing:1px;text-transform:uppercase;color:var(--dark);background:#FFD166;padding:7px 11px 6px;border-radius:9px;white-space:nowrap}
.strip span:last-child{text-wrap:balance}
.strip strong{font-weight:700;color:#BFF0CF}
.piede{flex:none;margin-top:10px;height:46px;display:flex;align-items:center;gap:18px}
.logo{height:46px;display:block}
.cta{font-weight:700;font-size:24px;line-height:1.1;letter-spacing:-.3px;white-space:nowrap}
.cta b{color:var(--acc);font-weight:700}
.legale{position:absolute;left:90px;top:1512px;width:880px;font-weight:500;font-size:14px;line-height:1.25;color:#3f5a48}
.cred{position:absolute;left:90px;top:1556px;width:880px;font-weight:500;font-size:12px;line-height:1.25;color:#5d7765}
"""

JS = """
const E=x=>{x=Math.max(0,Math.min(1,x));return 1-Math.pow(1-x,3)};
const B=x=>{x=Math.max(0,Math.min(1,x));const c=1.55;return 1+(c+1)*Math.pow(x-1,3)+c*Math.pow(x-1,2)};
function render(t){
 document.querySelectorAll('[data-a]').forEach(el=>{const t0=+el.dataset.a,d=+(el.dataset.d||0.5),m=el.dataset.m||'su',x=(t-t0)/d,k=E(x);
  el.style.opacity=Math.min(1,k*1.6);
  el.style.transform=m==='su'?`translateY(${(1-k)*22}px)`:m==='sx'?`translateX(${-(1-k)*46}px)`:m==='pop'?`scale(${x<=0?0.55:0.55+0.45*B(x)})`:'none';});
 document.querySelectorAll('.onda').forEach((el,i)=>{el.style.transform=`translateX(${Math.sin(t*0.5+i*1.9)*14}px)`});
}
"""


def sfondo(seme):
    """Onde chiare in alto e in basso (dove arrivano i comandi di Instagram e TikTok) con bastoncini, spore e ife: solo decorazione."""
    o = ['<svg width="1080" height="1920" viewBox="0 0 1080 1920" style="position:absolute;left:0;top:0"><defs>'
         '<linearGradient id="g1" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#B9E2C6"/><stop offset="1" stop-color="#D9EFDE"/></linearGradient>'
         '<linearGradient id="g2" x1="0" y1="1" x2="1" y2="0"><stop offset="0" stop-color="#AEDDBD"/><stop offset="1" stop-color="#D3ECDA"/></linearGradient>'
         '<clipPath id="c1"><path d="M-40 0H1120V200C960 268 770 150 560 198S190 290 -40 226Z"/></clipPath>'
         '<clipPath id="c2"><path d="M-40 1920H1120V1702C940 1648 760 1758 540 1712S170 1640 -40 1698Z"/></clipPath></defs>'
         '<path class="onda" d="M-40 0H1120V200C960 268 770 150 560 198S190 290 -40 226Z" fill="url(#g1)"/>'
         '<path class="onda" d="M-40 0H1120V136C940 200 770 84 540 138S180 220 -40 164Z" fill="#fff" opacity=".38"/>'
         '<path class="onda" d="M-40 1920H1120V1702C940 1648 760 1758 540 1712S170 1640 -40 1698Z" fill="url(#g2)"/>'
         '<path class="onda" d="M-40 1920H1120V1772C940 1722 760 1820 540 1780S170 1712 -40 1764Z" fill="#fff" opacity=".32"/>']
    rnd = random.Random(seme)
    for clip, y0, y1, n in (("c1", 24, 178, 11), ("c2", 1748, 1896, 12)):
        o.append(f'<g clip-path="url(#{clip})" fill="rgba(27,154,75,.20)" stroke="rgba(27,154,75,.24)">')
        for k in range(n):
            x = 50 + (W - 100) * (k + rnd.uniform(.15, .85)) / n; y = rnd.uniform(y0, y1); a = rnd.uniform(0, 180); s = rnd.uniform(.8, 1.45)
            tr = f'transform="translate({x:.0f} {y:.0f}) rotate({a:.0f}) scale({s:.2f})"'
            tipo = rnd.choice("bbbcchs")
            if tipo == "b":
                o.append(f'<rect x="-21" y="-8" width="42" height="16" rx="8" stroke="none" {tr}/>')
            elif tipo == "c":
                o.append(f'<g stroke="none" {tr}>' + "".join(f'<circle cx="{j * 17 - 26}" cy="{(-1) ** j * 2}" r="7.5"/>' for j in range(rnd.choice((3, 4)))) + "</g>")
            elif tipo == "s":
                o.append(f'<g {tr}><circle r="11" stroke="none"/><circle r="19" fill="none" stroke-width="2.5"/></g>')
            else:
                o.append(f'<g {tr} fill="none" stroke-width="5" stroke-linecap="round"><path d="M-46 6 C-22 -16 4 18 30 -4 S62 2 74 -12"/><path d="M4 8 C12 26 26 30 38 40"/></g>')
        o.append("</g>")
    o.append("</svg>")
    return "".join(o)


def foto_prodotto(nome):
    p = K.FOTO / f"{nome}.png"
    if not p.exists():
        raise SystemExit(f"foto prodotto '{nome}' non presente in kit/assets/foto: va scontornata con kit/scontorna.py")
    return p.as_uri()


def foto_avversita(nome, crediti, usate):
    p = FOTO_AVV / nome
    if not p.exists():
        raise SystemExit(f"foto '{nome}' non presente in {FOTO_AVV.relative_to(REPO)}")
    c = crediti.get(nome)
    if not c or c.get("licenza") not in LICENZE_OK or not c.get("autore") or not c.get("fonte"):
        raise SystemExit(f"foto '{nome}': manca autore, fonte o licenza libera (CC0 o CC BY) in kit/infografiche/foto/crediti.json")
    usate.append(nome)
    return p.as_uri()


def casella(b, t, crediti, usate):
    """Una casella a destra del prodotto: una foto (o due affiancate) con la scritta sopra, oppure una nota di solo testo.
    Le caselle di una riga si dividono lo spazio in parti uguali ("peso": 2 = casella doppia)."""
    peso = b.get("peso", 1)
    if "nota" in b:
        return f'<div class="nt" style="flex:{peso} 1 0" data-z data-a="{t:.2f}" data-m="pop" data-d="0.45"><div>{e(b["nota"])}</div></div>'
    foto = b["foto"] if isinstance(b["foto"], list) else [b["foto"]]
    fuoco = b.get("fuoco"); fuoco = fuoco if isinstance(fuoco, list) else [fuoco] * len(foto)
    img = "".join(f'<img src="{foto_avversita(f, crediti, usate)}"' + (f' style="object-position:{fu}"' if fu else "") + ">" for f, fu in zip(foto, fuoco))
    cls = "t" + {"ins": " ins", "mal": " mal"}.get(b.get("tipo"), "")
    return (f'<div class="{cls}" style="flex:{peso} 1 0" data-a="{t:.2f}" data-m="pop" data-d="0.45"><div class="ph">{img}</div>'
            f'<span data-z>{e(b["nome"])}' + (f'<small>{e(b["sotto"])}</small>' if b.get("sotto") else "") + "</span></div>")


def riga_agente(r, i, t0, sp, crediti, usate):
    """Riga "chi controlla cosa": confezione, nome del prodotto con il microrganismo, poi le caselle di ciò che controlla."""
    o = [f'<div class="row" style="--fascia:{r.get("fascia", "var(--acc)")}" data-a="{t0:.2f}" data-m="sx" data-d="0.55">',
         f'<div class="pr" data-a="{t0 + .12:.2f}" data-m="pop"><img src="{foto_prodotto(r["foto"])}"></div>',
         f'<div class="tx" data-z><div class="pn">{e(r["prodotto"])}</div><div class="og">{e(r["organismo"])}</div></div><div class="tl">']
    o += [casella(b, t0 + .34 + j * .1, crediti, usate) for j, b in enumerate(r["bersagli"])]
    o.append("</div></div>")
    return "".join(o)


def riga_coppia(r, i, t0, sp, crediti, usate):
    """Riga "due prodotti insieme": le due confezioni con il più in mezzo, i due nomi (verde il primo, arancione il secondo) con le
    colture, e le caselle di quello che controllano (bordo verde insetti e acari, arancione malattie).
    Con "numerate" e "perche" diventa la riga tecnica: numero, nomi su una riga, sostanze attive e perché si usano insieme."""
    wf = sp.get("larghezza_foto", 64); wt = sp.get("larghezza_testo", 300); num = sp.get("numerate"); ov = sp.get("sovrapposizione", 3)
    o = [f'<div class="row" style="--fascia:{r.get("fascia", "var(--acc)")}" data-a="{t0:.2f}" data-m="sx" data-d="0.55">']
    if num:
        o.append(f'<div class="nu" data-z data-a="{t0 + .08:.2f}" data-m="pop">{i + 1}</div>')
    largo = wf * 2 + 26 - 2 * ov + (8 if num else 20)
    o.append(f'<div class="pp" style="width:{largo}px;padding-left:{8 if num else 20}px" data-a="{t0 + .12:.2f}" data-m="pop">'
             f'<div class="ph" style="width:{wf}px"><img src="{foto_prodotto(r["foto"][0])}"></div><div class="piu" style="margin:0 -{ov}px">+</div>'
             f'<div class="ph" style="width:{wf}px"><img src="{foto_prodotto(r["foto"][1])}"></div></div>')
    col2 = "var(--acc)" if sp.get("stesso_colore") else "var(--ora)"
    if r.get("perche"):
        o.append(f'<div class="tx2" style="width:{wt}px" data-z><div class="n1">{e(r["prodotti"][0])}<em>+</em><span style="color:{col2}">{e(r["prodotti"][1])}</span></div>'
                 + (f'<div class="sa">{e(r["sostanze"])}</div>' if r.get("sostanze") else "") + f'<div class="pc">{e(r["perche"])}</div></div>')
    else:
        o.append(f'<div class="tx2" style="width:{wt}px" data-z><div class="n1">{e(r["prodotti"][0])}</div>'
                 f'<div class="n2" style="color:{col2}"><em>+</em>{e(r["prodotti"][1])}</div>'
                 + (f'<div class="cl">{e(r["colture"])}</div>' if r.get("colture") else "") + "</div>")
    o.append('<div class="tl">')
    o += [casella(b, t0 + .34 + j * .1, crediti, usate) for j, b in enumerate(r["bersagli"])]
    o.append("</div></div>")
    return "".join(o)


def titolo(sp, t):
    """Titolo su una o due righe: riga semplice in verde scuro, [riga] in bianco su blocco verde, {riga} su blocco arancione."""
    righe = sp["titolo"] if isinstance(sp["titolo"], list) else [sp["titolo"]]
    o = []
    for k, x in enumerate(righe):
        cls = {"[": "b", "{": "o"}.get(x[:1], "")
        o.append(f'<span{" class=" + cls if cls else ""} data-z data-a="{t + k * .25:.2f}">{e(x.strip("[]{}"))}</span>')
    stile = f' style="--t1:{sp["corpo_titolo"]}px"' if sp.get("corpo_titolo") else ""
    return f"<h1{stile}>" + "".join(o) + "</h1>", t + len(righe) * .25


def costruisci(sp, crediti):
    usate = []
    for r in sp["righe"]:
        if r.get("attesa"):
            print("riga in attesa, non entra nell'immagine:", " + ".join(r.get("prodotti", [r.get("prodotto", "")])), "|", r["attesa"])
    sp["righe"] = [r for r in sp["righe"] if not r.get("attesa")]
    if len(sp["righe"]) > MAX_RIGHE:
        raise SystemExit(f"{len(sp['righe'])} righe: con più di {MAX_RIGHE} le scritte diventano troppo piccole (correzione di Valerio del 10/12/2026)")
    coppie = sp.get("riga") == "coppia"
    o = ['<!doctype html><html lang="it"><head><meta charset="utf-8"><style>', CSS, sp.get("css", ""), "</style></head><body>", sfondo(sp.get("seme", 4)), '<div id="z">']
    h1, t = titolo(sp, 0.15)
    o.append(h1)
    leg = ""
    if sp.get("legenda"):
        leg = f'<span class="leg" data-z><i></i>{e(sp["legenda"][0])}<i class="a"></i>{e(sp["legenda"][1])}</span>'
    o.append(f'<div class="sub" data-a="{t:.2f}"><span data-z>{e(sp["sottotitolo"])}</span>{leg}</div><div class="rows">')
    t += 0.5; passo = sp.get("passo", 0.72)
    for i, r in enumerate(sp["righe"]):
        o.append((riga_coppia if coppie else riga_agente)(r, i, t + i * passo, sp, crediti, usate))
    o.append("</div>")
    t = t + len(sp["righe"]) * passo + 0.35
    if sp.get("striscia"):
        s = sp["striscia"]
        o.append(f'<div class="strip" data-z data-a="{t:.2f}"><span class="et">{e(s["etichetta"])}</span><span>{colora(s["testo"])}</span></div>')
        t += 0.4
    o.append(f'<div class="piede" data-a="{t:.2f}"><img class="logo" data-z src="{K.LOGO.as_uri()}"><div class="cta" data-z>{colora(sp["invito"])}</div></div></div>')
    tfine = t + 0.6
    aut = []
    for n in usate:
        c = crediti[n]
        if c["licenza"] == "CC BY" and c["autore"] not in aut:
            aut.append(c["autore"])
    cred = "Foto di insetti e malattie da iNaturalist, licenze CC0 e CC BY" + (" (CC BY: " + ", ".join(aut) + ")." if aut else ".")
    o.append(f'<div class="legale" data-a="{t + .15:.2f}">{e(K.DISC)}</div><div class="cred" data-a="{t + .25:.2f}">{e(cred)}</div>')
    o.append(f"<script>const TFINE={tfine:.2f};{JS}</script></body></html>")
    return "".join(o), usate, tfine


def node(*args):
    r = subprocess.run(["node", str(KIT / "infografica.js"), *[str(a) for a in args]], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("resa fallita:\n" + r.stderr[-1500:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def testi_scheda(sp):
    """Tutti i testi che finiscono nell'immagine, senza i nomi dei prodotti (che possono contenere marchi)."""
    tit = sp["titolo"] if isinstance(sp["titolo"], list) else [sp["titolo"]]
    parti = [" ".join(tit), sp["sottotitolo"], sp["invito"], " ".join(sp.get("legenda", []))]
    if sp.get("striscia"):
        parti += [sp["striscia"]["etichetta"], sp["striscia"]["testo"]]
    for r in sp["righe"]:
        if r.get("attesa"):
            continue
        parti += [r.get("organismo", ""), r.get("colture", ""), r.get("perche", ""), r.get("sostanze", "")]
        parti += [b.get("nome", "") + " " + b.get("sotto", "") + " " + b.get("nota", "") for b in r.get("bersagli", [])]
    return " ".join(parti)


def controlla_testi(sp, didascalia):
    err = []
    for dove, testo in (("immagine", testi_scheda(sp)), ("didascalia", didascalia)):
        low = testo.lower()
        for p in K.PRODUTTORI:
            if K._parola(p, low):
                err.append(f"{dove}: nome di produttore '{p}' (regola: mai citare i produttori)")
        for p in K.ASSOLUTE:
            if K._parola(p, low):
                err.append(f"{dove}: parola assoluta vietata '{p}'")
        for p in K.PREZZI:
            if K._parola(p, low):
                err.append(f"{dove}: prezzi e promozioni vietati '{p}'")
        for p, msg in K.PAROLE_NO.items():
            if K._parola(p, low):
                err.append(f"{dove}: {msg}")
        if "4395" in testo:
            err.append(f"{dove}: numero WhatsApp sbagliato (4395): quello giusto è 393 666 4394")
        if K.RE_DOSE.search(testo):
            err.append(f"{dove}: c'è una dose ({K.RE_DOSE.search(testo).group(0)}): nelle infografiche le dosi non si scrivono")
    tag = re.findall(r"#[\wà-ù]+", didascalia)
    if not 1 <= len(tag) <= 5:
        err.append(f"didascalia: {len(tag)} hashtag (la bacheca ne vuole al massimo 5)")
    if "#" in "\n".join(didascalia.strip().splitlines()[:-1]):
        err.append("didascalia: gli hashtag vanno solo nell'ultima riga")
    if "#studio4srl" not in didascalia:
        err.append("didascalia: manca #studio4srl")
    if K.DISC not in didascalia:
        err.append("didascalia: manca la frase obbligatoria sui prodotti fitosanitari")
    if len(didascalia) > 2200:
        err.append(f"didascalia di {len(didascalia)} caratteri: Instagram ne accetta 2.200")
    return err


def guida(src, dst):
    """Disegna sopra l'immagine la zona sicura, i ritagli 4:5 e 3:4 e lo schema dei comandi di Instagram (solo per il controllo)."""
    im = Image.open(src).convert("RGBA"); ov = Image.new("RGBA", im.size, (0, 0, 0, 0)); dr = ImageDraw.Draw(ov)
    R = (230, 30, 30, 60)
    dr.rectangle([0, 0, W, ZONA["y0"]], fill=R); dr.rectangle([0, ZONA["y1"], W, HH], fill=R)
    dr.rectangle([0, ZONA["y0"], ZONA["x0"], ZONA["y1"]], fill=R); dr.rectangle([ZONA["x1"], ZONA["y0"], W, ZONA["y1"]], fill=R)
    for y in FEED_45: dr.line([0, y, W, y], fill=(0, 90, 255, 255), width=4)
    for y in GRIGLIA_34: dr.line([0, y, W, y], fill=(160, 0, 200, 255), width=4)
    for y in (1090, 1210, 1330, 1450, 1570, 1690): dr.ellipse([975, y - 38, 1051, y + 38], outline=(20, 20, 20, 230), width=6)
    for y, w in ((1640, 420), (1705, 700), (1765, 520)): dr.rounded_rectangle([40, y, 40 + w, y + 36], 12, fill=(20, 20, 20, 150))
    dr.rounded_rectangle([40, 110, 260, 160], 12, fill=(20, 20, 20, 150))
    Image.alpha_composite(im, ov).convert("RGB").save(dst, quality=88)


def main():
    if len(sys.argv) < 2:
        raise SystemExit(__doc__)
    scheda = Path(sys.argv[1]); sp = json.loads(scheda.read_text(encoding="utf-8"))
    prova = "--prova" in sys.argv; solo_img = "--solo-immagine" in sys.argv
    crediti = json.loads((FOTO_AVV / "crediti.json").read_text(encoding="utf-8"))
    didascalia = sp["didascalia"].strip() + "\n"
    html, usate, tfine = costruisci(sp, crediti)
    controlla_logo(html)
    err = controlla_testi(sp, didascalia)
    for n in dict.fromkeys(usate):
        if crediti[n]["licenza"] == "CC BY" and crediti[n]["autore"] not in didascalia:
            err.append(f"didascalia: manca l'autore della foto CC BY '{n}' ({crediti[n]['autore']}): la licenza chiede di citarlo")
    tmp = Path("/tmp") / f"infografica_{sp['id']}"; shutil.rmtree(tmp, ignore_errors=True); (tmp / "f").mkdir(parents=True)
    (tmp / "p.html").write_text(html, encoding="utf-8")
    dur = float(sp.get("durata", 15))
    es = node("fermo", tmp / "p.html", tmp / "fermo.png", dur, json.dumps(ZONA))
    for f in es["fuori"]:
        err.append(f"esce dalla zona sicura {ZONA}: {f}")
    for s in es["stretti"]:
        err.append(f"scritta che non entra nella sua casella (non si rimpicciolisce: cambia la parola o la griglia): {s}")
    for r in es["rotte"]:
        err.append(f"immagine che non si carica: {r}")
    print("ingombro di ciò che si legge:", es["ingombro"], "| zona sicura:", ZONA, "| altezza delle righe:", es.get("righe"))
    guida(tmp / "fermo.png", tmp / "prova.jpg")
    if err:
        print("\n".join("ERRORE: " + x for x in err))
        if not prova:
            raise SystemExit(f"{len(err)} errori: niente uscita (guarda {tmp}/prova.jpg)")
    if prova:
        print("prova:", tmp / "prova.jpg", "| animazione finita a", round(tfine, 2), "s"); return
    out = REPO / "infografiche"; out.mkdir(exist_ok=True)
    png = out / f"{sp['id']}.png"; shutil.copy(tmp / "fermo.png", png)
    (KIT / "infografiche" / f"{sp['id']}_didascalia.txt").write_text(didascalia, encoding="utf-8")
    print("immagine:", png)
    if not solo_img:
        n = int(round(dur * FPS))
        node("animato", tmp / "p.html", tmp / "f", FPS, n, 4)
        mp4 = out / f"{sp['id']}.mp4"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{tmp}/f/f_%05d.jpg", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                        "-t", str(dur), "-vf", "scale=in_range=full:out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "slow",
                        "-crf", "17", "-profile:v", "high", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
                        "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(mp4)], check=True)
        print("video:", mp4, f"({dur:.0f} s, animazione finita a {tfine:.1f} s)")
    print("foto usate:", ", ".join(dict.fromkeys(usate)))


if __name__ == "__main__":
    main()
