#!/usr/bin/env python3
"""STUDIO 4 MEDIA — come si vede nel telefono un'immagine o un video 1080x1920 (TikTok, Reel e feed di Instagram).

Nata il 10/12/2026 dallo screenshot di Valerio (iPhone, TikTok): l'infografica 9:16 veniva ingrandita fino a riempire lo schermo e
tagliata a destra e a sinistra, e i comandi dell'app coprivano titolo, logo, caselle e piè di pagina ("devono entrare bene quando
vengono visualizzati nel telefono, perché ad esempio questo che avevi fatto viene visualizzato così ritagliato").

Che cosa simula (misure prese dallo screenshot di Valerio, iPhone 16 Pro 1206x2622, TikTok visto dal profilo; Instagram e gli
schermi diversi sono approssimati):
  - il 9:16 viene ingrandito fino a riempire l'area del video ("cover") e i lati si tagliano. Dal profilo (e, si pensa, in "Per te")
    il video finisce sopra una barra nera di 250 px: si vedono x 52-1028 dell'immagine 1080x1920. A tutto schermo (caso peggiore,
    non misurato) si vede x 98-982 su un 19,5:9, 108-972 su un 20:9, 129-951 su un 21:9;
  - TikTok: barra di stato e ricerca in alto (fino a y 255), colonna dei pulsanti a destra (avatar, cuore, commenti, salvati, ...,
    disco: da x 920 dal profilo, da x 872 a tutto schermo), luogo e didascalia in basso a sinistra (da y 1634 dal profilo, 1478 a
    tutto schermo), barra in basso;
  - Reel di Instagram: intestazione in alto, colonna a destra (cuore, commenti, invio, ..., audio), nome e didascalia in basso
    (misure a occhio);
  - feed di Instagram: ritaglio 4:5 (y 285-1635); griglia del profilo: ritaglio 3:4 (y 240-1680).

Uso:  python3 kit/anteprima_telefono.py <immagine.png|video.mp4> <uscita.jpg> [--secondo 14] [--viste profilo,tiktok_pieno,...]
                                         [--larghezza 440] [--unica profilo]
      --viste     quali schermi mettere in fila (predefinito: profilo, tiktok_pieno, tiktok21, reel, feed45, griglia34; poi tiktok, tiktok20, reel20)
      --unica     una sola vista, grande (larghezza 720), per leggere le scritte
      --secondo   per un video: il fotogramma da usare (predefinito 14, a immagine ferma)
Come libreria: visibile(vista), zone_coperte(vista) e tocca() dicono, in pixel dell'immagine 1080x1920, quello che il telefono taglia e
copre: kit/infografica.py li usa (controlla_telefono) per fermarsi se una scritta finisce tagliata o sotto i comandi dell'app.
"""
import math, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

KIT = Path(__file__).resolve().parent
RW, RH = 1206, 2622          # schermo di riferimento (iPhone 16 Pro, 3x)
BARRA = 250                  # barra dei menu (feed) o dei dati (profilo) in basso
IMG_W, IMG_H = 1080, 1920
FEED_45 = (285, 1635)
GRIGLIA_34 = (240, 1680)

# vista: (nome, rapporto larghezza/altezza dello schermo, app, sopra la barra?, luogo nella didascalia?)
# "sopra la barra" = il video finisce dove comincia la barra nera in basso (profilo e Per te di TikTok: come nello screenshot di Valerio);
# altrimenti il video riempie tutto lo schermo e l'app ci scrive sopra (caso peggiore: i lati tagliati sono quasi il doppio).
VISTE = {
    "profilo":      ("TikTok dal profilo (come lo screenshot di Valerio)", RW / RH, "tiktok", True, True),
    "tiktok":       ("TikTok, Per te, iPhone 19,5:9", RW / RH, "tiktok", True, True),
    "tiktok_pieno": ("TikTok a tutto schermo 19,5:9 (caso peggiore)", RW / RH, "tiktok", False, True),
    "tiktok20":     ("TikTok a tutto schermo 20:9 (Android)", 9 / 20, "tiktok", False, True),
    "tiktok21":     ("TikTok a tutto schermo 21:9 (il più stretto)", 9 / 21, "tiktok", False, True),
    "reel":         ("Reel di Instagram, 19,5:9 a tutto schermo", RW / RH, "reel", False, False),
    "reel20":       ("Reel di Instagram, 20:9 a tutto schermo", 9 / 20, "reel", False, False),
    "feed45":       ("Feed di Instagram, ritaglio 4:5", 4 / 5, "feed", False, False),
    "griglia34":    ("Griglia del profilo, ritaglio 3:4", 3 / 4, "griglia", False, False),
}
ORDINE = ["profilo", "tiktok_pieno", "tiktok21", "reel", "feed45", "griglia34"]
# viste su cui si fermano i controlli di kit/infografica.py (le altre servono a guardare): tutto deve restare visibile e non coperto
CONTROLLO = ["profilo", "tiktok", "tiktok_pieno", "tiktok20", "reel", "reel20", "feed45", "griglia34"]
AVVISO = ["tiktok21"]        # qui basta un avviso: schermi rari
# quanti px di una scritta possono finire sotto un pulsante (o oltre il bordo tagliato) senza che sia un errore: nelle viste dove il video
# finisce sopra la barra (misurate sullo screenshot di Valerio) niente; a tutto schermo (caso peggiore, non misurato) ci si accontenta di sfiorarlo
TOLLERANZA = {"profilo": 4, "tiktok": 4, "tiktok_pieno": 14, "tiktok20": 14, "tiktok21": 14, "reel": 14, "reel20": 14, "feed45": 0, "griglia34": 0}

FONT_B = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
FONT_M = "/usr/share/fonts/opentype/inter/Inter-Medium.otf"


def font(px, bold=True):
    for p in ((FONT_B if bold else FONT_M), "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(p, int(px))
        except OSError:
            pass
    return ImageFont.load_default()


def schermo(vista):
    """-> dict con altezza H dello schermo, area del video (media_h), scala s (px schermo per px immagine), spostamenti ox, oy."""
    nome, a, app, profilo, luogo = VISTE[vista]
    if app in ("feed", "griglia"):
        # ritaglio di un'immagine intera: nessun ingrandimento, solo la fascia di altezza utile
        y0, y1 = FEED_45 if app == "feed" else GRIGLIA_34
        s = RW / IMG_W
        return dict(H=round((y1 - y0) * s), media_h=round((y1 - y0) * s), s=s, ox=0.0, oy=-y0 * s, app=app, profilo=False, luogo=False, nome=nome)
    H = round(RW / a)
    media_h = H - BARRA if profilo else H
    s = max(RW / IMG_W, media_h / IMG_H)
    return dict(H=H, media_h=media_h, s=s, ox=(RW - IMG_W * s) / 2, oy=(media_h - IMG_H * s) / 2, app=app, profilo=profilo, luogo=luogo, nome=nome)


def visibile(vista):
    """Parte dell'immagine 1080x1920 che si vede: (x0, y0, x1, y1) in pixel dell'immagine."""
    g = schermo(vista)
    return (max(0.0, -g["ox"] / g["s"]), max(0.0, -g["oy"] / g["s"]),
            min(IMG_W, (RW - g["ox"]) / g["s"]), min(IMG_H, (g["media_h"] - g["oy"]) / g["s"]))


def elementi(vista):
    """Elementi dell'app, in pixel dello schermo: lista di (nome, (x0, y0, x1, y1), forte, forma). 'forte' = il pulsante vero e proprio;
    forma 'c' = cerchio inscritto nel rettangolo (avatar e disco), 'r' = rettangolo."""
    g = schermo(vista); H = g["H"]; B = H - BARRA; el = []
    if g["app"] == "tiktok":
        el += [("barra di stato", (0, 0, RW, 130), False, "r"), ("ricerca", (148, 190, 1156, 312), False, "r")]
        if g["profilo"]:
            el += [("indietro", (36, 205, 118, 295), False, "r")]
        el += [("avatar", (1052, B - 1106, 1184, B - 976), True, "c"), ("cuore", (1066, B - 912, 1172, B - 767), True, "r"),
               ("commenti", (1066, B - 712, 1172, B - 572), True, "r"), ("salvati", (1072, B - 512, 1156, B - 377), True, "r"),
               ("altro", (1076, B - 290, 1154, B - 254), True, "r"), ("disco", (1052, B - 166, 1180, B - 38), True, "c")]
        if g["luogo"]:
            el += [("luogo", (37, B - 353, 550, B - 266), False, "r")]
        el += [("nome e didascalia", (30, B - 228, 1010, B - 35), False, "r")]
        el += [("barra in basso", (0, B, RW, H), False, "r")]
    elif g["app"] == "reel":
        el += [("barra di stato", (0, 0, RW, 130), False, "r"), ("intestazione", (30, 130, RW - 30, 250), False, "r")]
        el += [("cuore", (1056, B - 905, 1152, B - 745), True, "r"), ("commenti", (1056, B - 705, 1152, B - 545), True, "r"),
               ("invia", (1056, B - 505, 1152, B - 345), True, "r"), ("altro", (1056, B - 270, 1152, B - 190), True, "r"),
               ("audio", (1056, B - 125, 1152, B - 25), True, "r")]
        el += [("nome e didascalia", (36, B - 330, 1000, B - 40), False, "r"), ("barra in basso", (0, B, RW, H), False, "r")]
    return el


def zone_coperte(vista, solo_forti=False):
    """Come elementi(), ma in pixel dell'immagine 1080x1920: lista di (nome, (x0, y0, x1, y1), forte, forma)."""
    g = schermo(vista); out = []
    for nome, (x0, y0, x1, y1), forte, forma in elementi(vista):
        if solo_forti and not forte:
            continue
        out.append((nome, ((x0 - g["ox"]) / g["s"], (y0 - g["oy"]) / g["s"], (x1 - g["ox"]) / g["s"], (y1 - g["oy"]) / g["s"]), forte, forma))
    return out


def tocca(r, z, forma="r", tol=0):
    """Il rettangolo r {x0,y0,x1,y1} entra nella zona z (x0,y0,x1,y1) per più di tol px? Per forma 'c' la zona è il cerchio inscritto."""
    if forma == "c":
        cx, cy, rad = (z[0] + z[2]) / 2, (z[1] + z[3]) / 2, min(z[2] - z[0], z[3] - z[1]) / 2
        dx = max(r["x0"] - cx, 0, cx - r["x1"]); dy = max(r["y0"] - cy, 0, cy - r["y1"])
        return (dx * dx + dy * dy) ** .5 < rad - tol
    return r["x0"] < z[2] - tol and r["x1"] > z[0] + tol and r["y0"] < z[3] - tol and r["y1"] > z[1] + tol


# ---------------------------------------------------------------- disegno

def _ombra(layer, radius=5, alpha=110):
    a = layer.split()[3].point(lambda v: min(255, int(v * alpha / 255)))
    sh = Image.new("RGBA", layer.size, (0, 0, 0, 0)); sh.putalpha(a)
    return sh.filter(ImageFilter.GaussianBlur(radius))


def _testo(d, xy, s, f, fill=(255, 255, 255, 235), anchor="la"):
    x, y = xy
    d.text((x + 2, y + 2), s, font=f, fill=(0, 0, 0, 120), anchor=anchor)
    d.text((x, y), s, font=f, fill=fill, anchor=anchor)


def _cuore(d, box, fill):
    x0, y0, x1, y1 = box; pts = []
    for i in range(120):
        t = i / 120 * 2 * math.pi
        px = 16 * math.sin(t) ** 3; py = 13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t)
        pts.append((x0 + (px + 17) / 34 * (x1 - x0), y0 + (-py + 12) / 29 * (y1 - y0)))
    d.polygon(pts, fill=fill)


def _fumetto(d, box, fill):
    x0, y0, x1, y1 = box
    d.rounded_rectangle([x0, y0, x1, y1 - 14], 40, fill=fill)
    d.polygon([(x0 + 14, y1 - 30), (x0 + 6, y1), (x0 + 44, y1 - 22)], fill=fill)
    for k in range(3):
        cx = (x0 + x1) / 2 + (k - 1) * 30; cy = (y0 + y1 - 14) / 2
        d.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=(120, 120, 120, 200))


def _segnalibro(d, box, fill):
    x0, y0, x1, y1 = box
    d.polygon([(x0, y0), (x1, y0), (x1, y1), ((x0 + x1) / 2, y1 - (y1 - y0) * .26), (x0, y1)], fill=fill)


def _aereo(d, box, fill):
    x0, y0, x1, y1 = box
    d.polygon([(x0, (y0 + y1) / 2 - 6), (x1, y0), (x0 + (x1 - x0) * .55, y1), (x0 + (x1 - x0) * .45, (y0 + y1) / 2 + 12)], fill=fill)


def _logo_tondo(tela, c, r, logo):
    d = ImageDraw.Draw(tela); d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=(255, 255, 255, 255))
    if logo is not None:
        w = int(r * 1.65); h = int(logo.height * w / logo.width)
        tela.alpha_composite(logo.resize((w, h), Image.LANCZOS), (int(c[0] - w / 2), int(c[1] - h / 2)))


def _disco(tela, c, r):
    d = ImageDraw.Draw(tela)
    d.ellipse([c[0] - r, c[1] - r, c[0] + r, c[1] + r], fill=(46, 92, 110, 255))
    d.ellipse([c[0] - r * .78, c[1] - r * .78, c[0] + r * .78, c[1] + r * .78], fill=(112, 150, 160, 255))
    d.ellipse([c[0] - r * .22, c[1] - r * .22, c[0] + r * .22, c[1] + r * .22], fill=(235, 238, 240, 255))


def _scurisce(tela, y0, y1, a0, a1):
    d = ImageDraw.Draw(tela)
    for y in range(int(y0), int(y1)):
        t = (y - y0) / max(1, (y1 - y0)); d.line([(0, y), (RW, y)], fill=(0, 0, 0, int(a0 + (a1 - a0) * t)))


def disegna(im, vista, logo=None):
    """Immagine 1080x1920 -> come appare nel telefono, in pixel dello schermo di riferimento (larghezza 1206)."""
    g = schermo(vista); H = g["H"]; B = H - BARRA
    tela = Image.new("RGBA", (RW, H), (0, 0, 0, 255))
    base = im.convert("RGB").resize((round(IMG_W * g["s"]), round(IMG_H * g["s"])), Image.LANCZOS)
    area = Image.new("RGB", (RW, g["media_h"]), (0, 0, 0)); area.paste(base, (round(g["ox"]), round(g["oy"])))
    tela.paste(area.convert("RGBA"), (0, 0))
    if g["app"] in ("feed", "griglia"):
        return tela.convert("RGB")
    ov = Image.new("RGBA", (RW, H), (0, 0, 0, 0)); d = ImageDraw.Draw(ov)
    bianco = (255, 255, 255, 240)
    # sfumature scure in alto e in basso, come le mette l'app
    _scurisce(ov, 0, 330, 70, 0); _scurisce(ov, B - 420, B, 0, 80)
    d = ImageDraw.Draw(ov)
    # barra di stato
    _testo(d, (190, 96), "2:20", font(50), anchor="lm")
    for k in range(4):
        d.rounded_rectangle([830 + k * 16, 108 - 12 - k * 7, 842 + k * 16, 108], 3, fill=bianco)
    _testo(d, (920, 96), "5G", font(46), anchor="lm")
    d.rounded_rectangle([1002, 76, 1090, 116], 12, fill=(255, 255, 255, 215)); d.rectangle([1094, 88, 1100, 104], fill=(255, 255, 255, 200))
    if g["app"] == "tiktok":
        # ricerca (nel profilo la barra dei suggerimenti, nel feed le schede "Seguiti / Per te")
        d.rounded_rectangle([148, 196, 1156, 304], 54, outline=(255, 255, 255, 240), width=4, fill=(0, 0, 0, 55))
        d.ellipse([190, 226, 232, 268], outline=bianco, width=5); d.line([228, 264, 246, 282], fill=bianco, width=5)
        _testo(d, (270, 250), "funghi di foglia", font(50, False), fill=(255, 255, 255, 170), anchor="lm"); _testo(d, (1008, 250), "Cerca", font(52), fill=(255, 255, 255, 170), anchor="lm")
        if g["profilo"]:
            d.line([88, 214, 52, 250], fill=bianco, width=7); d.line([52, 250, 88, 286], fill=bianco, width=7)
        # colonna a destra
        sh = Image.new("RGBA", (RW, H), (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
        _cuore(ds, (1072, B - 907, 1165, B - 827), bianco); _fumetto(ds, (1072, B - 707, 1165, B - 622), bianco)
        _segnalibro(ds, (1080, B - 507, 1148, B - 432), bianco)
        for k in range(3):
            ds.ellipse([1082 + k * 33 - 9, B - 272 - 9, 1082 + k * 33 + 9, B - 272 + 9], fill=bianco)
        ov.alpha_composite(_ombra(sh, 6, 130)); ov.alpha_composite(sh)
        d = ImageDraw.Draw(ov)
        for yy, s in ((B - 785, "25"), (B - 590, "Per 1°"), (B - 395, "18")):
            _testo(d, (1118, yy), s, font(46, False), anchor="mm")
        _logo_tondo(ov, (1118, B - 1041), 62, logo); _disco(ov, (1115, B - 102), 62)
        # luogo, nome e didascalia
        if g["luogo"]:
            d.rounded_rectangle([37, B - 353, 550, B - 266], 26, fill=(60, 60, 60, 150))
            d.rounded_rectangle([46, B - 345, 120, B - 273], 18, fill=(30, 190, 140, 255))
            _testo(d, (140, B - 309), "Studio 4 Srl · Vittoria", font(48), anchor="lm")
        _testo(d, (37, B - 205), "Studio 4 · Agricoltura", font(54), anchor="lm")
        _testo(d, (37, B - 138), "Infografica per la serra: conosci il", font(50, False), anchor="lm")
        _testo(d, (37, B - 78), "loro gruppo? Il... altro", font(50, False), anchor="lm")
    else:  # Reel di Instagram
        _testo(d, (40, 190), "Reels", font(62), anchor="lm")
        d.rounded_rectangle([1090, 160, 1160, 220], 12, outline=bianco, width=6)
        sh = Image.new("RGBA", (RW, H), (0, 0, 0, 0)); ds = ImageDraw.Draw(sh)
        _cuore(ds, (1075, B - 880, 1150, B - 810), bianco); _fumetto(ds, (1075, B - 685, 1150, B - 610), bianco); _aereo(ds, (1075, B - 480, 1150, B - 405), bianco)
        for k in range(3):
            ds.ellipse([1112 - 8, B - 250 + k * 28 - 8, 1112 + 8, B - 250 + k * 28 + 8], fill=bianco)
        ds.rounded_rectangle([1070, B - 120, 1150, B - 40], 18, fill=(46, 92, 110, 255), outline=bianco, width=5)
        ov.alpha_composite(_ombra(sh, 6, 130)); ov.alpha_composite(sh)
        d = ImageDraw.Draw(ov)
        for yy, s in ((B - 785, "1,2 K"), (B - 575, "14"), (B - 375, "38")):
            _testo(d, (1112, yy), s, font(40, False), anchor="mm")
        _logo_tondo(ov, (88, B - 288), 40, logo)
        _testo(d, (150, B - 288), "studio4.srl", font(46), anchor="lm"); d.rounded_rectangle([430, B - 322, 590, B - 254], 16, outline=bianco, width=4); _testo(d, (510, B - 288), "Segui", font(40), anchor="mm")
        _testo(d, (40, B - 205), "Infografica per la serra: i prodotti che", font(46, False), anchor="lm")
        _testo(d, (40, B - 148), "funzionano insieme... altro", font(46, False), anchor="lm")
        _testo(d, (40, B - 78), "♪ studio4.srl · Audio originale", font(40, False), anchor="lm")
    tela.alpha_composite(ov)
    # barra in basso
    d = ImageDraw.Draw(tela)
    d.rectangle([0, B, RW, H], fill=(0, 0, 0, 255))
    if g["profilo"]:
        d.polygon([(60, B + 62), (60, B + 128), (118, B + 95)], outline=(255, 255, 255, 255), fill=None, width=6)
        d.text((130, B + 95), "2530 visualizzazioni", font=font(58, True), fill=(255, 255, 255, 255), anchor="lm")
        d.rounded_rectangle([780, B + 40, 1170, B + 150], 55, fill=(60, 60, 60, 255)); d.text((975, B + 95), "Impostazioni della privacy", font=font(34), fill=(255, 255, 255, 255), anchor="mm")
    else:
        for k, s in enumerate(("Home", "Amici", "+", "Inbox", "Profilo")):
            cx = 120 + k * 241
            if s == "+":
                d.rounded_rectangle([cx - 62, B + 50, cx + 62, B + 120], 22, fill=(255, 255, 255, 255)); d.text((cx, B + 85), "+", font=font(64), fill=(0, 0, 0, 255), anchor="mm")
            else:
                d.ellipse([cx - 22, B + 40, cx + 22, B + 84], outline=(255, 255, 255, 230), width=5); d.text((cx, B + 118), s, font=font(32), fill=(255, 255, 255, 220), anchor="mm")
    return tela.convert("RGB")


def _logo():
    p = KIT / "assets" / "logo_s4.png"
    return Image.open(p).convert("RGBA") if p.exists() else None


def frame_video(mp4, secondo):
    tmp = Path(tempfile.mkdtemp()) / "f.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(secondo), "-i", str(mp4), "-frames:v", "1", str(tmp)], check=True)
    return Image.open(tmp).convert("RGB")


def pannello(im, viste, larghezza=440, ruler=True):
    """Le viste in fila, ognuna con il suo titolo."""
    logo = _logo(); tiles = []
    for v in viste:
        r = disegna(im, v, logo); h = round(r.height * larghezza / r.width); tiles.append((v, r.resize((larghezza, h), Image.LANCZOS)))
    top = 64; gap = 18; Hmax = max(t.height for _, t in tiles)
    out = Image.new("RGB", (gap + len(tiles) * (larghezza + gap), top + Hmax + gap), (28, 30, 34)); d = ImageDraw.Draw(out)
    for k, (v, t) in enumerate(tiles):
        x = gap + k * (larghezza + gap); out.paste(t, (x, top))
        nome = VISTE[v][0]; d.text((x, 10), nome, font=font(15), fill=(255, 255, 255)); x0, _, x1, _ = visibile(v)
        d.text((x, 34), f"si vede x {x0:.0f}-{x1:.0f} dell'immagine", font=font(13, False), fill=(190, 200, 210))
    return out


def main():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    if len(a) < 2:
        raise SystemExit(__doc__)
    def opz(nome, default=None):
        return sys.argv[sys.argv.index(nome) + 1] if nome in sys.argv else default
    src = Path(a[0]); im = frame_video(src, float(opz("--secondo", 14))) if src.suffix.lower() in (".mp4", ".mov") else Image.open(src).convert("RGB")
    if im.size != (IMG_W, IMG_H):
        raise SystemExit(f"serve un'immagine {IMG_W}x{IMG_H}, questa è {im.size}")
    if opz("--unica"):
        out = disegna(im, opz("--unica"), _logo()); out = out.resize((720, round(out.height * 720 / out.width)), Image.LANCZOS)
    else:
        viste = (opz("--viste") or ",".join(ORDINE)).split(",")
        out = pannello(im, viste, int(opz("--larghezza", 440)))
    out.save(a[1], quality=90); print("anteprima:", a[1], out.size)


if __name__ == "__main__":
    main()
