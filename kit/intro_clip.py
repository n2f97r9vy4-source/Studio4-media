#!/usr/bin/env python3
"""Mette davanti a un video del kit 3 secondi di un filmato vero con il titolo sopra.
Uso: python3 kit/intro_clip.py filmato.mov video_kit.mp4 "Riga 1|Riga 2 in colore" [inizio_s] [colore]"""
import sys, subprocess, tempfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import s4kit as K
from playwright.sync_api import sync_playwright
clip, vid, testo = sys.argv[1], sys.argv[2], sys.argv[3]
ss = sys.argv[4] if len(sys.argv) > 4 else "0.5"
acc = sys.argv[5] if len(sys.argv) > 5 else "#7CD992"
r1, r2 = (testo.split("|") + [""])[:2]
T = Path(tempfile.mkdtemp())
fonts = K.KIT / "fonts"
html = f"""<html><head><style>
@font-face{{font-family:P;src:url({(fonts/'Poppins-Bold.ttf').as_uri()});font-weight:800}}
@font-face{{font-family:P;src:url({(fonts/'Poppins-Bold.ttf').as_uri()});font-weight:700}}
body{{margin:0;width:1080px;height:1920px;background:transparent;font-family:P}}
.g{{position:absolute;inset:0;background:linear-gradient(180deg,rgba(0,0,0,.0) 35%,rgba(0,0,0,.72) 75%)}}
.t{{position:absolute;left:70px;right:70px;bottom:430px;color:#fff;font-weight:700;font-size:96px;line-height:1.04;letter-spacing:-2px;text-shadow:0 4px 30px rgba(0,0,0,.4)}}
.t span{{color:{acc}}}
.logo{{position:absolute;left:70px;top:150px;height:80px;filter:drop-shadow(0 0 12px rgba(255,255,255,.6))}}
</style></head><body><div class="g"></div><img class="logo" src="{K.LOGO.as_uri()}">
<div class="t">{r1}<br><span>{r2}</span></div></body></html>"""
(T / "o.html").write_text(html, encoding="utf-8")
with sync_playwright() as pw:
    b = pw.chromium.launch(); p = b.new_page(viewport={"width": 1080, "height": 1920})
    p.goto((T / "o.html").as_uri()); p.wait_for_timeout(500); p.screenshot(path=str(T / "o.png"), omit_background=True); b.close()
intro = T / "intro.mp4"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", ss, "-t", "3.2", "-i", clip, "-i", str(T / "o.png"), "-filter_complex",
    "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p[a];[a][1:v]overlay=0:0,format=yuv420p[v]",
    "-map", "[v]", "-an", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(intro)], check=True)
out = T / "out.mp4"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(intro), "-i", vid, "-filter_complex",
    "[0:v][1:v]xfade=transition=fade:duration=0.4:offset=2.8,format=yuv420p[v]", "-map", "[v]",
    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-movflags", "+faststart", str(out)], check=True)
Path(vid).write_bytes(out.read_bytes()); print("ok", vid)
