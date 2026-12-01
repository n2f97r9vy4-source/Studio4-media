#!/usr/bin/env python3
"""Fotogrammi-base 1080x1920 per il formato 'agronomo con la mano': sfondo (foto di serra scurita e sfocata, zoom lento)
+ soggetto (mano + flacone ritagliati dal video girato sul banco), ridotto e ancorato in basso, con ombra morbida.
Usato da kit/video_agronomo.py quando la specifica ha 'soggetto'."""
import numpy as np, cv2
from PIL import Image
cv2.setNumThreads(1)
W, H = 1080, 1920


def load_bg(path, crop_h=1050, cx=0.5, big=(1440, 2560), blur=7, dark=0.60):
    im = Image.open(path).convert("RGB"); w, h = im.size
    ch = min(crop_h, h); cw = int(ch * 9 / 16)
    x0 = int(cx * w - cw / 2); x0 = max(0, min(w - cw, x0))
    im = im.crop((x0, 0, x0 + cw, ch)).resize(big, Image.LANCZOS)
    a = np.asarray(im).astype(np.float32)
    a = cv2.GaussianBlur(a, (0, 0), blur)
    g = a.mean(2, keepdims=True); a = g + (a - g) * 1.12          # un filo piu' di verde
    a *= dark
    y = np.linspace(0, 1, big[1], dtype=np.float32)[:, None, None]
    grad = 1.0 - 0.28 * np.clip(1 - y / 0.22, 0, 1) - 0.40 * np.clip((y - 0.78) / 0.22, 0, 1)
    return np.clip(a * grad, 0, 255)


def bg_window(bg, t, dur):
    bh, bw = bg.shape[:2]
    z = 1.0 + 0.12 * (t / dur)
    vw, vh = bw / z, bh / z
    x0 = (bw - vw) / 2 - 22 * (t / dur); y0 = (bh - vh) * 0.45
    M = np.array([[W / vw, 0, -x0 * W / vw], [0, H / vh, -y0 * H / vh]], np.float32)
    return cv2.warpAffine(bg, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def subject(frame_bgr, mask_half, scala=0.88):
    """Ritorna (rgb float32, alpha float32) a 1080x1920 con scala 'scala' ancorata al centro-basso."""
    M = cv2.resize(mask_half, (W, H), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255
    a = cv2.ximgproc.guidedFilter(frame_bgr, M, 7, 400.0)
    a = np.clip((a - 0.40) / 0.40, 0, 1)
    core = cv2.erode((M > 0.5).astype(np.uint8), np.ones((9, 9), np.uint8)).astype(np.float32)
    f = frame_bgr.astype(np.float32)
    num = cv2.GaussianBlur(f * core[..., None], (0, 0), 5); den = cv2.GaussianBlur(core, (0, 0), 5)[..., None] + 1e-4
    fb = num / den
    k = np.clip(a * 1.0, 0, 1)[..., None]; edge = (a < 0.985)[..., None]
    col = np.where(edge, fb * 0.8 + f * 0.2 * k, f)
    rgb = col[..., ::-1] * np.array([0.97, 1.0, 0.96], np.float32)       # leggera intonazione verso la serra
    S = np.array([[scala, 0, W / 2 * (1 - scala)], [0, scala, H * (1 - scala)]], np.float32)
    rgb = cv2.warpAffine(rgb, S, (W, H), flags=cv2.INTER_AREA)
    al = cv2.warpAffine(a, S, (W, H), flags=cv2.INTER_AREA)
    return rgb, al


def compose(bgwin, rgb, al):
    q = cv2.resize(al, (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    sh = cv2.resize(cv2.GaussianBlur(q, (0, 0), 6.5), (W, H), interpolation=cv2.INTER_LINEAR)
    sh = np.roll(sh, 22, axis=0) * 0.50
    out = bgwin * (1 - sh[..., None])
    out = out * (1 - al[..., None]) + rgb * al[..., None]
    return np.clip(out, 0, 255).astype(np.uint8)


def pingpong(k, n):
    """indice (1..n) del fotogramma sorgente al k-esimo fotogramma d'uscita: avanti e indietro."""
    L = 2 * (n - 1)
    k = k % L
    return 1 + (k if k < n else L - k)


def make_sprite(args):
    """Prepara e salva su disco il soggetto del fotogramma i (jpg rgb + png alpha)."""
    i, src, masks, out, scala = args
    import os
    ra, aa = f"{out}/r_{i:04d}.jpg", f"{out}/a_{i:04d}.png"
    if os.path.exists(aa): return
    fr = cv2.imread(f"{src}/f_{i:04d}.jpg")
    m = np.array(Image.open(f"{masks}/m_{i:04d}.png"))
    rgb, al = subject(fr, m, scala)
    cv2.imwrite(ra, np.clip(rgb, 0, 255).astype(np.uint8)[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 97])
    cv2.imwrite(aa + ".tmp.png", (al * 255 + .5).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 1])
    os.replace(aa + ".tmp.png", aa)


def load_sprite(out, i):
    rgb = cv2.imread(f"{out}/r_{i:04d}.jpg")[..., ::-1].astype(np.float32)
    al = cv2.imread(f"{out}/a_{i:04d}.png", cv2.IMREAD_GRAYSCALE).astype(np.float32) / 255
    return rgb, al
