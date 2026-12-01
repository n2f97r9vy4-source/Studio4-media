#!/usr/bin/env python3
"""Ritaglio di 'mano + flacone' da un video girato sul banco (sfondo uniforme scuro).
Uso: python3 kit/ritaglia_mano.py cartella_frame_1080x1920 cartella_maschere da_indice a_indice
 - il flacone si ritaglia con rembg/isnet ogni 3 fotogrammi (maschera del fotogramma chiave piu' vicino);
 - la mano si ricava per colore (pelle piu' chiara del tavolo) e il tutto si raffina con GrabCut a meta' risoluzione.
Salva maschere booleane 540x960 (PNG 0/255) con lo stesso nome del fotogramma."""
import sys, os, time
import numpy as np, cv2
from PIL import Image
from scipy import ndimage as ndi
cv2.setNumThreads(1)
from rembg import new_session, remove

ROI_Y, ROI_X = 0.64, 0.22   # zona (frazioni) dove puo' comparire la mano: basso e a destra


def bottle_mask(sess, img_bgr):
    im = Image.fromarray(cv2.cvtColor(img_bgr, cv2.COLOR_BGR2RGB))
    m = np.array(remove(im, session=sess, only_mask=True)) > 127
    lab, n = ndi.label(m); sz = ndi.sum(m, lab, range(1, n + 1))
    return ndi.binary_fill_holes(lab == 1 + int(np.argmax(sz)))


def hand_gc(img_full, B_full, iters=4, prior=None):
    h, w = B_full.shape
    img = cv2.resize(img_full, (w // 2, h // 2), interpolation=cv2.INTER_AREA)
    B = cv2.resize(B_full.astype(np.uint8), (w // 2, h // 2), interpolation=cv2.INTER_NEAREST) > 0
    H, W = B.shape
    lab = cv2.cvtColor(img, cv2.COLOR_BGR2LAB).astype(int)
    sk = (lab[..., 0] > 130) & (lab[..., 1] > 132) & (lab[..., 2] > 135)
    roi = np.zeros_like(B); roi[int(H * ROI_Y):, int(W * ROI_X):] = True
    sk = cv2.morphologyEx((sk & roi).astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)) > 0
    m = np.full((H, W), cv2.GC_BGD, np.uint8)
    m[roi] = cv2.GC_PR_BGD; m[roi & sk] = cv2.GC_PR_FGD; m[B] = cv2.GC_PR_FGD
    if prior is not None:               # maschera di un fotogramma vicino riuscito: la mano si e' mossa poco
        pr = ndi.binary_dilation(cv2.resize(prior.astype(np.uint8), (W, H), interpolation=cv2.INTER_NEAREST) > 0, iterations=10)
        m[roi & pr] = cv2.GC_PR_FGD
    m[ndi.binary_erosion(B, iterations=4)] = cv2.GC_FGD
    halo = ndi.binary_dilation(B, iterations=6) & ~B; m[halo & (m == cv2.GC_BGD)] = cv2.GC_PR_BGD
    cv2.grabCut(img, m, None, np.zeros((1, 65)), np.zeros((1, 65)), iters, cv2.GC_INIT_WITH_MASK)
    M = (m == cv2.GC_FGD) | (m == cv2.GC_PR_FGD)
    M = ndi.binary_fill_holes(M)
    lab_, n = ndi.label(M); sz = ndi.sum(M, lab_, range(1, n + 1))
    main = lab_ == 1 + int(np.argmax(sz)); keep = main.copy(); near = ndi.binary_dilation(main, iterations=14)
    for k in range(1, n + 1):          # la mano puo' staccarsi dal flacone: tengo i pezzi vicini o che arrivano al bordo basso
        comp = lab_ == k
        if sz[k - 1] >= 1500 and ((comp & near).any() or comp[-1].any()): keep |= comp
    return keep


def ripara(fdir, odir):
    """Seconda passata: i fotogrammi in cui la maschera non arriva al bordo basso (mano persa) si rifanno
    usando come ipotesi la maschera del fotogramma buono piu' vicino."""
    import glob
    fs = sorted(glob.glob(f"{odir}/m_*.png")); idx = [int(f[-8:-4]) for f in fs]
    ms = {i: np.array(Image.open(f)) > 127 for i, f in zip(idx, fs)}
    good = [i for i in idx if ms[i][-1].sum() >= 30]; bad = [i for i in idx if i not in good]
    sess = new_session("isnet-general-use")
    for i in bad:
        j = min(good, key=lambda g: abs(g - i)); k = ((i - 1 + 1) // 3) * 3 + 1
        img = cv2.imread(f"{fdir}/f_{i:04d}.jpg"); B = bottle_mask(sess, cv2.imread(f"{fdir}/f_{k:04d}.jpg"))
        M = hand_gc(img, B, prior=ms[j])
        print("ripara", i, "da", j, "bordo basso", int(M[-1].sum()), flush=True)
        Image.fromarray((M * 255).astype(np.uint8)).save(f"{odir}/m_{i:04d}.png")


def main():
    if sys.argv[1] == "--ripara": return ripara(sys.argv[2], sys.argv[3])
    fdir, odir, a, b = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
    solo = {int(x) for x in sys.argv[5].split(",")} if len(sys.argv) > 5 else None
    os.makedirs(odir, exist_ok=True)
    sess = new_session("isnet-general-use"); cache = {}
    t0 = time.time()
    for i in range(a, b + 1):
        out = f"{odir}/m_{i:04d}.png"
        if os.path.exists(out) or (solo is not None and i not in solo): continue
        img = cv2.imread(f"{fdir}/f_{i:04d}.jpg")
        k = ((i - 1 + 1) // 3) * 3 + 1          # fotogramma chiave piu' vicino (1,4,7,...)
        if k not in cache:
            cache = {k: bottle_mask(sess, cv2.imread(f"{fdir}/f_{k:04d}.jpg"))} if False else {**{kk: v for kk, v in cache.items() if abs(kk - i) < 8}, k: bottle_mask(sess, cv2.imread(f"{fdir}/f_{k:04d}.jpg"))}
        M = hand_gc(img, cache[k])
        Image.fromarray((M * 255).astype(np.uint8)).save(out + ".tmp.png"); os.replace(out + ".tmp.png", out)
        if i % 10 == 0: print(i, round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
