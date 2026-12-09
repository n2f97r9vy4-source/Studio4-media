#!/usr/bin/env python3
"""Video animato 1080x1920 (formato "Portento"): gancio con foto, slide 2 = prodotto + dato (unite), come agisce, dose, chiusura.
Uso: python3 kit/video_animato.py kit/animati/<id>.json [--fps 25] [--solo T1,T2,...]
Le animazioni sono calcolate dal tempo t (JS render(t)): ogni fotogramma e' uno screenshot di Playwright."""
import sys, json, subprocess, shutil, html
from pathlib import Path
from multiprocessing import Pool
import s4kit

KIT = Path(__file__).resolve().parent
REPO = KIT.parent
LOGO = KIT / "assets" / "logo_s4.png"
FONTS = KIT / "fonts"
W, H = 1080, 1920
DUR = 24.2


def fp(f):
    return (KIT / "fonts" / f).as_uri()


def esc(s):
    return html.escape(s, quote=False)


def build_html(sp):
    h, b, c, p, d, f = sp["hook"], sp["dato"], sp["agisce"], sp["prodotto"], sp["dose"], sp["chiusura"]
    tag = esc(sp["tag"])
    foto = lambda k: Path(sp[k]["file"]).resolve().as_uri()
    cred = lambda k: esc(sp[k]["credito"])
    bott = (REPO / sp["bottiglia"]).resolve().as_uri()

    cards = "".join(
        f'<div class="card" id="c{i}"><div class="ic">{esc(e)}</div><div><div class="ct">{esc(t)}</div><div class="cd">{esc(x)}</div></div></div>'
        for i, (e, t, x) in enumerate(c["voci"]))
    chipsD = "".join(f'<div class="chipD" id="pd{i}">{esc(t)}</div>' for i, t in enumerate(p["chip"]))
    chipsE = "".join(f'<div class="chipE" id="ce{i}"><span>✓</span>{esc(t)}</div>' for i, t in enumerate(d["chip"]))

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
#tag{{left:60px;top:182px;font-size:27px;font-weight:700;letter-spacing:3.5px;color:#1f8a3b;text-transform:uppercase}}
#tag i{{display:inline-block;width:15px;height:15px;border-radius:50%;background:#1f8a3b;margin-right:14px}}
#logo{{left:790px;top:150px;width:230px}}
#ph{{left:0;top:0;width:{W}px;height:{H}px;overflow:hidden;background:#123f1f}}
#phcred{{bottom:880px;left:60px}}
#ph img{{position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover}}
#fade{{left:0;top:0;width:{W}px;height:460px;background:linear-gradient(180deg,#f3f9f4 0%,rgba(243,249,244,.92) 35%,rgba(243,249,244,0) 100%)}}
#hcard{{left:60px;top:1065px;width:880px;background:#fff;border-radius:44px;padding:54px 54px 48px;box-shadow:0 20px 60px rgba(0,0,0,.18)}}
#hcard .t{{font-size:70px;font-weight:700;line-height:1.1;letter-spacing:-1.5px}}
#hcard .t em{{font-style:normal;color:#1f8a3b}}
.pillg{{display:inline-block;background:#1f8a3b;color:#fff;font-weight:700;font-size:32px;padding:20px 38px;border-radius:40px}}
#hcard .pillg{{margin-top:36px}}
.cred{{position:absolute;left:30px;bottom:22px;font-size:19px;color:rgba(255,255,255,.92);text-shadow:0 1px 6px rgba(0,0,0,.7)}}
.badge{{position:absolute;right:26px;top:26px;background:#fff;color:#123f1f;font-weight:700;font-size:26px;padding:12px 26px;border-radius:30px}}
#dk{{left:60px;top:985px;width:880px;height:400px;background:#123f1f;border-radius:44px;padding:44px 48px;color:#fff}}
#dk .l{{font-size:22px;font-weight:700;letter-spacing:3.5px;color:#cfe6d4;text-transform:uppercase}}
#dk .big{{font-size:104px;font-weight:700;letter-spacing:-3px;line-height:1.05;margin-top:12px}}
#dk .big small{{font-size:44px;font-weight:500;letter-spacing:0;margin-right:10px}}
#bar{{position:absolute;left:48px;top:218px;width:784px;height:12px;border-radius:6px;background:rgba(255,255,255,.2)}}
#barf{{position:absolute;left:0;top:0;height:12px;border-radius:6px;background:#fff;width:0}}
#knob{{position:absolute;top:-9px;width:30px;height:30px;border-radius:50%;background:#fff;left:0}}
#bl,#br{{position:absolute;top:246px;font-size:22px;font-weight:700;color:#fff}}
#bl{{left:48px}} #br{{right:48px}}
#dk .s{{position:absolute;left:48px;top:302px;font-size:29px;font-weight:500;color:#e8f4ea;width:790px;line-height:1.3}}
.chip{{left:60px;width:880px;background:#fff;border-radius:34px;padding:26px 34px;display:flex;align-items:center;gap:26px;font-size:32px;font-weight:700;line-height:1.25;box-shadow:0 8px 30px rgba(0,60,20,.08)}}
.chip .ic{{width:72px;height:72px;border-radius:36px;background:#e2f3e6;display:flex;align-items:center;justify-content:center;font-size:36px;flex:none}}
.chip b{{color:#1f8a3b}}
#chipB{{top:1410px}}
#pillB{{left:60px;top:1575px}}
.card{{position:absolute;left:60px;width:880px;height:140px;background:#fff;border-radius:34px;display:flex;align-items:center;gap:26px;padding:0 34px;box-shadow:0 8px 30px rgba(0,60,20,.08)}}
.card .ic{{width:72px;height:72px;border-radius:20px;background:#e2f3e6;display:flex;align-items:center;justify-content:center;font-size:38px;flex:none}}
.ct{{font-size:38px;font-weight:700;line-height:1.1}} .cd{{font-size:27px;color:#456;margin-top:6px;line-height:1.2}}
#pillC{{left:60px;top:1262px;background:#123f1f;color:#fff;font-weight:700;font-size:30px;padding:20px 38px;border-radius:40px;display:inline-block}}
#circ{{left:280px;top:255px;width:520px;height:520px;border-radius:50%;background:#1f8a3b}}
#bott{{left:0;top:0;height:740px}}
#badgeD{{left:690px;top:262px;width:176px;height:176px;border-radius:50%;background:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;font-weight:700;color:#123f1f;box-shadow:0 10px 30px rgba(0,0,0,.2);border:6px solid #1f8a3b}}
#badgeD b{{font-size:42px;line-height:1;color:#1f8a3b}} #badgeD span{{max-width:132px;font-size:17px;line-height:1.15;margin-top:4px}}
#nameD{{left:0;width:{W}px;top:795px;text-align:center;font-size:88px;font-weight:700;letter-spacing:-2px}}
#subD{{left:0;width:{W}px;top:908px;text-align:center;font-size:36px;font-weight:700;color:#1f8a3b}}
.chipD{{position:absolute;left:0;width:{W}px;text-align:center}}
.chipD{{background:#fff;left:auto;width:auto;font-size:28px;font-weight:700;padding:14px 30px;border-radius:30px;box-shadow:0 6px 20px rgba(0,60,20,.08);white-space:nowrap}}
#bx{{left:60px;top:927px;width:960px;height:285px;background:#123f1f;border-radius:44px;padding:40px 48px;color:#fff}}
#bx .l{{font-size:22px;font-weight:700;letter-spacing:3.5px;color:#cfe6d4;text-transform:uppercase}}
#bx .big{{font-size:110px;font-weight:700;letter-spacing:-3px;line-height:1.05;margin-top:6px}}
#bx .s{{font-size:28px;font-weight:500;color:#e8f4ea;margin-top:2px}}
#bottE{{left:70px;top:1250px;height:470px}}
.chipE{{position:absolute;left:395px;width:625px;background:#fff;border-radius:28px;height:100px;padding:0 26px;font-size:28px;font-weight:700;line-height:1.2;display:flex;gap:14px;align-items:center;box-shadow:0 6px 20px rgba(0,60,20,.08)}}
.chipE span{{color:#1f8a3b;font-size:30px}}
#lcard{{left:190px;top:360px;width:700px;height:290px;background:transparent;border-radius:52px;display:flex;align-items:center;justify-content:center}}
#lcard img{{width:520px}}
#ftit{{left:60px;top:740px;width:960px;font-size:72px;font-weight:700;line-height:1.12;letter-spacing:-1.5px}}
#ftit em{{font-style:normal;color:#1f8a3b}}
#fpill{{left:60px;top:1190px;background:#fff;border-radius:34px;padding:24px 34px;font-size:32px;font-weight:700;width:880px;line-height:1.25;box-shadow:0 8px 30px rgba(0,60,20,.08)}}
#flegal{{left:60px;top:1390px;width:900px;font-size:25px;color:#4d6b55;line-height:1.35;border-top:2px solid #bcd8c2;padding-top:24px}}
</style></head><body>
<div class="bgc" style="left:-260px;top:1050px;width:760px;height:760px"></div>
<div class="bgc" style="left:640px;top:480px;width:640px;height:640px"></div>
<div class="bgc" style="left:80px;top:1500px;width:520px;height:520px;background:rgba(40,150,70,.07)"></div>

<div id="ph" class="abs"><img id="phimg" src="{foto('hook')}" style="object-position:{h.get('focus','50% 50%')}"><div class="cred" id="phcred">{cred('hook')}</div></div>
<div id="fade" class="abs"></div>
<div id="hcard" class="abs"><div class="t">{h['titolo']}</div><div class="pillg">{esc(h['pill'])}</div></div>

<div id="sM" class="scene">
 <div id="circ" class="abs"></div><img id="bott" class="abs" src="{bott}">
 <div id="badgeD" class="abs"><b>{esc(p['badge'][0])}</b><span>{esc(p['badge'][1])}</span></div>
 <div id="nameD" class="abs">{esc(p['nome'])}</div><div id="subD" class="abs">{esc(p['sub'])}</div>
 <div id="dk" class="abs"><div class="l">{esc(b['label'])}</div><div class="big"><small>{esc(b.get('pre',''))}</small>{esc(b['grande'])}</div>
 <div id="bar"><div id="barf"></div><div id="knob"></div></div><div id="bl">{esc(b['sx'])}</div><div id="br">{esc(b['dx'])}</div>
 <div class="s">{esc(b['sotto'])}</div></div>
 <div id="chipB" class="abs chip"><div class="ic">{esc(b['chip'][0])}</div><div>{b['chip'][1]}</div></div>
 <div id="pillB" class="abs pillg">{esc(b['pill'])}</div>
</div>

<div id="sC" class="scene">
 <div id="ph2" class="abs" style="left:60px;top:292px;width:960px;height:436px;border-radius:44px;overflow:hidden;background:#123f1f"><img src="{foto('agisce')}" style="width:100%;height:100%;object-fit:cover"><div class="badge">{esc(c['badge'])}</div><div class="cred">{cred('agisce')}</div></div>
 {cards}
 <div id="pillC" class="abs">{esc(c['pill'])}</div>
</div>

<div id="sE" class="scene">
 <div id="ph3" class="abs" style="left:60px;top:290px;width:960px;height:598px;border-radius:44px;overflow:hidden;background:#123f1f"><img src="{foto('dose')}" style="width:100%;height:100%;object-fit:cover"><div class="badge">{esc(d['badge'])}</div><div class="cred">{cred('dose')}</div></div>
 <div id="bx" class="abs"><div class="l">{esc(d['label'])}</div><div class="big" id="bigE">{esc(d['grande'])}</div><div class="s">{esc(d['sotto'])}</div></div>
 <img id="bottE" class="abs" src="{bott}">
 {chipsE}
</div>

<div id="sF" class="scene">
 <div id="lcard" class="abs"><img src="{LOGO.as_uri()}"></div>
 <div id="ftit" class="abs">{f['titolo']}</div>
 <div id="fpill" class="abs">{esc(f['pill'])}</div>
 <div id="flegal" class="abs">{esc(f['legale'])}</div>
</div>

<div id="tag" class="abs"><i></i>{tag}</div><img id="logo" class="abs" src="{LOGO.as_uri()}">
<script>
const E=x=>x<0?0:x>1?1:1-Math.pow(1-x,3), L=(a,b,u)=>a+(b-a)*u, cl=x=>Math.max(0,Math.min(1,x));
const $=id=>document.getElementById(id);
function ap(el,t,t0,dur=0.5,dy=36){{const u=E((t-t0)/dur);el.style.opacity=u;el.style.transform=`translateY(${{(1-u)*dy}}px)`;}}
function ap2(el,t,t0,t1,dur=0.5,dy=36){{ // appare a t0, sparisce a t1
 const u=E((t-t0)/dur)*(1-cl((t-t1)/0.4));el.style.opacity=u;el.style.transform=`translateY(${{(1-E((t-t0)/dur))*dy}}px)`;}}
const cardsN={len(c['voci'])}, chipsDN={len(p['chip'])}, chipsEN={len(d['chip'])};
const BARV={b['barra']};
function render(t){{
 // Ordine: A gancio 0-3.9 | M prodotto+dato (2a slide) 3.9-10.6 | C come agisce 10.0-15.3 | E dose 15.1-20.6 | F chiusura 20.4-24.2
 const mo=E((t-10.0)/0.6);                       // M esce a sinistra
 // --- foto del gancio: schermo intero, poi dissolvenza
 const ph=$('ph');
 ph.style.opacity=t>=3.95?0:1-E((t-3.4)/0.5);
 $('phimg').style.transform=`scale(${{1+0.07*cl(t/3.6)}})`;
 $('phcred').style.opacity=cl((t-0.5)/0.4);
 $('fade').style.opacity=1-E((t-3.4)/0.5);
 const hc=$('hcard'); hc.style.opacity=(t<0.3?E(t/0.3):1)*(1-E((t-3.4)/0.4)); hc.style.transform=`translateY(${{t<0.3?(1-E(t/0.3))*30:0}}px)`;
 // header
 $('tag').style.opacity=(t>=20.4?0:1); $('logo').style.opacity=(t>=20.4?0:1);
 // --- scena M (slide 2: prodotto + dato)
 const sM=$('sM');
 sM.style.opacity=(t<3.9||t>10.7)?0:1; sM.style.transform=`translateX(${{-mo*1200}}px)`;
 const cs=E((t-4.1)/0.6); const circ=$('circ'); circ.style.transform=`scale(${{cs}})`; circ.style.opacity=cs;
 const bt=$('bott'); const BH=480; const bw=bt.naturalWidth/bt.naturalHeight*BH;
 bt.style.height=BH+'px'; bt.style.left=(540-bw/2)+'px'; bt.style.top='275px';
 bt.style.opacity=cs; bt.style.transform=`scale(${{L(0.6,1,cs)}})`;
 const bd=$('badgeD'); bd.style.opacity=E((t-5.0)/0.5); bd.style.transform=`scale(${{L(0.4,1,E((t-5.0)/0.5))}})`;
 ap($('nameD'),t,4.5); ap($('subD'),t,4.9);
 ap($('dk'),t,5.6,0.5,40);
 const bu=E((t-5.8)/1.6)*BARV; $('barf').style.width=(bu*784)+'px'; $('knob').style.left=(bu*784-15)+'px';
 ap($('chipB'),t,7.2); ap($('pillB'),t,8.6);
 // --- scena C (come agisce)
 const sC=$('sC'); const ci=E((t-10.0)/0.6), co=E((t-14.7)/0.5);
 sC.style.opacity=(t<10.0||t>15.3)?0:(1-co); sC.style.transform=`translateX(${{(1-ci)*1200}}px)`;
 const ct=[11.0,11.6,12.2];
 for(let i=0;i<cardsN;i++){{const el=$('c'+i);el.style.top=(769+i*158)+'px';ap(el,t,ct[i]);}}
 ap($('pillC'),t,13.0);
 // --- scena E (dose)
 const sE=$('sE'); const eo=E((t-19.6)/0.8);
 const showE=(t>=15.1&&t<20.6);
 ap($('ph3'),t,15.2,0.5,30); sE.style.transform=`translateY(${{eo*60}}px)`; sE.style.opacity=showE?(1-eo):0;
 ap($('bx'),t,15.5,0.5,30); $('bigE').style.opacity=E((t-16.0)/0.4);
 const be=$('bottE'); be.style.display=showE?'block':'none'; be.style.opacity=E((t-15.6)/0.4);
 const ex=[16.5,17.1,17.7]; for(let i=0;i<chipsEN;i++){{const el=$('ce'+i); el.style.top=(1235+i*118)+'px'; ap(el,t,ex[i]);}}
 // --- scena F (chiusura)
 const sF=$('sF'); sF.style.opacity=t>=20.4?1:0;
 ap($('lcard'),t,20.5,0.5,30); ap($('ftit'),t,21.0); ap($('fpill'),t,21.5); ap($('flegal'),t,21.5);
}}
</script></body></html>"""


def render_range(args):
    htmlp, frames_dir, idx_list, fps = args
    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        pg = br.new_page(viewport={"width": W, "height": H})
        pg.goto(Path(htmlp).as_uri()); pg.wait_for_load_state("load"); pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(600)
        for i in idx_list:
            pg.evaluate(f"render({i / fps})")
            pg.screenshot(path=f"{frames_dir}/f_{i:05d}.jpg", type="jpeg", quality=92)
        br.close()


def main():
    spec = Path(sys.argv[1]); sp = json.loads(spec.read_text())
    fps = 25
    if "--fps" in sys.argv: fps = int(sys.argv[sys.argv.index("--fps") + 1])
    tmp = Path("/tmp/anim_" + sp["id"]); shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
    pag = build_html(sp); s4kit.controlla_logo(pag)
    hp = tmp / "p.html"; hp.write_text(pag)
    if "--solo" in sys.argv:
        ts = [float(x) for x in sys.argv[sys.argv.index("--solo") + 1].split(",")]
        for n, t in enumerate(ts):
            render_range((hp, tmp, [int(round(t * fps))], fps))
        print("ok", [f"f_{int(round(t*fps)):05d}.jpg" for t in ts]); return
    n = int(DUR * fps)
    idx = list(range(n))
    parts = [idx[k::3] for k in range(3)]
    with Pool(3) as pool: pool.map(render_range, [(hp, tmp, pt, fps) for pt in parts])
    out = REPO / "reel_tiktok" / f"{sp['id']}_animato_tiktok.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", f"{tmp}/f_%05d.jpg", "-f", "lavfi", "-i",
                    "anullsrc=r=44100:cl=mono", "-t", str(DUR), "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "32k", "-shortest", "-movflags", "+faststart", str(out)], check=True)
    (REPO / "kit" / "animati" / f"{sp['id']}_didascalia.txt").write_text(sp.get("didascalia", ""))
    print("video:", out)


if __name__ == "__main__":
    main()
