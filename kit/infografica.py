#!/usr/bin/env python3
"""STUDIO 4 MEDIA — infografica a immagine singola 1080x1920 per Reel Instagram e TikTok.

Una tabella "chi controlla cosa": a sinistra il prodotto (foto scontornata del kit), a destra le foto di insetti e malattie
che ha in etichetta. Esce come immagine (png) e come video muto in cui le righe compaiono una alla volta e poi l'immagine resta ferma.

Uso:  python3 kit/infografica.py kit/infografiche/<id>.json [--prova] [--solo-immagine]
      --prova           scrive solo /tmp/infografica_<id>/prova.jpg con la zona sicura e i ritagli disegnati sopra
      --solo-immagine   non monta il video

Scrive infografiche/<id>.png, infografiche/<id>.mp4 e kit/infografiche/<id>_didascalia.txt.

Regole (bacheca e note di progetto), controllate qui e bloccanti:
  - tutto quello che si legge sta nella zona che Instagram e TikTok non coprono (ZONA); fuori restano solo sfondo e crediti;
  - logo sempre senza sfondo bianco, senza riquadro e senza ombra (Valerio 9/12/2026);
  - mai nomi dei produttori, mai parole assolute, mai prezzi, "nematodi" e non "galle", numero WhatsApp 393 666 4394;
  - foto prodotto solo da kit/assets/foto (scontorni fatti con kit/scontorna.py);
  - ogni foto di insetto o malattia deve avere autore e licenza in kit/infografiche/foto/crediti.json (solo CC0 o CC BY);
  - didascalia: frase obbligatoria sui fitosanitari, al massimo 5 hashtag nell'ultima riga.
I dati (colture, avversità, serra o campo) si rileggono sulle etichette prima di scrivere la scheda: il programma non può farlo.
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
ZONA = {"x0": 65, "x1": 950, "y0": 285, "y1": 1500}
FEED_45 = (285, 1635)       # ritaglio 4:5 dell'anteprima nel feed di Instagram
GRIGLIA_34 = (240, 1680)    # ritaglio 3:4 della griglia del profilo
FPS = 30
FOTO_AVV = KIT / "infografiche" / "foto"
LICENZE_OK = ("CC0", "CC BY")
RE_LOGO_FONDO = re.compile(r"(#lcard|#logo|\.logo)[^{]*\{[^}]*(background(-color)?:\s*(#fff\b|#ffffff|white|rgba?\(255,\s*255,\s*255)|box-shadow|drop-shadow)", re.I)


def controlla_logo(html):
    m = RE_LOGO_FONDO.search(html)
    if m:
        raise SystemExit(f"logo con sfondo bianco, riquadro o ombra ({m.group(0)[:80]}...): il logo va sempre senza sfondo")


def e(s):
    """Testo della scheda -> HTML: si scrive in chiaro, *corsivo* per i nomi scientifici, | per andare a capo."""
    s = H.escape(str(s), quote=False)
    s = re.sub(r"\*([^*]+)\*", r"<i>\1</i>", s)
    return s.replace("|", "<br>")


CSS = K.FONT + """
*{box-sizing:border-box;margin:0;padding:0}
:root{--acc:#1B9A4B;--dark:#0E3B22;--ora:#DF502E;--carta:#FFFFFF;--bordo:#D5E6D8;--tenue:#4F6B58}
body{width:1080px;height:1920px;position:relative;overflow:hidden;font-family:P,sans-serif;color:var(--dark);
 background:linear-gradient(172deg,#F6FBF6 0%,#E6F3E8 48%,#CFE8D6 100%)}
i{font-style:italic}
.deco{position:absolute;border-radius:50%;pointer-events:none}
#z{position:absolute;left:65px;top:285px;width:885px;height:1215px;display:flex;flex-direction:column}
#hd{display:flex;align-items:center;justify-content:space-between;height:52px;flex:none}
.logo{height:50px;display:block}
.dove{font-weight:700;font-size:19px;letter-spacing:2.2px;text-transform:uppercase;color:#fff;background:var(--acc);padding:9px 18px 8px;border-radius:40px;white-space:nowrap}
h1{font-weight:800;font-size:60px;line-height:1.02;letter-spacing:-1.6px;margin-top:12px;white-space:nowrap;flex:none}
h1 b{color:var(--acc);font-weight:800}
.sub{font-weight:700;font-size:28px;line-height:1.1;color:var(--ora);margin-top:4px;letter-spacing:-.3px;white-space:nowrap;flex:none}
.cols{display:flex;gap:0;margin-top:11px;height:32px;flex:none;border-radius:11px;overflow:hidden;background:var(--dark);color:#fff;font-weight:700;font-size:15.5px;
 letter-spacing:1.6px;text-transform:uppercase;align-items:center}
.cols div{padding:0 14px;white-space:nowrap}
.cols .c2{border-left:2px solid rgba(255,255,255,.28)}
.rows{display:flex;flex-direction:column;gap:7px;margin-top:7px;flex:none}
.row{position:relative;display:flex;align-items:stretch;background:var(--carta);border:1.5px solid var(--bordo);border-radius:20px;
 box-shadow:0 5px 14px rgba(14,59,34,.09);overflow:hidden;flex:none}
.row::before{content:"";position:absolute;left:0;top:0;bottom:0;width:7px;background:var(--fascia,var(--acc))}
.pr{flex:none;display:flex;align-items:center;justify-content:center;padding:6px 2px 6px 15px}
.pr img{max-width:100%;max-height:100%;object-fit:contain;filter:drop-shadow(0 6px 7px rgba(0,0,0,.26))}
.tx{flex:none;display:flex;flex-direction:column;justify-content:center;padding:0 4px 0 8px;overflow:hidden}
.sp{font-weight:700;font-size:19.5px;line-height:1.08;letter-spacing:-.35px}
.ce{font-weight:500;font-size:14.5px;line-height:1.15;color:var(--tenue);margin-top:2px}
.pn{font-weight:800;font-size:22px;line-height:1.08;color:var(--ora);margin-top:6px;letter-spacing:-.4px}
.tp{align-self:flex-start;font-weight:700;font-size:12.5px;letter-spacing:.9px;text-transform:uppercase;color:var(--acc);background:#E5F4E9;
 padding:4px 8px 3px;border-radius:7px;margin-top:6px;white-space:nowrap}
.fr{flex:none;width:30px;display:flex;align-items:center;justify-content:center}
.fr span{width:26px;height:26px;border-radius:50%;background:var(--acc);display:flex;align-items:center;justify-content:center}
.fr svg{width:14px;height:14px}
.tl{flex:1;display:flex;gap:7px;padding:7px 8px 7px 5px;min-width:0}
.t{position:relative;border-radius:13px;overflow:hidden;background:#dfe9e0;flex:0 0 var(--wt,126px);min-width:0}
.t img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.t span{position:absolute;left:0;right:0;bottom:0;z-index:2;color:#fff;font-weight:700;font-size:20.5px;line-height:1.05;text-align:center;letter-spacing:-.45px;
 padding:26px 3px 7px;background:linear-gradient(180deg,rgba(6,30,16,0) 0%,rgba(6,30,16,.66) 40%,rgba(6,30,16,.92) 100%);text-shadow:0 1px 3px rgba(0,0,0,.6)}
.t span small{display:block;font-weight:500;font-size:13px;letter-spacing:0;opacity:.92;margin-top:1px;font-style:italic}
.t span small.d{font-style:normal}
.t span.lungo{font-size:18.5px;letter-spacing:-.55px}
.nt{flex:1 1 0;min-width:0;border-radius:13px;background:#F1F8F2;border:1.5px dashed #9CCBA8;padding:7px 11px;display:flex;flex-direction:column;justify-content:center;
 font-weight:500;font-size:16.5px;line-height:1.19;letter-spacing:-.2px;overflow:hidden}
.nt div{text-wrap:balance}
.nt b{display:block;font-weight:800;font-size:12.5px;letter-spacing:1.3px;text-transform:uppercase;color:var(--ora);margin-bottom:3px}
.nt strong{font-weight:700}
.strip{margin-top:8px;flex:none;border-radius:15px;background:var(--dark);color:#fff;padding:9px 16px 8px;font-weight:500;font-size:17.5px;line-height:1.2;letter-spacing:-.15px;display:flex;align-items:center;gap:13px;overflow:hidden}
.strip .et{flex:none;font-weight:800;font-size:14px;letter-spacing:1.4px;text-transform:uppercase;color:var(--dark);background:#FFD166;padding:6px 10px 5px;border-radius:8px;white-space:nowrap}
.strip span:last-child{text-wrap:balance}
.strip strong{font-weight:700;color:#BFF0CF}
.piede{margin-top:auto;flex:none;display:flex;flex-direction:column;gap:3px;padding-top:6px}
.cta{font-weight:700;font-size:19px;line-height:1.15;letter-spacing:-.2px;white-space:nowrap}
.cta b{color:var(--acc);font-weight:800}
.legale{font-weight:500;font-size:13.5px;line-height:1.2;color:#3f5a48;letter-spacing:-.1px}
.cred{position:absolute;left:65px;width:885px;top:1512px;font-weight:500;font-size:12.5px;line-height:1.25;color:#5d7765;letter-spacing:-.1px}
"""

FRECCIA = '<svg viewBox="0 0 14 14"><path d="M4.2 1.8 L9.6 7 L4.2 12.2" fill="none" stroke="#fff" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'

JS = """
const E=x=>{x=Math.max(0,Math.min(1,x));return 1-Math.pow(1-x,3)};
const B=x=>{x=Math.max(0,Math.min(1,x));const c=1.55;return 1+(c+1)*Math.pow(x-1,3)+c*Math.pow(x-1,2)};
function render(t){
 document.querySelectorAll('[data-a]').forEach(el=>{const t0=+el.dataset.a,d=+(el.dataset.d||0.5),m=el.dataset.m||'su',x=(t-t0)/d,k=E(x);
  el.style.opacity=Math.min(1,k*1.6);
  el.style.transform=m==='su'?`translateY(${(1-k)*22}px)`:m==='sx'?`translateX(${-(1-k)*46}px)`:m==='pop'?`scale(${x<=0?0.55:0.55+0.45*B(x)})`:'none';});
 document.querySelectorAll('.deco').forEach((el,i)=>{el.style.transform=`translate(${Math.sin(t*0.42+i*1.7)*16}px,${Math.cos(t*0.36+i*2.1)*14}px)`});
 const f=TFINE; document.querySelectorAll('.fr span').forEach((el,i)=>{const p=t>f?(1+0.11*Math.max(0,Math.sin((t-f)*2.6-i*0.55))):1;el.style.transform=`scale(${p})`});
}
"""


def motivo(seme, y0, y1, n):
    """Bastoncini, catenelle di spore e ife: solo decorazione, fuori dalla zona che si legge."""
    rnd = random.Random(seme); o = []
    for _ in range(n):
        x, y, a, s = rnd.uniform(20, W - 20), rnd.uniform(y0, y1), rnd.uniform(0, 180), rnd.uniform(.75, 1.5)
        tr = f'transform="translate({x:.0f} {y:.0f}) rotate({a:.0f}) scale({s:.2f})"'
        tipo = rnd.choice("bbbcchs")
        if tipo == "b":
            o.append(f'<rect x="-21" y="-8" width="42" height="16" rx="8" {tr}/>')
        elif tipo == "c":
            o.append(f'<g {tr}>' + "".join(f'<circle cx="{k * 17 - 26}" cy="{(-1) ** k * 2}" r="7.5"/>' for k in range(rnd.choice((3, 4)))) + "</g>")
        elif tipo == "s":
            o.append(f'<g {tr}><circle r="11"/><circle r="19" fill="none" stroke-width="2.5"/></g>')
        else:
            o.append(f'<g {tr} fill="none" stroke-width="5" stroke-linecap="round"><path d="M-46 6 C-22 -16 4 18 30 -4 S62 2 74 -12"/><path d="M4 8 C12 26 26 30 38 40"/>'
                     f'<circle cx="74" cy="-12" r="6" fill="rgba(27,154,75,.13)" stroke="none"/><circle cx="38" cy="40" r="6" fill="rgba(27,154,75,.13)" stroke="none"/></g>')
    return (f'<svg class="mot" width="{W}" height="{HH}" viewBox="0 0 {W} {HH}" fill="rgba(27,154,75,.11)" stroke="rgba(27,154,75,.15)" '
            f'style="position:absolute;left:0;top:0">' + "".join(o) + "</svg>")


_FONT_SCRITTA = None


def larghezza_scritta(testo, corpo=20.5, spazio=-0.45):
    """Larghezza in pixel di una riga della scritta dei riquadri (Poppins Bold), per stringere le parole lunghe."""
    global _FONT_SCRITTA
    if _FONT_SCRITTA is None:
        from PIL import ImageFont
        _FONT_SCRITTA = ImageFont.truetype(str(KIT / "fonts" / "Poppins-Bold.ttf"), 82)
    return (_FONT_SCRITTA.getlength(testo) / 82 * corpo) + spazio * len(testo)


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


def riga_agente(r, i, t0, sp, crediti, usate):
    """Riga "chi controlla cosa": prodotto a sinistra, foto delle avversità (ed eventuale nota) a destra."""
    wp = r.get("larghezza_foto", sp.get("larghezza_foto", 100)); wt = sp.get("larghezza_testo", 196)
    wt_riq = sp.get("larghezza_riquadro", 126)
    o = [f'<div class="row" style="height:{sp["altezza_riga"]}px;--fascia:{r.get("fascia", "var(--acc)")}" data-a="{t0:.2f}" data-m="sx" data-d="0.55">']
    o.append(f'<div class="pr" style="width:{wp + 17}px" data-a="{t0 + .12:.2f}" data-m="pop"><img src="{foto_prodotto(r["foto"])}"></div>')
    o.append(f'<div class="tx" style="width:{wt}px" data-z><div class="sp">{e(r["nome"])}</div>'
             + (f'<div class="ce">{e(r["ceppo"])}</div>' if r.get("ceppo") else "")
             + f'<div class="pn">{e(r["prodotto"])}</div>'
             + (f'<div class="tp">{e(r["tipo"])}</div>' if r.get("tipo") else "") + "</div>")
    o.append(f'<div class="fr" data-a="{t0 + .3:.2f}" data-m="pop"><span>{FRECCIA}</span></div><div class="tl">')
    for j, b in enumerate(r["bersagli"]):
        fl = f' style="flex:{b["peso"]} 1 0"' if b.get("peso") else ""
        pic = f' style="object-position:{b["fuoco"]}"' if b.get("fuoco") else ""
        lungo = ' class="lungo"' if not b.get("peso") and max(larghezza_scritta(x) for x in b["nome"].split("|")) > wt_riq - 14 else ""
        o.append(f'<div class="t"{fl} data-a="{t0 + .36 + j * .1:.2f}" data-m="pop" data-d="0.45"><img src="{foto_avversita(b["foto"], crediti, usate)}"{pic}>'
                 f'<span{lungo} data-z>{e(b["nome"])}' + (f'<small>{e(b["sotto"])}</small>' if b.get("sotto") else "")
                 + (f'<small class="d">{e(b["dove"])}</small>' if b.get("dove") else "") + "</span></div>")
    if r.get("nota"):
        n = r["nota"]; fl = f' style="flex:{n["peso"]} 1 0"' if n.get("peso") else ""
        o.append(f'<div class="nt"{fl} data-z data-a="{t0 + .36 + len(r["bersagli"]) * .1:.2f}" data-m="pop" data-d="0.45"><b>{e(n.get("titolo", "Da sapere"))}</b>'
                 f'<div>{e(n["testo"])}</div></div>')
    o.append("</div></div>")
    return "".join(o)


def costruisci(sp, crediti):
    usate = []
    t = 0.15
    o = ['<!doctype html><html lang="it"><head><meta charset="utf-8"><style>', CSS, sp.get("css", ""), "</style></head><body>"]
    for k, (x, y, d, c) in enumerate([(-190, -150, 560, "rgba(27,154,75,.10)"), (760, 60, 420, "rgba(223,80,46,.07)"), (-160, 1500, 520, "rgba(27,154,75,.10)"),
                                      (700, 1560, 560, "rgba(27,154,75,.13)"), (420, 1700, 300, "rgba(223,80,46,.06)")]):
        o.append(f'<div class="deco" style="left:{x}px;top:{y}px;width:{d}px;height:{d}px;background:{c}"></div>')
    o.append(motivo(4, 18, 232, 13) + motivo(7, 1575, 1900, 19))
    o.append('<div id="z">')
    o.append(f'<div id="hd" data-a="{t:.2f}"><img class="logo" data-z src="{K.LOGO.as_uri()}"><div class="dove" data-z>{e(sp["dove"])}</div></div>')
    o.append(f'<h1 data-z data-a="{t + .2:.2f}">{e(sp["titolo"]).replace("[", "<b>").replace("]", "</b>")}</h1>')
    o.append(f'<div class="sub" data-z data-a="{t + .4:.2f}">{e(sp["sottotitolo"])}</div>')
    c = sp["colonne"]; w1 = sp.get("larghezza_foto", 100) + 17 + sp.get("larghezza_testo", 196) + 30
    o.append(f'<div class="cols" data-a="{t + .75:.2f}"><div style="width:{w1}px" data-z>{e(c[0])}</div><div class="c2" data-z>{e(c[1])}</div></div>')
    o.append('<div class="rows">')
    t = 1.25; passo = sp.get("passo", 0.72)
    for i, r in enumerate(sp["righe"]):
        o.append(riga_agente(r, i, t + i * passo, sp, crediti, usate))
    o.append("</div>")
    t = t + len(sp["righe"]) * passo + 0.35
    if sp.get("striscia"):
        s = sp["striscia"]
        o.append(f'<div class="strip" data-z data-a="{t:.2f}"><span class="et">{e(s["etichetta"])}</span><span>{e(s["testo"]).replace("{", "<strong>").replace("}", "</strong>")}</span></div>')
        t += 0.4
    o.append(f'<div class="piede" data-a="{t:.2f}"><div class="cta" data-z>{e(sp["invito"]).replace("[", "<b>").replace("]", "</b>")}</div>'
             f'<div class="legale" data-z>{e(K.DISC)}</div></div>')
    o.append("</div>")
    tfine = t + 0.6
    aut = []
    for n in usate:
        c = crediti[n]
        if c["licenza"] == "CC BY" and c["autore"] not in aut:
            aut.append(c["autore"])
    cred = "Foto di insetti e malattie da iNaturalist, licenze CC0 e CC BY" + (" (CC BY: " + ", ".join(aut) + ")." if aut else ".")
    o.append(f'<div class="cred" data-a="{t + .2:.2f}">{e(cred)}</div>')
    o.append(f"<script>const TFINE={tfine:.2f};{JS}</script></body></html>")
    return "".join(o), usate, tfine


def node(*args):
    r = subprocess.run(["node", str(KIT / "infografica.js"), *[str(a) for a in args]], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit("resa fallita:\n" + r.stderr[-1500:])
    return json.loads(r.stdout.strip().splitlines()[-1])


def testi_scheda(sp):
    """Tutti i testi che finiscono nell'immagine, senza i nomi dei prodotti (che possono contenere marchi)."""
    parti = [sp["titolo"], sp["sottotitolo"], sp["dove"], sp["invito"], " ".join(sp["colonne"])]
    if sp.get("striscia"):
        parti += [sp["striscia"]["etichetta"], sp["striscia"]["testo"]]
    for r in sp["righe"]:
        parti += [r.get("nome", ""), r.get("ceppo", ""), r.get("tipo", "")]
        parti += [b["nome"] + " " + b.get("sotto", "") + " " + b.get("dove", "") for b in r.get("bersagli", [])]
        if r.get("nota"):
            parti += [r["nota"].get("titolo", ""), r["nota"]["testo"]]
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
        err.append(f"testo che non entra nel suo riquadro: {s}")
    for r in es["rotte"]:
        err.append(f"immagine che non si carica: {r}")
    print("ingombro di ciò che si legge:", es["ingombro"], "| zona sicura:", ZONA)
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
