#!/usr/bin/env python3
"""STUDIO 4 MEDIA — scontorno pulito di una foto prodotto fatta al banco (flaconi, taniche, sacchi).

Parte SEMPRE dalla foto originale (foto_originali/...) e scrive kit/assets/foto/<nome>.png, pronto per kit/s4kit.py.
Non usa rettangoli né maschere a mano: il contorno lo trova il modello ISNet (lo stesso di rembg), poi qui si rifinisce:
  1. riquadro attorno al prodotto (esclude banco, scaffali, altri prodotti);
  2. se richiesto, raddrizza il prodotto (solo rotazione, mai deformazioni);
  3. maschera ISNet (media tra immagine normale e specchiata);
  4. bordo netto e liscio: contorno ricalcolato a 4x, stretto di una frazione di pixel, antialias vero;
  5. colore del bordo ripulito: i pixel di bordo prendono il colore del prodotto, non quello dello sfondo della foto
     (niente aloni scuri o chiari quando il ritaglio va su un altro fondo);
  6. ritocchi facoltativi di piccoli segni (polvere, graffi) che cadono proprio sul bordo;
  7. tagli facoltativi: se il modello prende per prodotto un pezzo di sfondo attaccato al bordo (per esempio una bobina
     bianca dietro un sacco chiaro, o un'etichetta che spunta da sotto), lo si toglie tracciando il contorno vero in quel tratto.

Serve solo Pillow, numpy e onnxruntime (già presenti nel container). Il modello (circa 170 MB) si scarica da solo
la prima volta in ~/.cache/studio4/ e NON va messo nel repository.

Uso:
  python3 kit/scontorna.py foto_originali/juvinal-gold_2026-11-25.jpg juvinal \\
      --riquadro 330,760,1140,2470 --raddrizza --ritocco 952,1132,974,1166 --anteprima /tmp/anteprima

  --riquadro x0,y0,x1,y1   riquadro attorno al prodotto, in pixel della foto originale, con almeno 40 px di margine
  --raddrizza              raddrizza il prodotto sull'asse verticale (per flaconi e taniche simmetrici)
  --angolo G               oppure rotazione scelta a mano, in gradi (positivo = senso antiorario)
  --ritocco x0,y0,x1,y1    riquadro (pixel della foto originale) dove togliere un segno scuro sul bordo; ripetibile
  --taglia x,y;x,y;...     poligono (pixel della foto originale) da togliere dal ritaglio: un pezzo di sfondo che il modello
                           ha preso per prodotto. Il lato del poligono che tocca il prodotto va tracciato sul contorno vero
                           (guardare PREFISSO_contorno.png); ripetibile. Non serve con la rotazione (--raddrizza/--angolo).
  --bianco x0,y0,x1,y1     riquadro (pixel della foto originale) con una parte BIANCA del prodotto (etichetta, tappo):
                           toglie la dominante di colore della luce del banco (foto giallastre) senza toccare la forma
  --forza-bianco F         quanto togliere della dominante, da 0 a 1 (predefinito 0.85: resta un filo di calore)
  --luce F                 schiarisce la foto, per esempio 1.2 (predefinito 1: nessun cambio)
  --stringi PX             di quanto stringere il contorno, in pixel (predefinito 0.75)
  --anteprima PREFISSO     salva anche PREFISSO_chiaro.png, _nero.png, _magenta.png per controllare gli orli e
                           PREFISSO_contorno.png: la foto originale (riquadro, 2x) con il contorno trovato in rosso e una
                           griglia con le coordinate della foto, per decidere ritocchi e tagli
"""
import argparse
import math
import urllib.request
from pathlib import Path

import numpy as np
import onnxruntime as ort
from PIL import Image, ImageDraw, ImageFilter, ImageOps

KIT = Path(__file__).resolve().parent
REPO = KIT.parent
MODELLO_URL = "https://github.com/danielgatis/rembg/releases/download/v0.0.0/isnet-general-use.onnx"
MODELLO = Path.home() / ".cache" / "studio4" / "isnet-general-use.onnx"
S = 4  # sovracampionamento per il contorno


def sessione(percorso):
    percorso = Path(percorso)
    if not percorso.exists():
        percorso.parent.mkdir(parents=True, exist_ok=True)
        print("scarico il modello ISNet (circa 170 MB)...")
        urllib.request.urlretrieve(MODELLO_URL, percorso)
    return ort.InferenceSession(str(percorso), providers=["CPUExecutionProvider"])


def maschera_isnet(sess, img):
    """Maschera 0..1 (float32) grande come img: media tra immagine normale e specchiata."""
    nome = sess.get_inputs()[0].name

    def una(im):
        a = np.asarray(im.resize((1024, 1024), Image.Resampling.LANCZOS)).astype(np.float32)
        a = a / max(float(a.max()), 1e-6) - 0.5
        return sess.run(None, {nome: a.transpose(2, 0, 1)[None]})[0][0, 0]

    o = (una(img) + una(ImageOps.mirror(img))[:, ::-1]) / 2
    o = (o - o.min()) / max(float(o.max() - o.min()), 1e-6)
    m = Image.fromarray((o * 255).astype(np.uint8), "L").resize(img.size, Image.Resampling.BICUBIC)
    return np.asarray(m).astype(np.float32) / 255


def solo_il_prodotto(m):
    """Tiene solo la macchia più grande della maschera (toglie eventuali isole dello sfondo)."""
    b = m >= 0.5
    H, W = b.shape
    etich = np.zeros((H, W), np.int32)
    n = 0
    aree = {}
    for y0, x0 in zip(*np.nonzero(b[::8, ::8])):  # semi su griglia rada: basta per trovare le macchie grandi
        y0, x0 = int(y0) * 8, int(x0) * 8
        if etich[y0, x0]:
            continue
        n += 1
        pila = [(y0, x0)]
        etich[y0, x0] = n
        area = 0
        while pila:
            y, x = pila.pop()
            area += 1
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                yy, xx = y + dy, x + dx
                if 0 <= yy < H and 0 <= xx < W and b[yy, xx] and not etich[yy, xx]:
                    etich[yy, xx] = n
                    pila.append((yy, xx))
        aree[n] = area
    if not aree:
        raise SystemExit("il modello non ha trovato nessun prodotto nel riquadro")
    grande = Image.fromarray((etich == max(aree, key=aree.get)).astype(np.uint8) * 255, "L")
    vicino = np.asarray(grande.filter(ImageFilter.MaxFilter(17))) > 0   # tiene anche la sfumatura del bordo
    return np.where(vicino, m, 0.0).astype(np.float32)


def asse(m):
    """Pendenza del prodotto (dx/dy): media delle pendenze dei due fianchi, misurate nel tratto dritto
    (dal 30% all'80% dell'altezza). Per flaconi e taniche con i fianchi verticali."""
    b = m >= 0.5
    righe = np.nonzero(b.any(1))[0]
    y0, h = righe[0], righe[-1] - righe[0]
    ys = np.arange(int(y0 + 0.30 * h), int(y0 + 0.80 * h))
    sx = b[ys].argmax(1)
    dx = b.shape[1] - 1 - b[ys, ::-1].argmax(1)
    return float(np.polyfit(ys, sx, 1)[0] + np.polyfit(ys, dx, 1)[0]) / 2


def erodi(b, r):
    """Erosione con disco di raggio r (pixel) su una matrice booleana."""
    if r <= 0:
        return b
    out = b.copy()
    R = int(math.ceil(r))
    H, W = b.shape
    for dy in range(-R, R + 1):
        for dx in range(-R, R + 1):
            if (dy or dx) and dy * dy + dx * dx <= r * r + 0.5:
                sh = np.zeros_like(b)
                sh[max(dy, 0):H + min(dy, 0), max(dx, 0):W + min(dx, 0)] = \
                    b[max(-dy, 0):H + min(-dy, 0), max(-dx, 0):W + min(-dx, 0)]
                out &= sh
    return out


def contorno_netto(m, stringi):
    """Dalla maschera morbida del modello a un'alfa con bordo liscio e netto (antialias di circa 1 px)."""
    H, W = m.shape
    su = Image.fromarray((m * 255).astype(np.uint8), "L").resize((W * S, H * S), Image.Resampling.BICUBIC)
    su = su.filter(ImageFilter.GaussianBlur(S * 0.9))            # liscia le seghettature del modello
    b = erodi(np.asarray(su) >= 128, stringi * S)                # stringe di 'stringi' pixel
    a = Image.fromarray(b.astype(np.uint8) * 255, "L").resize((W, H), Image.Resampling.BOX)
    a = a.filter(ImageFilter.GaussianBlur(0.55))                 # bordo morbido quanto la foto, non "a forbice"
    return np.asarray(a).astype(np.float32) / 255


def stendi_colore(rgb, noto, serve, giri=80):
    """Allarga i colori dei pixel 'noti' verso quelli ignoti (media dei vicini noti), un pixel a giro,
    finché tutti i pixel che servono (quelli visibili e i ritocchi) hanno un colore."""
    rgb = rgb.astype(np.float32).copy()
    noto = noto.copy()
    H, W = noto.shape
    for _ in range(giri):
        if noto[serve].all():
            break
        acc = np.zeros_like(rgb)
        cnt = np.zeros((H, W), np.float32)
        k = noto.astype(np.float32)
        pesato = rgb * k[..., None]
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                if not (dy or dx):
                    continue
                w = 1.0 if (dy == 0 or dx == 0) else 0.7
                ys, yd = slice(max(-dy, 0), H + min(-dy, 0)), slice(max(dy, 0), H + min(dy, 0))
                xs, xd = slice(max(-dx, 0), W + min(-dx, 0)), slice(max(dx, 0), W + min(dx, 0))
                acc[yd, xd] += w * pesato[ys, xs]
                cnt[yd, xd] += w * k[ys, xs]
        nuovi = (~noto) & (cnt > 0)
        rgb[nuovi] = acc[nuovi] / cnt[nuovi][:, None]
        noto |= nuovi
    return rgb, noto


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("foto")
    ap.add_argument("nome")
    ap.add_argument("--riquadro", required=True)
    ap.add_argument("--raddrizza", action="store_true")
    ap.add_argument("--angolo", type=float, default=None)
    ap.add_argument("--ritocco", action="append", default=[])
    ap.add_argument("--taglia", action="append", default=[])
    ap.add_argument("--bianco", default=None)
    ap.add_argument("--forza-bianco", type=float, default=0.85)
    ap.add_argument("--luce", type=float, default=1.0)
    ap.add_argument("--stringi", type=float, default=0.75)
    ap.add_argument("--anteprima", default=None)
    ap.add_argument("--modello", default=str(MODELLO))
    ap.add_argument("--uscita", default=None, help="file PNG di uscita (predefinito kit/assets/foto/<nome>.png)")
    a = ap.parse_args()

    x0, y0, x1, y1 = map(int, a.riquadro.split(","))
    foto = ImageOps.exif_transpose(Image.open(a.foto)).convert("RGB")
    sess = sessione(a.modello)

    # 1-2. riquadro ed eventuale raddrizzamento (rotazione attorno al centro del prodotto, sulla foto intera)
    angolo = a.angolo or 0.0
    centro = ((x0 + x1) / 2, (y0 + y1) / 2)
    if a.raddrizza and a.angolo is None:
        m0 = solo_il_prodotto(maschera_isnet(sess, foto.crop((x0, y0, x1, y1))))
        b0 = m0 >= 0.5
        ys, xs = np.nonzero(b0)
        centro = (x0 + (xs.min() + xs.max()) / 2, y0 + (ys.min() + ys.max()) / 2)
        # asse con pendenza p (il prodotto pende): per raddrizzarlo l'immagine ruota di -atan(p) (senso orario se p>0)
        angolo = -math.degrees(math.atan(asse(m0)))
    if abs(angolo) > 0.05:
        foto = foto.rotate(angolo, resample=Image.Resampling.BICUBIC, center=centro)
    ritaglio = foto.crop((x0, y0, x1, y1))
    rgb = np.asarray(ritaglio).astype(np.float32)
    H, W = rgb.shape[:2]

    # 3-4. maschera e contorno
    m = solo_il_prodotto(maschera_isnet(sess, ritaglio))
    if a.taglia:
        if abs(angolo) > 0.05:
            raise SystemExit("--taglia non si usa insieme alla rotazione: prima il taglio, poi eventualmente la rotazione")
        via = Image.new("L", (W * S, H * S), 0)
        for t in a.taglia:
            punti = [tuple(float(v) for v in p.split(",")) for p in t.split(";")]
            ImageDraw.Draw(via).polygon([((px - x0) * S, (py - y0) * S) for px, py in punti], fill=255)
        via = np.asarray(via.resize((W, H), Image.Resampling.BOX)).astype(np.float32) / 255
        m = solo_il_prodotto(m * (1 - via))
    alfa = contorno_netto(m, a.stringi)

    # 5-6. colore del bordo: noti = pixel sicuramente del prodotto (2 px dentro il contorno), meno i ritocchi
    noto = erodi(alfa >= 0.99, 1.0)
    th = math.radians(angolo)
    for r in a.ritocco:
        rx0, ry0, rx1, ry1 = map(int, r.split(","))
        yy, xx = np.mgrid[0:H, 0:W]
        # posizione di ogni pixel del ritaglio nella foto originale (inverso della rotazione di PIL)
        dx, dy = xx + x0 - centro[0], yy + y0 - centro[1]
        ox = centro[0] + math.cos(th) * dx - math.sin(th) * dy
        oy = centro[1] + math.sin(th) * dx + math.cos(th) * dy
        zona = (ox >= rx0) & (ox <= rx1) & (oy >= ry0) & (oy <= ry1)
        lum = rgb @ np.array([0.299, 0.587, 0.114], np.float32)
        rif = np.median(lum[zona & noto]) if (zona & noto).any() else 255
        scuro = zona & (lum < rif - 9)
        # allarga di 1 px il segno, così si toglie anche la sua sfumatura
        sc = Image.fromarray(scuro.astype(np.uint8) * 255, "L").filter(ImageFilter.MaxFilter(3))
        noto &= ~(np.asarray(sc) > 0)
    visibile = Image.fromarray((alfa > 0).astype(np.uint8) * 255, "L").filter(ImageFilter.MaxFilter(7))
    pulito, steso = stendi_colore(rgb, noto, np.asarray(visibile) > 0)
    pulito[~steso] = 255
    # colore: dominante della luce (dal bianco del prodotto) e luminosità; la forma non cambia
    if a.bianco:
        wx0, wy0, wx1, wy1 = (int(v) for v in a.bianco.split(","))
        zona = rgb[max(wy0 - y0, 0):wy1 - y0, max(wx0 - x0, 0):wx1 - x0].reshape(-1, 3)
        lum = zona @ np.array([0.299, 0.587, 0.114], np.float32)
        bianco = zona[lum >= np.percentile(lum, 80)].mean(0)       # la carta bianca, senza le scritte
        pulito = pulito * (1 + (bianco.mean() / bianco - 1) * a.forza_bianco)
        print("bianco misurato", bianco.round(1), "-> guadagni", (1 + (bianco.mean() / bianco - 1) * a.forza_bianco).round(3))
    if a.luce != 1.0:
        pulito = pulito * a.luce
    out = np.dstack([np.clip(pulito, 0, 255), alfa * 255]).round().astype(np.uint8)
    # fuori dal prodotto: del tutto trasparente
    out[alfa <= 0.004, 3] = 0

    # ritaglio finale sul prodotto, con 6 px di aria
    ys, xs = np.nonzero(out[..., 3] > 0)
    bx0, by0 = max(xs.min() - 6, 0), max(ys.min() - 6, 0)
    bx1, by1 = min(xs.max() + 7, W), min(ys.max() + 7, H)
    png = Image.fromarray(out, "RGBA").crop((bx0, by0, bx1, by1))
    dst = Path(a.uscita) if a.uscita else KIT / "assets" / "foto" / f"{a.nome}.png"
    png.save(dst, optimize=True)
    print(f"{dst}  {png.size[0]}x{png.size[1]}  rotazione {angolo:+.2f} gradi")

    if a.anteprima:
        k = 2
        vista = ritaglio.resize((W * k, H * k), Image.Resampling.LANCZOS)
        bordo = Image.fromarray(((alfa >= 0.5) * 255).astype(np.uint8), "L").resize((W * k, H * k), Image.Resampling.BICUBIC)
        orlo = np.asarray(bordo.filter(ImageFilter.MaxFilter(3))).astype(int) - np.asarray(bordo.filter(ImageFilter.MinFilter(3))).astype(int) > 128
        v = np.asarray(vista).copy()
        v[orlo] = (255, 0, 0)
        vista = Image.fromarray(v)
        dis = ImageDraw.Draw(vista)
        for gx in range((x0 // 50 + 1) * 50, x1, 50):
            dis.line([((gx - x0) * k, 0), ((gx - x0) * k, 14 if gx % 100 else 26)], fill=(0, 255, 255), width=2)
            if gx % 100 == 0:
                dis.text(((gx - x0) * k + 4, 12), str(gx), fill=(0, 255, 255))
        for gy in range((y0 // 50 + 1) * 50, y1, 50):
            dis.line([(0, (gy - y0) * k), (14 if gy % 100 else 26, (gy - y0) * k)], fill=(0, 255, 255), width=2)
            if gy % 100 == 0:
                dis.text((30, (gy - y0) * k - 6), str(gy), fill=(0, 255, 255))
        vista.save(f"{a.anteprima}_contorno.png")
        for nome, colore in (("chiaro", (250, 226, 222)), ("nero", (18, 18, 18)), ("magenta", (255, 0, 255))):
            bg = Image.new("RGB", png.size, colore)
            bg.paste(png, mask=png.getchannel("A"))
            bg.save(f"{a.anteprima}_{nome}.png")


if __name__ == "__main__":
    main()
