#!/usr/bin/env python3
"""Video prodotto nel formato "slide" con la COPERTINA su un filmato vero (Valerio 8/12/2026):
il filmato della serra fa da sfondo che si muove, i prodotti restano in primo piano, il testo
resta sul fondo chiaro del colore del video. Le altre pagine restano identiche a video_prodotto.py.

Prima si lancia video_prodotto.py (scrive le pagine), poi:
  SEC=4.4 python3 kit/video_copertina_clip.py kit/prodotti_video/<id>.json filmato.mov [inizio_s]
Il filmato dell'iPhone è HDR (HLG): qui viene convertito in SDR, altrimenti i colori escono slavati.
Un solo passaggio di codifica (crf 18)."""
import sys, json, os, subprocess, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import s4kit as K
from playwright.sync_api import sync_playwright
from PIL import Image, ImageFilter

u = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
clip = sys.argv[2]; ss = sys.argv[3] if len(sys.argv) > 3 else "0.5"
SEC = float(os.environ.get("SEC", "4.4")); FADE = 0.4
OUT = K.REPO / "settimane" / "2026-11-30" / "img"
n = len(u["slide"]) + 1
pagine = [OUT / f'{u["id"]}_{i}.jpg' for i in range(2, n + 1)]
for p in pagine:
    if not p.exists():
        sys.exit(f"manca {p}: lancia prima video_prodotto.py")
T = Path(tempfile.mkdtemp())

# copertina con lo sfondo trasparente a destra (dove si vede la serra)
c = u["copertina"]
resto = {"tipo": "carosello", "colore": u["colore"], "argomento": u["argomento"],
         "slide": [{"tipo": "copertina", "tag": c.get("tag"), "titolo": c["titolo"], "sotto": c["sotto"], "box": c["box"],
                    "foto": u["foto"], "larghezza_foto": c.get("larghezza_media", 420)}] + u["slide"]}
_, _, b1, _, _ = K._pal(u["colore"])
r, g, b = (int(b1[i:i + 2], 16) for i in (1, 3, 5))
extra = (f"<style>html,body{{background:transparent!important}}"
         f".s{{background:linear-gradient(180deg,rgba({r},{g},{b},1) 0px,rgba({r},{g},{b},.96) 150px,rgba({r},{g},{b},0) 260px),linear-gradient(90deg,rgba({r},{g},{b},1) 0%,rgba({r},{g},{b},.97) 44%,rgba({r},{g},{b},.55) 62%,rgba({r},{g},{b},.12) 100%)!important}}"
         f".cvmedia img{{filter:drop-shadow(0 26px 34px rgba(0,0,0,.45))}}</style>")
html = K.html_carosello(resto).replace("</head>", extra + "</head>")
(T / "c.html").write_text(html, encoding="utf-8")
with sync_playwright() as pw:
    br = pw.chromium.launch(); p = br.new_page(viewport={"width": 1080, "height": 1350})
    p.goto((T / "c.html").as_uri()); p.wait_for_timeout(600); p.evaluate(K.JS_FIT)
    p.evaluate("""() => { const b=document.querySelector('.cvtxt'), z=b.querySelector('.zz'), h=z.querySelector('h1');
      z.style.zoom=1; let f=100; h.style.fontSize=f+'px';
      while ((h.scrollWidth>b.clientWidth+1 || b.scrollHeight>b.clientHeight+1) && f>56) { f--; h.style.fontSize=f+'px'; } }""")
    p.locator(".s").nth(0).screenshot(path=str(T / "cover.png"), omit_background=True); br.close()

# fondi delle pagine 2..n come in mkvid.sh (pagina al centro, fondo sfocato)
for k, f in enumerate(pagine):
    s = Image.open(f).convert("RGB")
    bg = s.resize((1536, 1920)).crop((228, 0, 1308, 1920)).filter(ImageFilter.GaussianBlur(45)); bg.paste(s, (0, 285))
    bg.save(T / f"v{k}.png")

TM = ("zscale=tin=arib-std-b67:min=bt2020nc:pin=bt2020:t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
      "tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
info = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=color_transfer",
                       "-of", "csv=p=0", clip], capture_output=True, text=True).stdout
pre = (TM + ",") if ("b67" in info or "2084" in info) else ""
args = ["ffmpeg", "-v", "error", "-y", "-ss", ss, "-t", f"{SEC}", "-i", clip, "-loop", "1", "-t", f"{SEC}", "-i", str(T / "cover.png")]
for k in range(len(pagine)):
    args += ["-loop", "1", "-t", f"{SEC}", "-i", str(T / f"v{k}.png")]
fc = (f"[0:v]{pre}fps=30,split[a][b];"
      "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,gblur=sigma=40,eq=brightness=-0.04[bg];"
      "[b]scale=1080:1350:force_original_aspect_ratio=increase,crop=1080:1350[fg];"
      "[fg][1:v]overlay=0:0:format=auto[cv];[bg][cv]overlay=0:285,format=yuv420p,setsar=1[s0];")
prev = "[s0]"; off = SEC - FADE
for k in range(len(pagine)):
    fc += f"[{k + 2}:v]fps=30,format=yuv420p,setsar=1[p{k}];"
for k in range(len(pagine)):
    lab = f"[x{k}]" if k < len(pagine) - 1 else "[v]"
    fc += f"{prev}[p{k}]xfade=transition=fade:duration={FADE}:offset={off:.2f}{lab}" + (";" if k < len(pagine) - 1 else "")
    prev = f"[x{k}]"; off += SEC - FADE
dest = K.REPO / "reel_tiktok" / f'{u["id"]}_tiktok.mp4'
subprocess.run(args + ["-filter_complex", fc, "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                       "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(dest)], check=True)
print("video:", dest)
