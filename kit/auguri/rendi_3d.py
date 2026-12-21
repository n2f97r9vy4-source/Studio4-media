#!/usr/bin/env python3
"""STUDIO 4 MEDIA — rifà le immagini 3D di Natale (albero, palline, regali) usate da kit/storia_auguri.py.

Le scene sono in kit/auguri/3d/scena.js (three.js): forme semplici e lucide, colori Studio 4, fondo trasparente.
Chromium le disegna senza scheda video (SwiftShader): pochi secondi l'una.
Prima volta:  cd kit/auguri/3d && npm install        (scarica three.js, che non sta nel repository)
Uso:          python3 kit/auguri/rendi_3d.py          (riscrive kit/assets/auguri/*.png)
"""
import os, subprocess, sys, tempfile
from pathlib import Path
from PIL import Image

QUI = Path(__file__).resolve().parent
D3 = QUI / "3d"
USCITA = QUI.parent / "assets" / "auguri"
PALLINE = {"arancio": "DF502E", "verde": "1B9A4B", "oro": "F6B93B", "panna": "FFF6E8"}
# nome del file: (parametri della pagina, margine attorno al disegno, altezza finale in px; None = com'è)
SCENE = {"albero_natale_3d": ("scena=albero&px=2400", 24, 1100), "regali_3d": ("scena=regali&px=1600", 16, 760)}
SCENE.update({f"pallina_{n}": (f"scena=pallina&px=640&c={c}", 6, None) for n, c in PALLINE.items()})


def node_env():
    env = dict(os.environ)
    if not env.get("NODE_PATH"):
        try:
            env["NODE_PATH"] = subprocess.run(["npm", "root", "-g"], capture_output=True, text=True, check=True).stdout.strip()
        except Exception:
            pass
    return env


def main():
    if not (D3 / "node_modules" / "three").exists():
        raise SystemExit("manca three.js: lancia prima  cd kit/auguri/3d && npm install")
    USCITA.mkdir(parents=True, exist_ok=True)
    env = node_env()
    with tempfile.TemporaryDirectory() as tmp:
        for nome, (parametri, margine, altezza) in SCENE.items():
            grezza = Path(tmp) / f"{nome}.png"
            r = subprocess.run(["node", str(D3 / "rendi.js"), str(D3), f"scena.html?{parametri}", str(grezza)],
                               capture_output=True, text=True, env=env)
            if r.returncode or not grezza.exists():
                raise SystemExit(f"{nome}: render fallito\n{r.stdout}{r.stderr}")
            im = Image.open(grezza).convert("RGBA")
            x0, y0, x1, y1 = im.getbbox()
            if x0 == 0 or y0 == 0 or x1 == im.width or y1 == im.height:
                raise SystemExit(f"{nome}: il disegno tocca il bordo dell'immagine (inquadratura da allargare in scena.js)")
            im = im.crop((max(x0 - margine, 0), max(y0 - margine, 0), min(x1 + margine, im.width), min(y1 + margine, im.height)))
            if altezza:
                im = im.resize((round(im.width * altezza / im.height), altezza), Image.LANCZOS)
            im.save(USCITA / f"{nome}.png")
            print(f"scritto {USCITA / (nome + '.png')}  {im.width}x{im.height}")


if __name__ == "__main__":
    main()
