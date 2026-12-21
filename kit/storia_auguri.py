#!/usr/bin/env python3
"""STUDIO 4 MEDIA — storia di auguri con gli orari delle feste (1080x1920, Instagram e TikTok).

Nata il 21/12/2026 dalla richiesta di Valerio: "mi fai una foto per le storie di Instagram e TikTok per i giorni di chiusura di
Natale, in cui auguriamo buone feste ai nostri clienti [...] saremo aperti fino alle 12 [...] mettiamo direttamente, riapriremo il 28"
e "in stile l'offerta [...] in quello stile lì come design".

Lo stile è quello della storia "super offerta" del Turbo Root (kit/carosello_promo.py, 9/12/2026): fondo chiaro sfumato del kit,
logo a colori in alto a destra SENZA sfondo, titolo grande scuro con l'ultima riga più piccola in verde, immagine al centro su un
cerchio con il bollino arancione girato, riquadro scuro con le scritte grandi. Al posto del sacco c'è l'albero di Natale in 3D
(kit/assets/auguri/albero_natale_3d.png, disegnato da kit/auguri/3d/), al posto del prezzo i giorni e gli orari.

Due temi (campo "tema" della specifica):
  - chiaro (predefinito): come la storia "super offerta", logo a colori sul fondo chiaro;
  - "scuro": il verde scuro del banner "Offerta al banco" (kit/assets/offerte/turbo_root_offerta_tiktok.html), titolo bianco, riquadro
    bianco, etichetta arancione in alto; il logo resta a colori e senza sfondo (gli si toglie solo il filo bianco dei bordi).

Uso:  python3 kit/storia_auguri.py kit/auguri/<id>.json [--prova]
      scrive kit/auguri/<cartella o id>/<uscita>.jpg; con --prova anche <uscita>_telefono.jpg (come si vede in TikTok e Instagram).

Controlli (il programma si ferma):
  - il logo non ha riquadro bianco né ombra (Valerio, 9/12: "Il logo SEMPRE senza sfondo bianco");
  - logo, titolo, bollino e riquadro degli orari stanno nella zona che il telefono non taglia e non copre (x 114-906, y 312-1450:
    Valerio, 10/12, "devono entrare bene quando vengono visualizzati nel telefono") e nessuna scritta esce dal suo riquadro;
  - il giorno della settimana lo calcola il programma dalla data (non si scrive a mano);
  - nei testi non ci sono prezzi né il numero WhatsApp sbagliato.
Le decorazioni (palline appese, stelline, regali, collina in basso) possono stare fuori dalla zona: non portano informazioni.
Fuori dalla zona non si scrive nulla.
"""
import datetime, json, os, re, subprocess, sys
from pathlib import Path
from PIL import Image

KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT))
import s4kit  # noqa: E402

X0, X1 = 114, 906            # come kit/infografica.py: colonna che il telefono non taglia
Y0, Y1 = 312, 1450           # sopra: barra di stato, ricerca, intestazione della storia; sotto: didascalia e comandi
MARGINE_LATI = 4
GIORNI = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]
ARANCIO, VERDE = "#DF502E", "#1B9A4B"
RE_LOGO_FONDO = re.compile(r"(#lcard|#logo|\.logo)[^{]*\{[^}]*(background(-color)?:\s*(#fff\b|#ffffff|white|rgba?\(255,\s*255,\s*255)|box-shadow|drop-shadow)", re.I)
RE_VIETATI = re.compile(r"€|\beuro\b|\bIVA\b|sconto|4395", re.I)

CSS = s4kit.FONT + """
*{margin:0;box-sizing:border-box}
body{width:1080px;height:1920px;position:relative;overflow:hidden;font-family:P,sans-serif;color:var(--dk);
 background:linear-gradient(160deg,var(--b1) 0%,var(--b2) 100%)}
.pa{position:absolute}
.logo{left:676px;top:312px;width:230px;background:transparent;line-height:0}.logo img{width:230px;display:block}
h1{left:114px;top:398px;width:792px;font-size:100px;line-height:1.04;font-weight:700;letter-spacing:-2.8px;white-space:nowrap}
h1 small{display:block;font-size:.6em;line-height:1.1;letter-spacing:-1.4px;margin-top:.2em;color:var(--ac)}
.ci{left:234px;top:742px;width:372px;height:372px;border-radius:50%;background:radial-gradient(circle at 35% 30%,#1c5b37 0%,var(--dk) 70%)}
.al{left:260px;top:708px;height:440px;filter:drop-shadow(0 10px 14px rgba(0,0,0,.26))}
.st{left:566px;top:716px;width:272px;height:272px;border-radius:50%;background:var(--pr);color:#fff;display:flex;flex-direction:column;
 align-items:center;justify-content:center;text-align:center;border:8px solid #fff;box-shadow:0 18px 38px rgba(0,0,0,.30);transform:rotate(8deg)}
.st .a{font-size:26px;font-weight:700;letter-spacing:4.8px;margin-top:4px;margin-right:-4.8px}
.st .b{font-size:60px;font-weight:700;letter-spacing:-1.2px;line-height:1.1;white-space:nowrap}
.st .c{font-size:23px;font-weight:700;white-space:nowrap}
.box{left:114px;top:1134px;width:792px;height:316px;background:var(--dk);color:#fff;border-radius:36px}
.box .lab{position:absolute;left:36px;top:25px;font-size:24px;font-weight:700;color:var(--hl);letter-spacing:2.2px;text-transform:uppercase;white-space:nowrap}
.riga{position:absolute;left:34px;width:724px;height:104px;display:flex;align-items:center;gap:26px}
.tile{flex:none;width:108px;height:104px;border-radius:24px;color:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;line-height:1}
.tile b{font-size:56px;font-weight:700;letter-spacing:-2px;line-height:.98}
.tile span{font-size:19px;font-weight:700;letter-spacing:3.2px;margin-right:-3.2px;margin-top:3px;text-transform:uppercase}
.tx{min-width:0}
.tx .g{font-size:22px;font-weight:700;letter-spacing:2.4px;color:var(--hl);text-transform:uppercase;white-space:nowrap;line-height:1.2}
.tx .t{font-size:58px;font-weight:700;letter-spacing:-1.4px;line-height:1.12;white-space:nowrap}
.tx .t i{font-style:normal;font-size:.54em;letter-spacing:-.3px;color:var(--hl);margin-left:.45em}
.regali{filter:drop-shadow(0 10px 12px rgba(0,0,0,.28))}
.colle{left:-210px;width:1500px;height:560px;border-radius:50%;background:radial-gradient(ellipse at 50% 0%,#17502f 0%,var(--dk) 60%)}
.tag{left:114px;top:316px;height:52px;padding:0 24px;border-radius:40px;background:var(--pr);color:#fff;font-size:23px;font-weight:700;letter-spacing:3.4px;
 text-transform:uppercase;display:flex;align-items:center;white-space:nowrap}
/* tema scuro: il fondo verde scuro del banner "Offerta al banco" (kit/assets/offerte/turbo_root_offerta_tiktok.html), riquadro bianco */
.scuro{background:radial-gradient(circle at 46% 50%,#1d7a44 0%,#0E3B22 50%,#07200f 100%);color:#fff}
.scuro h1 small{color:var(--hl)}
.scuro .ci{background:radial-gradient(circle at 35% 30%,rgba(255,255,255,.26) 0%,rgba(255,255,255,.12) 70%)}
.scuro .box{background:rgba(255,255,255,.97);color:var(--dk)}
.scuro .box .lab{color:var(--pr)}
.scuro .tx .g,.scuro .tx .t i{color:var(--ac)}
.scuro .filo{background:linear-gradient(180deg,rgba(255,255,255,0) 0%,rgba(255,255,255,.6) 100%)}
.scuro .colle{background:radial-gradient(ellipse at 50% 0%,#23874d 0%,#155a32 62%)}
.scuro .al{filter:drop-shadow(0 10px 16px rgba(0,0,0,.4))}
.filo{width:3px;background:linear-gradient(180deg,rgba(14,59,34,.0) 0%,rgba(14,59,34,.55) 100%);top:0}
.palla{filter:drop-shadow(0 12px 14px rgba(0,0,0,.22))}
"""

STELLINA = "M0,-1C.1,-.32 .32,-.1 1,0C.32,.1 .1,.32 0,1C-.1,.32 -.32,.1 -1,0C-.32,-.1 -.1,-.32 0,-1Z"


def stellina(x, y, r, colore, op=1.0):
    return (f'<svg class="pa" style="left:{x - r}px;top:{y - r}px;opacity:{op}" width="{2 * r}" height="{2 * r}" viewBox="-1 -1 2 2">'
            f'<path d="{STELLINA}" fill="{colore}"/></svg>')


def punto(x, y, r, colore, op=1.0):
    return f'<div class="pa" style="left:{x - r}px;top:{y - r}px;width:{2 * r}px;height:{2 * r}px;border-radius:50%;background:{colore};opacity:{op}"></div>'


def controlla_logo(html):
    """Valerio, 9/12/2026: "Il logo SEMPRE senza sfondo bianco"."""
    m = RE_LOGO_FONDO.search(html)
    if m:
        raise SystemExit(f"logo con sfondo bianco, riquadro o ombra ({m.group(0)[:80]}...): il logo va sempre senza sfondo")


def logo_senza_alone():
    """Solo per i fondi scuri. Il file del logo ha la trasparenza a scatto (0 o 255) e i bordi delle lettere impastati col bianco del
    vecchio fondo: sul chiaro non si vede, sul verde scuro fa un filo bianco attorno alle lettere. Qui quel bianco diventa trasparenza
    (stesso disegno, stessi colori: ogni pixel di bordo prende il colore pieno della sua scritta e l'opacità che gli spetta)."""
    import numpy as np
    a = np.asarray(Image.open(s4kit.LOGO).convert("RGBA")).astype(np.float32)
    rgb, al = a[..., :3], a[..., 3]
    op = al > 0
    pieni = []
    for c in ((27, 154, 75), (223, 80, 46)):                       # verde e arancio del marchio: prendo i colori veri del file
        vicini = op & (np.abs(rgb - np.array(c, np.float32)).sum(-1) < 60)
        pieni.append(np.median(rgb[vicini], axis=0))
    best_a = np.zeros(al.shape, np.float32); best_r = np.full(al.shape, 1e9, np.float32); best_c = np.zeros(rgb.shape, np.float32)
    for c in pieni:
        d = 255.0 - c
        cop = np.clip(((255.0 - rgb) * d).sum(-1) / (d * d).sum(), 0, 1)          # quanto colore pieno c'è nel pixel (il resto è bianco)
        res = np.abs((255.0 - rgb) - cop[..., None] * d).sum(-1)
        m = res < best_r
        best_r[m] = res[m]; best_a[m] = cop[m]; best_c[m] = c
    out = a.copy()
    bordo = op & (best_a < 0.93)
    out[..., :3][bordo] = best_c[bordo]
    out[..., 3][bordo] = best_a[bordo] * 255.0
    s4kit.TMP.mkdir(exist_ok=True)
    f = s4kit.TMP / "logo_s4_senza_alone.png"
    Image.fromarray(out.round().astype(np.uint8), "RGBA").save(f)
    return f


def giorno(data):
    d = datetime.date.fromisoformat(data)
    return d, GIORNI[d.weekday()], MESI[d.month - 1]


def controlla_spec(sp):
    err = []
    for k in ("id", "richiesta", "titolo", "bollino", "etichetta", "righe", "uscita"):
        if not sp.get(k):
            err.append(f"manca il campo '{k}'")
    if err:
        return err
    if not 1 <= len(sp["titolo"]) <= 2:
        err.append("titolo: una o due righe (la terza, più piccola, è 'sotto_titolo')")
    if len(sp["righe"]) != 2:
        err.append("righe: servono due righe (il giorno con l'orario ridotto e il giorno della riapertura)")
    date = []
    for r in sp["righe"]:
        try:
            date.append(datetime.date.fromisoformat(r["data"]))
        except Exception:
            err.append(f"riga senza data valida (AAAA-MM-GG): {r}")
        if not r.get("testo"):
            err.append(f"riga senza testo: {r}")
    if len(date) == 2 and not date[0] < date[1]:
        err.append("le date delle righe vanno in ordine")
    testi = json.dumps({k: v for k, v in sp.items() if k != "richiesta"}, ensure_ascii=False)
    m = RE_VIETATI.search(testi)
    if m:
        err.append(f"nei testi c'è '{m.group(0)}': in una storia di auguri niente prezzi; il numero WhatsApp giusto finisce con 4394")
    return err


def html_storia(sp):
    a, d, b1, b2, hl = s4kit._pal(sp.get("colore", "studio4"))
    logo = (logo_senza_alone() if sp.get("tema") == "scuro" else s4kit.LOGO).as_uri()
    img = (KIT / "assets" / sp.get("immagine", "auguri/albero_natale_3d.png"))
    if not img.exists():
        raise SystemExit(f"immagine mancante: {img}")
    t = sp["titolo"]
    titolo = "<br>".join(f'<span data-t="titolo, riga {i + 1}">{x}</span>' for i, x in enumerate(t))
    if sp.get("sotto_titolo"):
        titolo += f'<small><span data-t="titolo, riga piccola">{sp["sotto_titolo"]}</span></small>'
    tag = f'<div class="pa tag" data-z="etichetta in alto"><span data-t="etichetta in alto">{sp["etichetta_alta"]}</span></div>' if sp.get("etichetta_alta") else ""
    bo = sp["bollino"]
    righe = ""
    for i, r in enumerate(sp["righe"]):
        dt, gs, ms = giorno(r["data"])
        colore = {"arancio": ARANCIO, "verde": VERDE}.get(r.get("colore", "arancio" if i == 0 else "verde"))
        righe += (f'<div class="riga" style="top:{76 + i * 118}px"><div class="tile" style="background:{colore}"><b>{dt.day}</b><span>{ms[:3]}</span></div>'
                  f'<div class="tx"><div class="g"><span data-t="giorno {dt.day}">{gs}{(" · " + r["nota"]) if r.get("nota") else ""}</span></div>'
                  f'<div class="t"><span data-t="orario del {dt.day}">{r["testo"]}</span>'
                  + (f'<i><span data-t="accanto, {dt.day}">{r["accanto"]}</span></i>' if r.get("accanto") else "") + '</div></div></div>')
    # decorazioni: palline appese in alto a sinistra, stelline (fuori dai controlli: non portano informazioni)
    deco = ""
    for x, lung, dim, nome in sp.get("palline", []):
        p = KIT / "assets" / "auguri" / f"pallina_{nome}.png"
        if p.exists():
            deco += (f'<div class="pa filo" style="left:{x - 1}px;height:{lung + 8}px"></div>'
                     f'<img class="pa palla" src="{p.as_uri()}" style="left:{x - dim / 2}px;top:{lung}px;width:{dim}px">')
    for x, y, r, c, op in sp.get("stelline", []):
        deco += stellina(x, y, r, c, op)
    for x, y, r, c, op in sp.get("punti", []):
        deco += punto(x, y, r, c, op)
    deco2 = "".join(stellina(x, y, r, c, op) for x, y, r, c, op in sp.get("stelline_cerchio", []))
    deco2 += "".join(punto(x, y, r, c, op) for x, y, r, c, op in sp.get("punti_cerchio", []))
    if sp.get("colle"):
        deco += f'<div class="pa colle" style="top:{sp["colle"]}px"></div>'
    for x, y, r, c, op in sp.get("stelline_colle", []):
        deco += stellina(x, y, r, c, op)
    if sp.get("regali"):
        x, y, w = sp["regali"]
        deco += f'<img class="pa regali" src="{(KIT / "assets" / "auguri" / "regali_3d.png").as_uri()}" style="left:{x}px;top:{y}px;width:{w}px">'
    misura = """<script>
window.__adatta = () => {
  // rettangolo dell'inchiostro di una scritta: larghezza della riga, altezza vera delle lettere (non quella della riga)
  const cv = document.createElement('canvas').getContext('2d');
  const R = b => ({x0: b.left, y0: b.top, x1: b.right, y1: b.bottom});
  const ink = e => {
    const b = e.getBoundingClientRect(), cs = getComputedStyle(e);
    let t = e.textContent.trim();
    if (cs.textTransform === 'uppercase') t = t.toUpperCase();
    cv.font = cs.fontWeight + ' ' + cs.fontSize + ' ' + cs.fontFamily;
    const m = cv.measureText(t), base = b.top + m.fontBoundingBoxAscent;
    return {x0: b.left, x1: b.right, y0: base - m.actualBoundingBoxAscent, y1: base + m.actualBoundingBoxDescent};
  };
  const out = {scatole: [], testi: []};
  document.querySelectorAll('[data-z]').forEach(e => out.scatole.push({nome: e.dataset.z, ...R(e.getBoundingClientRect())}));
  // il bollino è girato: le sue scritte si misurano a bollino dritto (girare attorno al centro non cambia la distanza dal centro)
  const tondi = [...document.querySelectorAll('[data-tondo]')];
  tondi.forEach(e => { e.style.transform = 'none'; });
  document.querySelectorAll('[data-t]').forEach(e => {
    const c = e.closest('[data-z]');
    out.testi.push({nome: e.dataset.t + ' "' + e.textContent.trim().slice(0, 40) + '"', ...ink(e),
                    dentro: c ? R(c.getBoundingClientRect()) : null, tondo: !!(c && c.dataset.tondo)});
  });
  tondi.forEach(e => { e.style.transform = ''; });
  return out;
};
</script>"""
    return (f'<!doctype html><html lang="it"><head><meta charset="utf-8"><style>{CSS}</style></head>'
            f'<body class="{"scuro" if sp.get("tema") == "scuro" else "chiaro"}" style="--ac:{a};--dk:{d};--hl:{hl};--pr:{ARANCIO};--b1:{b1};--b2:{b2}">'
            f'{deco}'
            f'<div class="pa logo" data-z="logo"><img src="{logo}"></div>'
            f'{tag}<h1 class="pa" data-z="titolo">{titolo}</h1>'
            f'<div class="pa ci"></div>{deco2}'
            f'<div class="pa st" data-z="bollino" data-tondo="1"><div class="a"><span data-t="bollino, sopra">{bo["sopra"]}</span></div>'
            f'<div class="b"><span data-t="bollino, grande">{bo["grande"]}</span></div>'
            f'<div class="c"><span data-t="bollino, sotto">{bo.get("sotto", "")}</span></div></div>'
            f'<div class="pa box" data-z="riquadro degli orari"><div class="lab"><span data-t="etichetta">{sp["etichetta"]}</span></div>{righe}</div>'
            f'<img class="pa al" src="{img.as_uri()}">'
            f'{misura}</body></html>')


def controlla_telefono(es):
    """Zona sicura più quello che i telefoni tagliano o coprono (kit/anteprima_telefono.py), come fa kit/infografica.py."""
    import anteprima_telefono as T
    err, avv = [], []
    rett = lambda r: f"x {r['x0']:.0f}-{r['x1']:.0f}, y {r['y0']:.0f}-{r['y1']:.0f}"
    for r in es["scatole"] + es["testi"]:
        if r["x0"] < X0 - 1 or r["x1"] > X1 + 1 or r["y0"] < Y0 - 1 or r["y1"] > Y1 + 1:
            err.append(f"esce dalla zona sicura (x {X0}-{X1}, y {Y0}-{Y1}): {r['nome']} ({rett(r)})")
    for r in es["testi"]:
        c = r.get("dentro")
        if c and not r.get("tondo") and (r["x0"] < c["x0"] - 1 or r["x1"] > c["x1"] + 1 or r["y0"] < c["y0"] - 1 or r["y1"] > c["y1"] + 1):
            err.append(f"la scritta esce dal suo riquadro: {r['nome']} ({rett(r)} fuori da {rett(c)})")
        if c and r.get("tondo"):
            cx, cy, rad = (c["x0"] + c["x1"]) / 2, (c["y0"] + c["y1"]) / 2, min(c["x1"] - c["x0"], c["y1"] - c["y0"]) / 2
            lontano = max(((x - cx) ** 2 + (y - cy) ** 2) ** .5 for x in (r["x0"], r["x1"]) for y in (r["y0"], r["y1"]))
            if lontano > rad - 6:
                err.append(f"la scritta esce dal bollino: {r['nome']} (arriva a {lontano:.0f} px dal centro, raggio {rad:.0f})")
    for v in T.CONTROLLO + T.AVVISO:
        tol = T.TOLLERANZA.get(v, 0); vx0, vy0, vx1, vy1 = T.visibile(v)
        dove = avv if v in T.AVVISO else err
        for r in es["scatole"] + es["testi"]:
            if r["x0"] < vx0 + MARGINE_LATI - tol or r["x1"] > vx1 - MARGINE_LATI + tol or r["y0"] < vy0 + MARGINE_LATI or r["y1"] > vy1 - MARGINE_LATI:
                dove.append(f"{T.VISTE[v][0]}: tagliato (si vede x {vx0:.0f}-{vx1:.0f}, y {vy0:.0f}-{vy1:.0f}): {r['nome']} ({rett(r)})")
        for nz, z, forte, forma in T.zone_coperte(v):
            for r in es["testi"]:
                if T.tocca(r, z, forma, tol):
                    dove.append(f"{T.VISTE[v][0]}: finisce sotto '{nz}': {r['nome']} ({rett(r)})")
    return err, avv


def node_env():
    env = dict(os.environ)
    if not env.get("NODE_PATH"):
        try:
            env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True, check=True).stdout.strip()
        except Exception:
            pass
    return env


def main():
    arg = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not arg:
        raise SystemExit(__doc__)
    prova = "--prova" in sys.argv
    f = Path(arg[0])
    sp = json.loads(f.read_text(encoding="utf-8"))
    err = controlla_spec(sp)
    if err:
        raise SystemExit("SPECIFICA DA CORREGGERE:\n- " + "\n- ".join(err))
    html = html_storia(sp)
    controlla_logo(html)
    cartella = f.parent / sp.get("cartella", sp["id"])
    cartella.mkdir(parents=True, exist_ok=True)
    s4kit.TMP.mkdir(exist_ok=True)
    pagina = s4kit.TMP / f"storia_auguri_{sp['id']}.html"
    pagina.write_text(html, encoding="utf-8")
    r = subprocess.run(["node", str(KIT / "render_slides.js"), str(pagina), str(s4kit.TMP), "storia_auguri", "1080", "1920", "body"],
                       capture_output=True, text=True, env=node_env())
    if r.returncode:
        raise SystemExit("render fallito:\n" + r.stdout + r.stderr)
    es = json.loads(r.stdout.strip().splitlines()[-1])["adatta"]
    err, avv = controlla_telefono(es)
    for a in avv:
        print("avviso:", a)
    png = s4kit.TMP / "storia_auguri_1.png"
    im = Image.open(png).convert("RGB")
    if im.size != (1080, 1920):
        err.append(f"l'immagine è {im.size}, non 1080x1920")
    if prova or not err:
        base = cartella / sp["uscita"]
        im.save(base.with_suffix(".jpg"), quality=95, subsampling=0)
        print("scritto", base.with_suffix(".jpg"))
        if prova:
            import anteprima_telefono as T
            T.pannello(im, ["profilo", "tiktok_pieno", "tiktok21", "reel", "feed45", "griglia34"]).save(
                cartella / f"{sp['uscita']}_telefono.jpg", quality=90)
            print("scritto", cartella / f"{sp['uscita']}_telefono.jpg")
    if err:
        raise SystemExit("DA CORREGGERE:\n- " + "\n- ".join(err))
    print("controlli superati: logo senza sfondo, tutto dentro la zona del telefono, nessuna scritta fuori dal suo riquadro")


if __name__ == "__main__":
    main()
