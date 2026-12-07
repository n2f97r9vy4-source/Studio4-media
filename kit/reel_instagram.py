#!/usr/bin/env python3
"""Reel Instagram 1080x1920 dai contenuti già fatti per TikTok (richiesta di Valerio del 7/12/2026).

Uso:  python3 kit/reel_instagram.py kit/reel_instagram/<id>.json [--prova]

Due tipi di scheda:
  "tipo": "pagine"   le pagine del kit (copertina, dose, come agisce, lo sapevi) di kit/video_prodotto.py e dei caroselli
  "tipo": "animato"  il video animato di kit/video_animato.py, letto dalla sua scheda ("base": "kit/animati/<id>.json")

Cosa cambia rispetto al TikTok:
  - tutto quello che si legge sta nella zona sicura di Instagram (ZONA qui sotto): fuori restano solo sfondo e foto,
    perché in alto c'è la barra dei Reel, in basso nome, didascalia e audio, a destra i pulsanti;
  - il fondo del kit riempie tutto lo schermo (niente pagina incollata su una copia sfocata);
  - niente "scorri": in un Reel lo scorrimento porta al video dopo;
  - copertina 1080x1920 con il contenuto dentro il ritaglio 4:5 del feed e 3:4 della griglia del profilo;
  - traccia audio muta (la musica la mette Valerio dall'app), H.264 a 30 fotogrammi al secondo.

Scrive reel_instagram/<id>_reel.mp4, reel_instagram/<id>_copertina.jpg e kit/reel_instagram/<id>_didascalia_instagram.txt.
Si ferma se un testo esce dalla zona sicura o se i controlli del kit (produttori, parole assolute, dosi non registrate
in kit/prodotti.json, hashtag, frase obbligatoria) non passano. Con --prova fa solo i fotogrammi di controllo, con la
zona sicura e i ritagli disegnati sopra, in /tmp/reel_<id>/ e non tocca i file finali.
Serve Node con Playwright (già nel container) e ffmpeg."""
import sys, json, subprocess, shutil, html, re
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import s4kit as K
from PIL import Image, ImageDraw

KIT, REPO = K.KIT, K.REPO
JS = KIT / "reel_instagram.js"
W, H, FPS = 1080, 1920, 30
# Zona sicura dei testi. Meta indica per i Reel: 14% in alto, 35% in basso (con il pulsante delle inserzioni), 6% ai lati;
# per i Reel non sponsorizzati le guide danno circa 420 px in basso e 130 px a destra per i pulsanti.
ZONA = {"x0": 65, "x1": 950, "y0": 285, "y1": 1500}
FEED_45 = (285, 1635)      # ritaglio 4:5 dell'anteprima nel feed
GRIGLIA_34 = (240, 1680)   # ritaglio 3:4 della griglia del profilo
SCALA, SX, SY = 0.962, -12, 248   # la pagina 1080x1350 del kit dentro la zona sicura: x 65-950, y 306-1499


def node(*args):
    r = subprocess.run(["node", str(JS), *map(str, args)], capture_output=True, text=True)
    if r.returncode != 0:
        sys.exit("errore di resa:\n" + r.stderr[-3000:])
    return json.loads(r.stdout.strip().splitlines()[-1])


# ---------------------------------------------------------------- pagine del kit
CSS_PAGINE = f"""
body{{background:#222}}
.pg{{width:{W}px;height:{H}px;position:relative;overflow:hidden;margin-bottom:20px;background:linear-gradient(160deg,var(--bg1) 0%,var(--bg2) 100%)}}
.pg .s{{position:absolute;left:{SX}px;top:{SY}px;margin:0;background:none;overflow:visible;transform:scale({SCALA});transform-origin:0 0}}
.pg .swipe{{display:none}}
.pg .fit{{overflow:visible}}   /* l'ombra della foto non si taglia sul bordo della colonna */
"""


def html_pagine(u):
    doc = K.html_carosello({"tipo": "carosello", "colore": u["colore"], "argomento": u.get("argomento", ""), "slide": u["slide"]})
    testa, corpo = doc.split("<body>")
    parti = corpo.rsplit("</body>", 1)[0].split('<div class="s" ')[1:]
    assert len(parti) == len(u["slide"]), "numero di pagine diverso dalle slide"
    pagine = "".join(f'<div class="pg" style="{K._vars(u["colore"])}"><div class="s" {p}</div>' for p in parti)
    return testa.replace("</style>", CSS_PAGINE + "</style>") + "<body>" + pagine + "</body></html>"


def video_pagine(png, tempi, out):
    d, X, tr = tempi["pagine"], tempi.get("cambio", 0.4), tempi.get("transizione", "fade")
    assert len(d) == len(png), "tempi.pagine deve avere una durata per pagina"
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for f, s in zip(png, d):
        cmd += ["-loop", "1", "-t", str(s), "-framerate", str(FPS), "-i", str(f)]
    cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    fc = "".join(f"[{i}:v]scale={W}:{H}:in_range=full:out_color_matrix=bt709:out_range=tv,format=yuv420p,setsar=1[v{i}];" for i in range(len(png)))
    prev, acc = "v0", d[0]
    for i in range(1, len(png)):
        off = round(acc - X, 3)
        fc += f"[{prev}][v{i}]xfade=transition={tr}:duration={X}:offset={off}[x{i}];"
        prev, acc = f"x{i}", off + d[i]
    cmd += ["-filter_complex", fc.rstrip(";"), "-map", f"[{prev}]", "-map", f"{len(png)}:a", "-t", str(round(acc, 3))] + CODIFICA + [str(out)]
    subprocess.run(cmd, check=True)
    return round(acc, 2)


CODIFICA = ["-c:v", "libx264", "-preset", "slow", "-crf", "18", "-profile:v", "high", "-level", "4.1", "-refs", "4", "-pix_fmt", "yuv420p", "-r", str(FPS), "-g", str(FPS * 2),
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
            "-c:a", "aac", "-b:a", "128k", "-ar", "48000", "-movflags", "+faststart"]


# ---------------------------------------------------------------- video animato (stessa sequenza di kit/video_animato.py)
DUR = 24.2
T_FERMI = [2.0, 9.6, 14.5, 19.4, 23.6]   # un istante a scena ferma per ogni scena: lì si misura la zona sicura


def html_animato(sp, r):
    h, b, c, p, d, f = (sp[k] for k in ("hook", "dato", "agisce", "prodotto", "dose", "chiusura"))
    esc = lambda s: html.escape(s, quote=False)
    fp = lambda n: (KIT / "fonts" / n).as_uri()
    foto = lambda k: (REPO / sp[k]["file"]).resolve().as_uri()
    cred = lambda k: esc(sp[k]["credito"])
    bott = (REPO / sp["bottiglia"]).resolve().as_uri()
    logo = K.LOGO.as_uri()
    X0, X1 = ZONA["x0"], ZONA["x1"]; WB = X1 - X0; CX = (X0 + X1) / 2
    GIU = int(r.get("foto_gancio_giu", 0))          # la foto del gancio scende di tanti pixel (sopra si specchia)
    cop = r.get("copertina", {})
    cards = "".join(
        f'<div class="card" id="c{i}" data-z><div class="ic">{esc(e)}</div><div><div class="ct">{esc(t)}</div><div class="cd">{esc(x)}</div></div></div>'
        for i, (e, t, x) in enumerate(c["voci"]))
    chipsE = "".join(f'<div class="chipE" id="ce{i}" data-z><span>✓</span>{esc(t)}</div>' for i, t in enumerate(d["chip"]))
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:P;src:url({fp('Poppins-Regular.ttf')});font-weight:400}}
@font-face{{font-family:P;src:url({fp('Poppins-Medium.ttf')});font-weight:500}}
@font-face{{font-family:P;src:url({fp('Poppins-Bold.ttf')});font-weight:700}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:{W}px;height:{H}px;overflow:hidden;position:relative;font-family:P,'Noto Color Emoji',sans-serif;color:#123f1f;
background:linear-gradient(180deg,#eaf4ec 0%,#d6ead9 100%)}}
.abs{{position:absolute}}
.bgc{{position:absolute;border-radius:50%;background:rgba(40,150,70,.10)}}
.scene{{position:absolute;left:0;top:0;width:{W}px;height:{H}px}}
#tag{{left:{X0}px;top:314px;font-size:26px;font-weight:700;letter-spacing:3.5px;color:#1f8a3b;text-transform:uppercase;white-space:nowrap}}
#tag i{{display:inline-block;width:15px;height:15px;border-radius:50%;background:#1f8a3b;margin-right:14px}}
#logo{{left:{X1 - 210}px;top:302px;width:210px}}
#ph{{left:0;top:0;width:{W}px;height:{H}px;overflow:hidden;background:#123f1f}}
#phz{{position:absolute;left:0;top:0;width:{W}px;height:{H}px;transform-origin:50% 45%}}
#phz img{{position:absolute;left:0;width:100%;height:100%;object-fit:cover}}
#phimg{{top:{GIU}px}} #phmir{{top:{GIU - H}px;transform:scaleY(-1)}}
.cred{{position:absolute;left:30px;bottom:22px;font-size:19px;color:rgba(255,255,255,.92);text-shadow:0 1px 6px rgba(0,0,0,.7)}}
#phcred{{left:{X0 + 6}px;bottom:auto;top:0}}
#fade{{left:0;top:0;width:{W}px;height:680px;background:linear-gradient(180deg,#f3f9f4 0%,rgba(243,249,244,.95) 54%,rgba(243,249,244,0) 100%)}}
#hcard{{left:{X0}px;bottom:{H - ZONA['y1'] + 12}px;width:{WB}px;background:#fff;border-radius:44px;padding:50px 52px 46px;box-shadow:0 20px 60px rgba(0,0,0,.18);display:flex;align-items:flex-end;gap:22px}}
#hl{{flex:1;min-width:0}}
#hcard .t{{font-size:70px;font-weight:700;line-height:1.1;letter-spacing:-1.5px}}
#hcard .t em{{font-style:normal;color:#1f8a3b}}
.pillg{{display:inline-block;background:#1f8a3b;color:#fff;font-weight:700;font-size:32px;padding:20px 38px;border-radius:40px}}
#hcard .pillg{{margin-top:34px}}
#covp{{display:none;align-items:center;gap:18px;margin-top:34px}} #covp .pillg{{margin-top:0;font-size:36px;padding:16px 34px}}
#covp .cs{{font-size:28px;font-weight:700;line-height:1.15;color:#1f8a3b}}
#covb{{display:none;flex:none;width:170px;align-self:stretch;position:relative}}
#covb i{{position:absolute;left:50%;bottom:6px;width:240px;height:240px;margin-left:-120px;border-radius:50%;background:#e2f3e6}}
#covb img{{position:absolute;left:50%;bottom:-20px;height:470px;transform:translateX(-50%);filter:drop-shadow(0 14px 18px rgba(0,0,0,.25))}}
.badge{{position:absolute;right:26px;top:26px;background:#fff;color:#123f1f;font-weight:700;font-size:26px;padding:12px 26px;border-radius:30px}}
#circ{{left:{CX - 180}px;top:372px;width:360px;height:360px;border-radius:50%;background:#1f8a3b}}
#bott{{left:0;top:0;height:340px}}
#badgeD{{left:{CX + 92}px;top:366px;width:156px;height:156px;border-radius:50%;background:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;font-weight:700;color:#123f1f;box-shadow:0 10px 30px rgba(0,0,0,.2);border:6px solid #1f8a3b}}
#badgeD b{{font-size:38px;line-height:1;color:#1f8a3b}} #badgeD span{{max-width:118px;font-size:15.5px;line-height:1.15;margin-top:4px}}
#nameD{{left:{X0}px;width:{WB}px;top:738px;text-align:center;font-size:78px;font-weight:700;letter-spacing:-2px;white-space:nowrap;line-height:1.2}}
#subD{{left:{X0}px;width:{WB}px;top:832px;text-align:center;font-size:34px;font-weight:700;color:#1f8a3b;line-height:1.25}}
#dk{{left:{X0}px;top:892px;width:{WB}px;height:372px;background:#123f1f;border-radius:44px;padding:38px 46px;color:#fff}}
#dk .l{{font-size:22px;font-weight:700;letter-spacing:3.5px;color:#cfe6d4;text-transform:uppercase;white-space:nowrap}}
#dk .big{{font-size:98px;font-weight:700;letter-spacing:-3px;line-height:1.05;margin-top:8px;white-space:nowrap}}
#dk .big small{{font-size:42px;font-weight:500;letter-spacing:0;margin-right:10px}}
#bar{{position:absolute;left:46px;top:198px;width:{WB - 92}px;height:12px;border-radius:6px;background:rgba(255,255,255,.2)}}
#barf{{position:absolute;left:0;top:0;height:12px;border-radius:6px;background:#fff;width:0}}
#knob{{position:absolute;top:-9px;width:30px;height:30px;border-radius:50%;background:#fff;left:0}}
#bl,#br{{position:absolute;top:224px;font-size:22px;font-weight:700;color:#fff}}
#bl{{left:46px}} #br{{right:46px}}
#dk .s{{position:absolute;left:46px;top:276px;font-size:28px;font-weight:500;color:#e8f4ea;width:{WB - 92}px;line-height:1.3}}
.chip{{left:{X0}px;width:{WB}px;background:#fff;border-radius:32px;padding:17px 30px;display:flex;align-items:center;gap:24px;font-size:31px;font-weight:700;line-height:1.25;box-shadow:0 8px 30px rgba(0,60,20,.08)}}
.chip .ic{{width:68px;height:68px;border-radius:34px;background:#e2f3e6;display:flex;align-items:center;justify-content:center;font-size:34px;flex:none}}
.chip b{{color:#1f8a3b}}
#chipB{{top:1280px}}
#pillB{{left:{X0}px;top:1400px;font-size:30px;padding:18px 34px}}
#ph2,#ph3{{left:{X0}px;top:372px;width:{WB}px;border-radius:44px;overflow:hidden;background:#123f1f}}
#ph2{{height:480px}} #ph3{{height:430px}}
#ph2 img,#ph3 img{{width:100%;height:100%;object-fit:cover}}
.card{{position:absolute;left:{X0}px;width:{WB}px;height:140px;background:#fff;border-radius:34px;display:flex;align-items:center;gap:26px;padding:0 34px;box-shadow:0 8px 30px rgba(0,60,20,.08)}}
.card .ic{{width:72px;height:72px;border-radius:20px;background:#e2f3e6;display:flex;align-items:center;justify-content:center;font-size:38px;flex:none}}
.ct{{font-size:38px;font-weight:700;line-height:1.1}} .cd{{font-size:27px;color:#456;margin-top:6px;line-height:1.2}}
#pillC{{left:{X0}px;top:1350px;background:#123f1f;color:#fff;font-weight:700;font-size:30px;padding:20px 38px;border-radius:40px;display:inline-block}}
#bx{{left:{X0}px;top:822px;width:{WB}px;height:292px;background:#123f1f;border-radius:44px;padding:36px 46px;color:#fff}}
#bx .l{{font-size:22px;font-weight:700;letter-spacing:3.5px;color:#cfe6d4;text-transform:uppercase}}
#bx .big{{font-size:100px;font-weight:700;letter-spacing:-3px;line-height:1.05;margin-top:4px;white-space:nowrap}}
#bx .s{{font-size:28px;font-weight:500;color:#e8f4ea;margin-top:2px;line-height:1.3}}
#bottE{{left:0;top:1134px;height:334px}}
.chipE{{position:absolute;left:{X0 + 235}px;width:{WB - 235}px;background:#fff;border-radius:28px;height:100px;padding:0 26px;font-size:28px;font-weight:700;line-height:1.2;display:flex;gap:14px;align-items:center;box-shadow:0 6px 20px rgba(0,60,20,.08)}}
.chipE span{{color:#1f8a3b;font-size:30px}}
#fw{{left:{X0}px;top:372px;width:{WB}px;display:flex;flex-direction:column}}
#lcard{{align-self:center;width:700px;height:270px;background:#fff;border-radius:52px;display:flex;align-items:center;justify-content:center;box-shadow:0 20px 50px rgba(0,60,20,.12)}}
#lcard img{{width:520px}}
#ftit{{margin-top:60px;font-size:74px;font-weight:700;line-height:1.12;letter-spacing:-1.5px}}
#ftit em{{font-style:normal;color:#1f8a3b}}
#fpill{{margin-top:54px;background:#fff;border-radius:34px;padding:26px 36px;font-size:34px;font-weight:700;line-height:1.25;box-shadow:0 8px 30px rgba(0,60,20,.08)}}
#flegal{{margin-top:48px;font-size:26px;color:#4d6b55;line-height:1.35;border-top:2px solid #bcd8c2;padding-top:24px}}
</style></head><body>
<div class="bgc" style="left:-260px;top:1050px;width:760px;height:760px"></div>
<div class="bgc" style="left:640px;top:480px;width:640px;height:640px"></div>
<div class="bgc" style="left:80px;top:1500px;width:520px;height:520px;background:rgba(40,150,70,.07)"></div>

<div id="ph" class="abs"><div id="phz"><img id="phmir" src="{foto('hook')}" style="object-position:{h.get('focus','50% 50%')}"><img id="phimg" src="{foto('hook')}" style="object-position:{h.get('focus','50% 50%')}"></div><div class="cred" id="phcred" data-z>{cred('hook')}</div></div>
<div id="fade" class="abs"></div>
<div id="hcard" class="abs" data-z><div id="hl"><div class="t">{h['titolo']}</div><div class="pillg" id="hpill">{esc(h['pill'])}</div>
<div id="covp"><span class="pillg">{esc(cop.get('pill', p['nome']))}</span><span class="cs">{cop.get('riga', esc(p['sub']))}</span></div></div>
<div id="covb"><i></i><img id="covi" src="{bott}" data-z></div></div>

<div id="sM" class="scene">
 <div id="circ" class="abs" data-z></div><img id="bott" class="abs" src="{bott}" data-z>
 <div id="badgeD" class="abs" data-z><b>{esc(p['badge'][0])}</b><span>{esc(p['badge'][1])}</span></div>
 <div id="nameD" class="abs" data-z>{esc(p['nome'])}</div><div id="subD" class="abs" data-z>{esc(p['sub'])}</div>
 <div id="dk" class="abs" data-z><div class="l">{esc(b['label'])}</div><div class="big"><small>{esc(b.get('pre',''))}</small>{esc(b['grande'])}</div>
 <div id="bar"><div id="barf"></div><div id="knob"></div></div><div id="bl">{esc(b['sx'])}</div><div id="br">{esc(b['dx'])}</div>
 <div class="s">{esc(b['sotto'])}</div></div>
 <div id="chipB" class="abs chip" data-z><div class="ic">{esc(b['chip'][0])}</div><div>{b['chip'][1]}</div></div>
 <div id="pillB" class="abs pillg" data-z>{esc(b['pill'])}</div>
</div>

<div id="sC" class="scene">
 <div id="ph2" class="abs" data-z><img src="{foto('agisce')}"><div class="badge">{esc(c['badge'])}</div><div class="cred">{cred('agisce')}</div></div>
 {cards}
 <div id="pillC" class="abs" data-z>{esc(c['pill'])}</div>
</div>

<div id="sE" class="scene">
 <div id="ph3" class="abs" data-z><img src="{foto('dose')}"><div class="badge">{esc(d['badge'])}</div><div class="cred">{cred('dose')}</div></div>
 <div id="bx" class="abs" data-z><div class="l">{esc(d['label'])}</div><div class="big" id="bigE">{esc(d['grande'])}</div><div class="s">{esc(d['sotto'])}</div></div>
 <img id="bottE" class="abs" src="{bott}" data-z>
 {chipsE}
</div>

<div id="sF" class="scene"><div id="fw" class="abs">
 <div id="lcard" data-z><img src="{logo}"></div>
 <div id="ftit" data-z>{f['titolo']}</div>
 <div id="fpill" data-z>{esc(f['pill'])}</div>
 <div id="flegal" data-z>{esc(f['legale'])}</div>
</div></div>

<div id="tag" class="abs" data-z><i></i>{esc(sp['tag'])}</div><img id="logo" class="abs" src="{logo}" data-z>
<script>
const E=x=>x<0?0:x>1?1:1-Math.pow(1-x,3), L=(a,b,u)=>a+(b-a)*u, cl=x=>Math.max(0,Math.min(1,x));
const $=id=>document.getElementById(id);
function ap(el,t,t0,dur=0.5,dy=36){{const u=E((t-t0)/dur);el.style.opacity=u;el.style.transform=`translateY(${{(1-u)*dy}}px)`;}}
const cardsN={len(c['voci'])}, chipsEN={len(d['chip'])};
const BARV={b['barra']}, BARW={WB - 92}, CX={CX}, X0={X0};
function render(t){{
 // Stessa sequenza del TikTok: A gancio 0-3.9 | M prodotto+dato 3.9-10.6 | C come agisce 10.0-15.3 | E dose 15.1-20.6 | F chiusura 20.4-24.2
 const mo=E((t-10.0)/0.6);
 const ph=$('ph');
 ph.style.opacity=t>=3.95?0:1-E((t-3.4)/0.5);
 $('phz').style.transform=`scale(${{1+0.07*cl(t/3.6)}})`;
 const hc=$('hcard'); hc.style.opacity=(t<0.3?E(t/0.3):1)*(1-E((t-3.4)/0.4)); hc.style.transform=`translateY(${{t<0.3?(1-E(t/0.3))*30:0}}px)`;
 const pc=$('phcred'); pc.style.top=(hc.offsetTop-40)+'px'; pc.style.opacity=cl((t-0.5)/0.4);
 $('fade').style.opacity=1-E((t-3.4)/0.5);
 $('tag').style.opacity=(t>=20.4?0:1); $('logo').style.opacity=(t>=20.4?0:1);
 // --- scena M (prodotto + dato)
 const sM=$('sM');
 sM.style.opacity=(t<3.9||t>10.7)?0:1; sM.style.transform=`translateX(${{-mo*1200}}px)`;
 const cs=E((t-4.1)/0.6); const circ=$('circ'); circ.style.transform=`scale(${{cs}})`; circ.style.opacity=cs;
 const bt=$('bott'); const BH=340; const bw=bt.naturalWidth/bt.naturalHeight*BH;
 bt.style.height=BH+'px'; bt.style.left=(CX-bw/2)+'px'; bt.style.top='382px';
 bt.style.opacity=cs; bt.style.transform=`scale(${{L(0.6,1,cs)}})`;
 const bd=$('badgeD'); bd.style.opacity=E((t-5.0)/0.5); bd.style.transform=`scale(${{L(0.4,1,E((t-5.0)/0.5))}})`;
 ap($('nameD'),t,4.5); ap($('subD'),t,4.9);
 ap($('dk'),t,5.6,0.5,40);
 const bu=E((t-5.8)/1.6)*BARV; $('barf').style.width=(bu*BARW)+'px'; $('knob').style.left=(bu*BARW-15)+'px';
 ap($('chipB'),t,7.2); ap($('pillB'),t,8.6);
 // --- scena C (come agisce)
 const sC=$('sC'); const ci=E((t-10.0)/0.6), co=E((t-14.7)/0.5);
 sC.style.opacity=(t<10.0||t>15.3)?0:(1-co); sC.style.transform=`translateX(${{(1-ci)*1200}}px)`;
 const ct=[11.0,11.6,12.2];
 for(let i=0;i<cardsN;i++){{const el=$('c'+i);el.style.top=(874+i*156)+'px';ap(el,t,ct[i]);}}
 ap($('pillC'),t,13.0);
 // --- scena E (dose)
 const sE=$('sE'); const eo=E((t-19.6)/0.8);
 const showE=(t>=15.1&&t<20.6);
 ap($('ph3'),t,15.2,0.5,30); sE.style.transform=`translateY(${{eo*60}}px)`; sE.style.opacity=showE?(1-eo):0;
 ap($('bx'),t,15.5,0.5,30); $('bigE').style.opacity=E((t-16.0)/0.4);
 const be=$('bottE'); be.style.display=showE?'block':'none'; be.style.opacity=E((t-15.6)/0.4);
 be.style.left=(X0+(215-be.naturalWidth/be.naturalHeight*334)/2)+'px';
 const ex=[16.5,17.1,17.7]; for(let i=0;i<chipsEN;i++){{const el=$('ce'+i); el.style.top=(1134+i*118)+'px'; ap(el,t,ex[i]);}}
 // --- scena F (chiusura)
 const sF=$('sF'); sF.style.opacity=t>=20.4?1:0;
 ap($('lcard'),t,20.5,0.5,30); ap($('ftit'),t,21.0); ap($('fpill'),t,21.5); ap($('flegal'),t,21.5);
}}
// copertina per la griglia: il gancio con il prodotto al posto di "Quale?"
// (la bottiglia sta dentro il riquadro bianco: lo scontorno ha il fondo sfumato, sulla foto si vedrebbe)
function copertina(){{ const hc=$('hcard'), tt=hc.querySelector('.t'); $('hpill').style.display='none'; $('covp').style.display='flex';
 $('covb').style.display='block'; tt.style.whiteSpace='nowrap';
 let f=70; while(tt.scrollWidth>tt.clientWidth+1&&f>44){{f--;tt.style.fontSize=f+'px';}}
 $('phcred').style.top=(hc.offsetTop-40)+'px'; return f; }}
</script></body></html>"""


def video_animato(cart, out):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(FPS), "-i", f"{cart}/f_%05d.jpg", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                    "-t", str(DUR), "-vf", "scale=in_range=full:out_color_matrix=bt709:out_range=tv,format=yuv420p"] + CODIFICA + [str(out)], check=True)


# ---------------------------------------------------------------- controlli
def fuori_zona(b, tol=1):
    return b["x0"] < ZONA["x0"] - tol or b["x1"] > ZONA["x1"] + tol or b["y0"] < ZONA["y0"] - tol or b["y1"] > ZONA["y1"] + tol


def controlla_testi(u, parti, didascalia):
    """Controlli del kit più quelli della bacheca per Instagram. Ritorna la lista degli errori."""
    prodotti = json.loads((KIT / "prodotti.json").read_text(encoding="utf-8"))
    e, a = K.controlla_testi({"tipo": "carosello" if u["tipo"] == "pagine" else "reel", "slide": parti, "didascalia": didascalia,
                              "prodotti": u["prodotti"]}, prodotti)
    err = [x for x in e if "storia" not in x and "campo" not in x]
    tutto = K.testo_piatto(parti).lower()
    if re.search(r"(?<![a-zà-ù])scorr[ia](?![a-zà-ù])", tutto):
        err.append("nel Reel non si scrive 'scorri': lo scorrimento porta al video dopo")
    tag = re.findall(r"#[\wà-ù]+", didascalia)
    if not 1 <= len(tag) <= 5:
        err.append(f"hashtag: {len(tag)} (la bacheca ne vuole al massimo 5)")
    if "#" in "\n".join(didascalia.strip().splitlines()[:-1]):
        err.append("gli hashtag vanno solo nell'ultima riga")
    if K.DISC not in didascalia:
        err.append("manca la frase obbligatoria sui prodotti fitosanitari")
    if "4395" in didascalia or "4395" in tutto:
        err.append("numero WhatsApp sbagliato (4395): quello giusto è 393 666 4394")
    if "tiktok" in didascalia.lower():
        err.append("la didascalia di Instagram non nomina TikTok")
    if len(didascalia) > 2200:
        err.append(f"didascalia di {len(didascalia)} caratteri: Instagram ne accetta 2.200")
    return err, a


def guida(src, dst):
    """Disegna sul fotogramma la zona sicura, i ritagli 4:5 e 3:4 e lo schema dei comandi di Instagram (solo per il controllo)."""
    im = Image.open(src).convert("RGBA"); ov = Image.new("RGBA", im.size, (0, 0, 0, 0)); dr = ImageDraw.Draw(ov)
    R = (230, 30, 30, 70)
    dr.rectangle([0, 0, W, ZONA["y0"]], fill=R); dr.rectangle([0, ZONA["y1"], W, H], fill=R)
    dr.rectangle([0, ZONA["y0"], ZONA["x0"], ZONA["y1"]], fill=R); dr.rectangle([ZONA["x1"], ZONA["y0"], W, ZONA["y1"]], fill=R)
    for y in FEED_45: dr.line([0, y, W, y], fill=(0, 90, 255, 255), width=4)
    for y in GRIGLIA_34: dr.line([0, y, W, y], fill=(160, 0, 200, 255), width=4)
    for y in (1090, 1210, 1330, 1450, 1570, 1690): dr.ellipse([975, y - 38, 1051, y + 38], outline=(20, 20, 20, 230), width=6)   # pulsanti
    for y, w in ((1640, 420), (1705, 700), (1765, 520)): dr.rounded_rectangle([40, y, 40 + w, y + 36], 12, fill=(20, 20, 20, 150))  # nome, didascalia, audio
    dr.rounded_rectangle([40, 110, 260, 160], 12, fill=(20, 20, 20, 150))                                                           # "Reels"
    Image.alpha_composite(im, ov).convert("RGB").save(dst, quality=88)


# ---------------------------------------------------------------- principale
def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        sys.exit(__doc__)
    prova = "--prova" in sys.argv
    u = json.loads(Path(args[0]).read_text(encoding="utf-8"))
    tmp = Path("/tmp/reel_" + u["id"]); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
    did = K.didascalia_finale(u["didascalia"])
    problemi = []

    if u["tipo"] == "pagine":
        parti = u["slide"]
        (tmp / "p.html").write_text(html_pagine(u), encoding="utf-8")
        (tmp / "opt.json").write_text(json.dumps({"fit": K.JS_FIT, "titolo": u.get("copertina_adatta") == "titolo"}), encoding="utf-8")
        m = node("pagine", tmp / "p.html", tmp, tmp / "opt.json")
        print("adattamento pagine:", m["fit"], "| titolo copertina px:", m["titolo_px"])
        for n, (ok, k) in enumerate(m["fit"]):
            if not ok:
                problemi.append(f"pagina {n + 1}: troppo testo, non entra nemmeno rimpicciolito")
        for n, b in enumerate(m["ingombri"]):
            print(f"pagina {n + 1}: testi da x {b['x0']}-{b['x1']}, y {b['y0']}-{b['y1']}")
            if fuori_zona(b):
                problemi.append(f"pagina {n + 1}: esce dalla zona sicura {ZONA}: {b}")
        fermi = [tmp / f"p{i + 1}.png" for i in range(len(parti))]
    elif u["tipo"] == "animato":
        sp = json.loads((REPO / u["base"]).read_text(encoding="utf-8"))
        parti = [sp[k] for k in ("hook", "dato", "agisce", "prodotto", "dose", "chiusura")] + [u.get("copertina", {})]
        (tmp / "p.html").write_text(html_animato(sp, u), encoding="utf-8")
        fermi = []
        for t in T_FERMI:
            out = tmp / f"t_{t:04.1f}.png"
            m = node("fermo", tmp / "p.html", out, t, "-", json.dumps(ZONA))
            print(f"t={t}: testi da x {m['ingombro']['x0']}-{m['ingombro']['x1']}, y {m['ingombro']['y0']}-{m['ingombro']['y1']}")
            problemi += [f"t={t}: {x['id']} esce dalla zona sicura: {x}" for x in m["fuori"]]
            fermi.append(out)
        cop = tmp / "copertina.png"
        m = node("fermo", tmp / "p.html", cop, u.get("copertina", {}).get("secondo", 2.0), "copertina", json.dumps(ZONA))
        print(f"copertina: testi da x {m['ingombro']['x0']}-{m['ingombro']['x1']}, y {m['ingombro']['y0']}-{m['ingombro']['y1']}")
        problemi += [f"copertina: {x['id']} esce dalla zona sicura: {x}" for x in m["fuori"]]
        fermi.append(cop)
    else:
        sys.exit(f'tipo sconosciuto: {u["tipo"]} (pagine, animato)')

    err, avv = controlla_testi(u, parti, did)
    problemi += err
    if avv:
        print("avvisi:", avv)
    for i, f in enumerate(fermi):
        guida(f, tmp / f"prova_{i + 1}.jpg")
    print("fotogrammi di controllo:", tmp / "prova_*.jpg")
    if problemi:
        sys.exit("FERMO, da correggere:\n- " + "\n- ".join(problemi))
    if prova:
        print("prova senza errori; file finali non toccati"); return

    OUT = REPO / "reel_instagram"; OUT.mkdir(exist_ok=True)
    video, copertina = OUT / f'{u["id"]}_reel.mp4', OUT / f'{u["id"]}_copertina.jpg'
    if u["tipo"] == "pagine":
        dur = video_pagine(fermi, u["tempi"], video)
        Image.open(fermi[0]).convert("RGB").save(copertina, quality=93)
    else:
        fr = tmp / "fr"; fr.mkdir()
        node("animato", tmp / "p.html", fr, FPS, int(round(DUR * FPS)), 4)
        video_animato(fr, video); dur = DUR
        Image.open(tmp / "copertina.png").convert("RGB").save(copertina, quality=93)
        shutil.rmtree(fr)
    (KIT / "reel_instagram" / f'{u["id"]}_didascalia_instagram.txt').write_text(did, encoding="utf-8")
    print(f"video: {video} ({dur} s)\ncopertina: {copertina}\ndidascalia: kit/reel_instagram/{u['id']}_didascalia_instagram.txt ({len(did)} caratteri)")


if __name__ == "__main__":
    main()
