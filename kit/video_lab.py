#!/usr/bin/env python3
"""Video nello stile @studio4_lab (12/12/2026): sfondo foto/clip (Gemini) scurito,
titolo bianco, sottotitolo salmone, tag arancione, schede color panna, chiusura con contatti.
Uso: python3 kit/video_lab.py kit/video_lab/<id>.json
Ogni pagina: {"tag","titolo","sotto","grande","foto","schede":[[etichetta,testo],...],"sec","sfondo"}.
"sfondo" (o "sfondo" globale) = percorso di un .mp4 o di un'immagine; senza sfondo: verde scuro.
Scrive reel_tiktok/<id>_tiktok.mp4 e kit/video_lab/<id>_didascalia.txt"""
import sys, json, subprocess, os, shutil
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import s4kit as K
from playwright.sync_api import sync_playwright

u = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
TMP = K.TMP / f"lab_{u['id']}"; shutil.rmtree(TMP, ignore_errors=True); TMP.mkdir(parents=True)
W, H, FPS = 1080, 1920, 30

CSS = K.FONT + """
*{box-sizing:border-box;margin:0;padding:0}
html,body{background:transparent}
.s{width:1080px;height:1920px;position:relative;font-family:P,sans-serif;color:#fff;display:flex;flex-direction:column;align-items:center}
.top{margin-top:300px;width:900px;display:flex;flex-direction:column;align-items:center;text-align:center;gap:14px}
.tag{background:#E8552B;color:#fff;font-weight:700;font-size:34px;letter-spacing:1px;padding:10px 30px;border-radius:40px;text-transform:uppercase}
h1{font-weight:800;font-size:84px;line-height:1.08;text-shadow:0 4px 24px rgba(0,0,0,.55)}
.gr{font-weight:800;font-size:150px;line-height:1;text-shadow:0 4px 24px rgba(0,0,0,.55)}
.sub{font-weight:700;font-size:44px;color:#F4A58A;line-height:1.2;text-shadow:0 2px 14px rgba(0,0,0,.6)}
.sub2{font-weight:600;font-size:36px;color:#fff;opacity:.95;line-height:1.25;text-shadow:0 2px 14px rgba(0,0,0,.6)}
.ph{margin-top:28px;background:#fff;border-radius:34px;padding:26px;width:420px;height:520px;display:flex;align-items:center;justify-content:center;box-shadow:0 10px 40px rgba(0,0,0,.35)}
.ph img{max-width:100%;max-height:100%}
.cards{margin-top:36px;width:900px;display:flex;flex-direction:column;gap:22px}
.c{background:#F6EFE2;border-radius:28px;padding:24px 34px;box-shadow:0 8px 30px rgba(0,0,0,.3)}
.c b{display:block;color:#C8402A;font-weight:700;font-size:28px;letter-spacing:.5px;text-transform:uppercase;margin-bottom:6px}
.c span{display:block;color:#123B2A;font-weight:700;font-size:40px;line-height:1.22}
.fonte{position:absolute;bottom:290px;left:90px;right:90px;text-align:center;font-size:24px;font-weight:500;color:#fff;opacity:.8}
.logo{position:absolute;top:170px;left:50%;transform:translateX(-50%);height:90px;opacity:.95}
/* chiusura */
.fin{margin-top:330px;width:900px;display:flex;flex-direction:column;align-items:center;text-align:center;gap:22px}
.fin .lg{background:#fff;border-radius:30px;padding:30px 50px}.fin .lg img{width:560px}
.fin h2{font-weight:800;font-size:80px;margin-top:20px}
.fin p{font-weight:700;font-size:42px;line-height:1.3}
.fin .wa{color:#F07A4F;font-size:58px}
.fin .leg{font-weight:500;font-size:28px;opacity:.9;margin-top:60px;line-height:1.35}
"""

def pagina(pg):
    if pg.get("chiusura"):
        return (f'<div class="s"><div class="fin"><div class="lg"><img src="{K.LOGO.as_uri()}"></div>'
                f'<h2>Chiedilo al banco</h2><p>Via Pacinotti 1 · Vittoria (RG)</p>'
                f'<p class="wa">WhatsApp {u.get("whatsapp","393 666 4394")}</p><p>Tel. 0932 867040</p>'
                f'<p style="font-size:34px">Spedizioni in tutta Italia</p>'
                f'<div class="leg">{pg.get("legale","")}</div></div></div>')
    h = '<div class="s"><div class="top">'
    if pg.get("tag"): h += f'<div class="tag">{pg["tag"]}</div>'
    if pg.get("grande"): h += f'<div class="gr">{pg["grande"]}</div>'
    if pg.get("titolo"): h += f'<h1>{pg["titolo"]}</h1>'
    if pg.get("sotto"): h += f'<div class="sub">{pg["sotto"]}</div>'
    if pg.get("sotto2"): h += f'<div class="sub2">{pg["sotto2"]}</div>'
    h += '</div>'
    if pg.get("foto"): h += f'<div class="ph"><img src="{K._foto(pg["foto"])}"></div>'
    if pg.get("schede"):
        h += '<div class="cards">' + "".join(f'<div class="c"><b>{a}</b><span>{b}</span></div>' for a, b in pg["schede"]) + '</div>'
    if pg.get("fonte"): h += f'<div class="fonte">{pg["fonte"]}</div>'
    return h + '</div>'

pagine = u["pagine"]
html = "<!DOCTYPE html><html><head><meta charset='utf-8'><style>" + CSS + "</style></head><body>" + "".join(pagina(p) for p in pagine) + "</body></html>"
f = TMP / "p.html"; f.write_text(html, encoding="utf-8")
with sync_playwright() as pw:
    b = pw.chromium.launch(); p = b.new_page(viewport={"width": W, "height": H})
    p.goto(f.as_uri()); p.evaluate("document.fonts.ready"); p.wait_for_timeout(500)
    # controllo: niente deve uscire dalla zona sicura (sotto 1660 px)
    over = p.evaluate("()=>[...document.querySelectorAll('.s')].map((s,i)=>{const t=s.getBoundingClientRect().top;let m=0;s.querySelectorAll('.c,.ph,.sub,.sub2,h1,.fin p').forEach(e=>{m=Math.max(m,e.getBoundingClientRect().bottom-t)});return [i+1,Math.round(m)]})")
    print("fondo contenuti (px):", over)
    p.add_style_tag(content=".hid{visibility:hidden!important}")
    STRATI = {}
    for i in range(len(pagine)):
        s_ = p.locator(".s").nth(i)
        p.locator(".s").nth(i).screenshot(path=str(TMP / f"o{i}.png"), omit_background=True)
        # strati: 0 = intestazione (top/fin), poi foto, schede, fonte in ordine
        sel = [".top,.fin", ".ph", ".c", ".fonte"]
        els = []
        for q in sel:
            n = s_.locator(q).count()
            for k in range(n):
                els.append((q, k))
        STRATI[i] = []
        for j, (q, k) in enumerate(els):
            p.evaluate("([i,q,k])=>{const s=document.querySelectorAll('.s')[i];s.querySelectorAll('.top,.fin,.ph,.c,.fonte').forEach(e=>e.classList.add('hid'));const t=s.querySelectorAll(q)[k];t.classList.remove('hid');t.querySelectorAll('.c').forEach(e=>e.classList.add('hid'))}", [i, q, k])
            if q == ".top,.fin":  # le schede dentro .top non esistono, ma il contenitore .c sta fuori: ok
                pass
            out = TMP / f"o{i}_{j}.png"; s_.screenshot(path=str(out), omit_background=True); STRATI[i].append(out)
            p.evaluate("(i)=>document.querySelectorAll('.s')[i].querySelectorAll('.hid').forEach(e=>e.classList.remove('hid'))", i)
    b.close()

def sfondo_args(pg, sec):
    sf = pg.get("sfondo", u.get("sfondo"))
    dark = pg.get("scuro", u.get("scuro", 0.5))
    if sf and str(sf).endswith((".mp4", ".mov", ".webm")):
        inp = ["-stream_loop", "-1", "-ss", str(pg.get("da", 0)), "-i", str(K.REPO / sf)]
        bg = f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1"
    elif sf:
        inp = ["-framerate", str(FPS), "-loop", "1", "-i", str(K.REPO / sf)]
        n = int(sec * FPS)
        bg = (f"[0:v]scale={int(W*1.12)}:{int(H*1.12)}:force_original_aspect_ratio=increase,crop={int(W*1.12)}:{int(H*1.12)},"
              f"zoompan=z='1+0.06*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={FPS},setsar=1")
    else:
        inp = ["-f", "lavfi", "-i", f"color=c=0x0E3B27:s={W}x{H}:r={FPS}"]
        bg = "[0:v]vignette=PI/4,setsar=1"
    bg += f",eq=brightness=-{dark*0.35}:saturation={1-dark*0.3}" if sf else ""
    return inp, bg

parti = []
for i, pg in enumerate(pagine):
    sec = pg.get("sec", 5.5)
    inp, bg = sfondo_args(pg, sec)
    strati = STRATI[i]; n = len(strati)
    # tempi di comparsa: intestazione subito, poi gli altri distribuiti nel primo 70% della pagina
    t0 = [0.15] + [0.15 + (sec * 0.7 - 0.15) * k / max(1, n - 1) for k in range(1, n)]
    if pg.get("tempi"): t0 = pg["tempi"]
    fc = f"{bg}[b0];"
    extra = []
    for k, (st, png) in enumerate(zip(t0, strati)):
        extra += ["-loop", "1", "-framerate", str(FPS), "-t", str(sec), "-i", str(png)]
        fc += (f"[{k+1}:v]format=rgba,fade=t=in:st={st:.2f}:d=0.35:alpha=1[l{k}];"
               f"[b{k}][l{k}]overlay=x=0:y='if(lt(t,{st:.2f}),40,if(lt(t,{st+0.35:.2f}),40*(1-(t-{st:.2f})/0.35),0))'[b{k+1}];")
    fc += f"[b{n}]format=yuv420p,fade=t=in:st=0:d=0.25,fade=t=out:st={sec-0.25}:d=0.25[v]"
    out = TMP / f"s{i:02d}.tmp.mp4"
    cmd = ["ffmpeg", "-v", "error", "-y", *inp, *extra, "-filter_complex", fc, "-map", "[v]", "-t", str(sec), "-r", str(FPS),
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", str(out)]
    if pg.get("audio") or u.get("audio"): pass
    subprocess.run(cmd, check=True)
    fin = TMP / f"s{i:02d}.mp4"; out.rename(fin); parti.append(fin)
    print("pagina", i + 1, "ok")
(TMP / "lista.txt").write_text("".join(f"file '{x}'\n" for x in parti))
dest = K.REPO / "reel_tiktok" / f"{u['id']}_tiktok.mp4"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(TMP / "lista.txt"),
                "-c", "copy", "-movflags", "+faststart", str(dest)], check=True)
for i in range(len(pagine)):
    shutil.copy(TMP / f"o{i}.png", TMP / f"anteprima_{i+1}.png")
(Path(sys.argv[1]).with_name(f"{u['id']}_didascalia.txt")).write_text(u["didascalia"], encoding="utf-8")
if u.get("audio"):
    tmpd = dest.with_suffix(".tmp.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(dest), "-i", str(K.REPO / u["audio"]), "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-af", "apad", "-c:a", "aac", "-b:a", "160k", "-shortest", str(tmpd)], check=True)
    tmpd.replace(dest)
print("video:", dest)
