#!/usr/bin/env python3
"""Composito di 2-3 flaconi per le copertine: ombre di contatto, volume (ombreggiatura cilindrica), alone di luce, lieve profondità.
Uso: python3 kit/composito.py nome_uscita colore_alone prodotto1 prodotto2 [prodotto3]   (prodotti = file in kit/assets/foto/)"""
import sys
import numpy as np, cv2
from PIL import Image, ImageFilter, ImageDraw
FOTO = __import__("pathlib").Path(__file__).resolve().parent / "assets" / "foto"

def _pulisci(im):
    a = np.array(im.split()[3]); a = cv2.erode(a, np.ones((3, 3), np.uint8), iterations=1)
    a = cv2.GaussianBlur(a, (0, 0), 0.9); im = im.copy(); im.putalpha(Image.fromarray(a)); return im

def _volume(im, forza=0.22):
    """ombreggiatura laterale: i bordi si scuriscono leggermente, il centro prende un velo di luce"""
    rgb = np.array(im.convert("RGB")).astype(np.float32); h, w = rgb.shape[:2]
    x = np.linspace(-1, 1, w)[None, :, None]
    f = 1 - forza * np.abs(x) ** 2.2 + 0.05 * np.exp(-((x + 0.25) ** 2) / 0.08)
    rgb = np.clip(rgb * f, 0, 255).astype(np.uint8)
    out = Image.fromarray(rgb); out.putalpha(im.split()[3]); return out

def _ruota(im, gradi):
    return im.rotate(gradi, resample=Image.BICUBIC, expand=True) if gradi else im

def componi(nomi, colore, canvas=(1240, 940), h_main=830):
    W, H = canvas
    base_y = H - 70
    c = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    # alone di luce dietro i flaconi
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rr = np.sqrt(((xx - W / 2) / (W * 0.48)) ** 2 + ((yy - H * 0.52) / (H * 0.46)) ** 2)
    al = np.clip(1 - rr, 0, 1) ** 1.6 * 95
    r, g, b = [int(colore.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    gl = np.zeros((H, W, 4), np.uint8); gl[..., 0], gl[..., 1], gl[..., 2], gl[..., 3] = r, g, b, al.astype(np.uint8)
    c.alpha_composite(Image.fromarray(gl))
    ims = [Image.open(FOTO / f"{n}.png").convert("RGBA") for n in nomi]
    ims = [_volume(_pulisci(i)) for i in ims]
    n = len(ims)
    # il flacone centrale (o il primo se sono 2) è davanti e un po' più grande
    fronte = n // 2 if n == 3 else 1
    scale = [0.93 if k != fronte else 1.0 for k in range(n)]
    ang = [0] * n
    risc = []
    for k, i in enumerate(ims):
        hh = int(h_main * scale[k]); ww = int(i.width * hh / i.height)
        risc.append(_ruota(i.resize((ww, hh), Image.LANCZOS), ang[k]))
    ov = 0.16
    tot = sum(i.width for i in risc) - ov * sum(i.width for i in risc[1:])
    x = (W - tot) / 2
    pos = []
    for k, i in enumerate(risc):
        pos.append(int(x)); x += i.width * (1 - ov)
    ordine = [k for k in range(n) if k != fronte] + [fronte]
    for k in ordine:
        i = risc[k]; px = pos[k]; by = base_y - (0 if k == fronte else 18)
        py = by - i.height
        # ombra di contatto + ombra lunga morbida a destra
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0)); dd = ImageDraw.Draw(sh)
        cx = px + i.width / 2; rw = i.width * 0.58
        dd.ellipse([cx - rw, by - 16, cx + rw * 1.25, by + 24], fill=(0, 0, 0, 150))
        sh = sh.filter(ImageFilter.GaussianBlur(14)); c.alpha_composite(sh)
        # riflesso breve sul piano
        rf = i.transpose(Image.FLIP_TOP_BOTTOM); hrf = int(i.height * 0.10)
        rf = rf.crop((0, 0, rf.width, hrf)); a = np.array(rf.split()[3]).astype(np.float32)
        a *= np.linspace(0.30, 0, hrf)[:, None]; rf.putalpha(Image.fromarray(a.astype(np.uint8)))
        c.alpha_composite(rf.filter(ImageFilter.GaussianBlur(1.5)), (px, by - 4))
        # ombra proiettata dal flacone (sagoma sfocata, spostata)
        al = i.split()[3]; ombra = Image.new("RGBA", i.size, (0, 0, 0, 0)); ombra.putalpha(al.point(lambda v: int(v * 0.35)))
        sh2 = Image.new("RGBA", (W, H), (0, 0, 0, 0)); sh2.alpha_composite(ombra, (px + 18, py + 8)); c.alpha_composite(sh2.filter(ImageFilter.GaussianBlur(16)))
        c.alpha_composite(i, (px, py))
    return c

if __name__ == "__main__":
    out, colore, *nomi = sys.argv[1:]
    img = componi(nomi, colore); img.save(FOTO / f"{out}.png"); print(img.size)
