#!/usr/bin/env python3
"""Video 'agronomo in serra' 1080x1920: sfondo = serra di pomodoro, voce narrante, sottotitoli e banner sincronizzati.
Uso:  python3 kit/video_agronomo.py kit/agronomo/<id>.json [--solo T1,T2,...] [--fps 30]
Se la specifica ha "soggetto" (video girato sul banco + maschere mano/flacone) il fondo e' una foto di serra e al centro
c'e' la mano che regge il flacone (kit/plate_mano.py); altrimenti il flacone sta nel cerchio sopra lo sfondo.
1) se mancano, genera voce e tempi con kit/voce_tts.py (Kokoro, voce italiana maschile);
2) disegna ogni fotogramma con Playwright (render(t) in JS) e li codifica con ffmpeg insieme alla voce.
Esce reel_tiktok/<id>_tiktok.mp4 (e con --solo scrive i fotogrammi di controllo in /tmp/agr_<id>/s_<t>.jpg)."""
import sys, json, subprocess, shutil, html
import s4kit
from pathlib import Path
from multiprocessing import Pool

KIT = Path(__file__).resolve().parent
REPO = KIT.parent
LOGO = KIT / "assets" / "logo_s4.png"
W, H = 1080, 1920


def fp(f):
    return (KIT / "fonts" / f).as_uri()


def esc(s):
    return html.escape(s, quote=False)


def uri(rel):
    return (REPO / rel).resolve().as_uri()


def banner_html(i, b):
    t = b["tipo"]
    if t == "titolo":
        return f'<div class="bn" id="b{i}"><div class="t">{b["titolo"]}</div><div class="pillg">{esc(b["pill"])}</div></div>'
    if t == "foto":
        return (f'<div class="bn photo" id="b{i}"><img src="{uri(b["file"])}"><div class="shade"></div>'
                f'<div class="badge">{esc(b["badge"])}</div><div class="pt">{esc(b["titolo"])}</div>'
                f'<div class="ps">{esc(b["sotto"])}</div><div class="cr">{esc(b["credito"])}</div></div>')
    if t == "card":
        return (f'<div class="bn sc" id="b{i}"><div class="ic">{esc(b["emoji"])}</div>'
                f'<div><div class="ct">{esc(b["titolo"])}</div><div class="cd">{esc(b["sotto"])}</div></div></div>')
    if t == "dose":
        return (f'<div class="bn dk" id="b{i}"><div class="dl">{esc(b["label"])}</div><div class="db">{esc(b["badge"])}</div>'
                f'<div class="big">{esc(b.get("pre",""))}{esc(b["grande"])}<small>{esc(b["unita"])}</small></div>'
                f'<div class="ds">{esc(b["sotto"])}</div></div>')
    if t == "doppia":
        rows = "".join(f'<div class="chipr {"warn" if k == "warn" else ""}"><span class="ei">{esc(e)}</span>{esc(x)}</div>'
                       for e, x, k in b["righe"])
        return f'<div class="bn dbl" id="b{i}">{rows}</div>'
    if t == "chiusura":
        return (f'<div class="bn end" id="b{i}"><img class="lg" src="{LOGO.as_uri()}"><div class="t2">{b["titolo"]}</div>'
                f'<div class="pillg">{esc(b["pill"])}</div><div class="leg">{esc(b["legale"])}</div></div>')
    raise ValueError(t)


MANO_CSS = """
#shade{display:none}
#name{top:50px;left:56px}#name .n{font-size:46px}#name .g{font-size:19px;margin-top:8px}
#logo{top:44px;left:812px;padding:11px 14px;border-radius:22px}#logo img{width:176px}
.bn{top:176px;left:56px;width:968px;border-radius:34px;padding:24px 34px 24px;box-shadow:0 14px 44px rgba(0,0,0,.34)}
.t{font-size:54px;line-height:1.08;letter-spacing:-1.2px}
.pillg{font-size:27px;padding:12px 28px;margin-top:16px;border-radius:32px}
.photo{height:318px;padding:0}
.photo .badge{left:22px;top:18px;font-size:21px;padding:8px 18px}
.photo .pt{left:28px;bottom:78px;font-size:48px}
.photo .ps{left:30px;bottom:40px;font-size:25px}
.photo .cr{left:28px;bottom:10px;font-size:15px}
.sc{padding:22px 32px;gap:26px}.sc .ic{width:84px;height:84px;font-size:46px;border-radius:22px}
.ct{font-size:44px;letter-spacing:-.8px}.cd{font-size:26px;margin-top:5px}
.dk{padding:24px 36px 26px}.dk .dl{font-size:20px;letter-spacing:2.6px}.dk .db{right:28px;top:20px;font-size:20px;padding:7px 16px}
.dk .big{font-size:104px;margin-top:14px;letter-spacing:-2.5px}.dk .big small{font-size:44px}.dk .ds{font-size:31px;margin-top:2px}
.dbl{padding:0}.chipr{padding:17px 30px;font-size:37px;margin-bottom:14px;border-radius:30px;gap:20px}.chipr .ei{font-size:44px}
.end{padding:22px 34px 20px}.end .lg{width:250px}.t2{font-size:48px;margin-top:12px}.end .pillg{font-size:25px;padding:12px 26px;margin-top:14px}
.leg{font-size:19px;line-height:1.3;margin-top:14px}
.chipb{width:300px;padding:14px 18px;gap:12px;border-radius:26px}.ei2{width:46px;height:46px;font-size:26px;border-radius:13px}
.cbt{font-size:28px}.cbs{font-size:20px}
.sub{top:1604px;left:30px;width:1020px;height:210px}.sb{font-size:54px;line-height:1.48;padding:5px 24px}
#cred{left:56px;top:1862px;font-size:17px}
"""


def build_html(sp, tm, dur):
    mano = "soggetto" in sp
    fr = {f["id"]: f for f in tm["frasi"]}
    bn = sp["banner"]
    tl = []
    for i, b in enumerate(bn):
        tin = max(0.0, fr[b["da"]]["t0"] - 0.12)
        tout = fr[b["a"]]["t1"] + 0.06 if i < len(bn) - 1 else 1e9
        tl.append([tin, tout])
    banners = "".join(banner_html(i, b) for i, b in enumerate(bn))
    chips = ""
    chip_tl = []
    for i, c in enumerate(sp.get("chip_bottiglia", [])):
        pos = f"top:{760 + i * 200}px;left:{22 if i % 2 == 0 else 758}px" if mano else f"top:{880 + i * 150}px"
        chips += (f'<div class="chipb" id="cb{i}" style="{pos}"><div class="ei2">{esc(c["emoji"])}</div>'
                  f'<div><div class="cbt">{esc(c["titolo"])}</div><div class="cbs">{esc(c["sotto"])}</div></div></div>')
        chip_tl.append([fr[c["da"]]["t0"] + 0.15, fr[c["a"]]["t1"] + 0.06])
    subs, sub_tl = "", []
    for fi, f in enumerate(tm["frasi"]):
        for ci, ch in enumerate(f["chunks"]):
            subs += f'<div class="sub" id="s{fi}_{ci}"><span class="sb">{ch["sub"]}</span></div>'
            nxt = f["chunks"][ci + 1]["t0"] if ci + 1 < len(f["chunks"]) else None
            if nxt is not None:
                sub_tl.append([f"s{fi}_{ci}", ch["t0"] - 0.05, nxt - 0.09, 0.07])
            else:
                sub_tl.append([f"s{fi}_{ci}", ch["t0"] - 0.05, ch["t1"] + 0.22, 0.15])
    data = json.dumps({"tl": tl, "chip": chip_tl, "sub": sub_tl, "dur": dur, "mano": mano}, ensure_ascii=False)
    css_mano = MANO_CSS if mano else ""
    bg_html = '<div id="bg"><img id="bgi"></div>' if mano else f'<div id="bg"><img id="bgi" src="{uri(sp["sfondo"]["file"])}"></div>'
    bott_html = "" if mano else f'<div id="bott" class="abs"><img id="botti" src="{uri(sp["bottiglia"])}"></div>'
    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face{{font-family:P;src:url({fp('Poppins-Regular.ttf')});font-weight:400}}
@font-face{{font-family:P;src:url({fp('Poppins-Medium.ttf')});font-weight:500}}
@font-face{{font-family:P;src:url({fp('Poppins-Bold.ttf')});font-weight:700}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{width:{W}px;height:{H}px;overflow:hidden;position:relative;font-family:P,'Noto Color Emoji',sans-serif;color:#123f1f;background:#0f2a17}}
.abs{{position:absolute}}
#bg{{position:absolute;left:0;top:0;width:{W}px;height:{H}px;overflow:hidden}}
#bg img{{position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover;transform-origin:50% 62%}}
#shade{{position:absolute;left:0;top:0;width:{W}px;height:{H}px;
background:linear-gradient(180deg,rgba(6,30,14,.62) 0%,rgba(6,30,14,.30) 22%,rgba(6,30,14,.05) 42%,rgba(6,30,14,.12) 62%,rgba(6,30,14,.62) 82%,rgba(6,30,14,.80) 100%)}}
#name{{left:60px;top:132px;color:#fff;text-shadow:0 2px 14px rgba(0,0,0,.55)}}
#name .n{{font-size:50px;font-weight:700;letter-spacing:-1px;line-height:1}}
#name .g{{font-size:22px;font-weight:700;letter-spacing:3.2px;text-transform:uppercase;margin-top:10px;color:#d9f2de}}
#name .g i{{display:inline-block;width:13px;height:13px;border-radius:50%;background:#46c26a;margin-right:12px}}
#logo{{left:796px;top:128px;background:transparent;padding:15px 18px;filter:drop-shadow(0 0 10px rgba(255,255,255,.55))}}
#logo img{{width:206px;display:block}}
.bn{{position:absolute;left:60px;top:292px;width:880px;opacity:0;background:#fff;border-radius:44px;padding:46px 50px 44px;box-shadow:0 20px 60px rgba(0,0,0,.30)}}
.t{{font-size:68px;font-weight:700;line-height:1.1;letter-spacing:-1.5px}}
.t em,.t2 em{{font-style:normal;color:#1f8a3b}}
.pillg{{display:inline-block;background:#1f8a3b;color:#fff;font-weight:700;font-size:32px;padding:19px 36px;border-radius:40px;margin-top:28px}}
.photo{{padding:0;height:480px;overflow:hidden;background:#123f1f}}
.photo img{{position:absolute;left:0;top:0;width:100%;height:100%;object-fit:cover;object-position:50% 58%}}
.photo .shade{{position:absolute;left:0;top:0;width:100%;height:100%;background:linear-gradient(180deg,rgba(0,0,0,.05) 35%,rgba(0,0,0,.72) 100%)}}
.photo .badge{{position:absolute;left:28px;top:26px;background:#fff;color:#123f1f;font-weight:700;font-size:25px;padding:11px 24px;border-radius:30px}}
.photo .pt{{position:absolute;left:36px;bottom:100px;color:#fff;font-size:62px;font-weight:700;letter-spacing:-1px;text-shadow:0 2px 12px rgba(0,0,0,.5)}}
.photo .ps{{position:absolute;left:38px;bottom:54px;color:#d9f2de;font-size:30px;font-weight:500}}
.photo .cr{{position:absolute;left:36px;bottom:16px;color:rgba(255,255,255,.88);font-size:18px}}
.sc{{display:flex;align-items:center;gap:30px;padding:36px 42px}}
.sc .ic{{width:104px;height:104px;border-radius:28px;background:#e2f3e6;display:flex;align-items:center;justify-content:center;font-size:56px;flex:none}}
.ct{{font-size:52px;font-weight:700;line-height:1.08;letter-spacing:-1px}}
.cd{{font-size:30px;color:#456;margin-top:8px;line-height:1.25}}
.dk{{background:#123f1f;color:#fff;padding:44px 50px 46px}}
.dk .dl{{font-size:24px;font-weight:700;letter-spacing:3.2px;color:#cfe6d4;text-transform:uppercase}}
.dk .db{{position:absolute;right:38px;top:32px;background:#fff;color:#123f1f;font-weight:700;font-size:24px;padding:10px 22px;border-radius:28px}}
.dk .big{{font-size:130px;font-weight:700;letter-spacing:-3px;line-height:1.05;margin-top:30px}}
.dk .big small{{font-size:54px;font-weight:500;letter-spacing:0;margin-left:14px}}
.dk .ds{{font-size:40px;font-weight:500;color:#e8f4ea;margin-top:6px}}
.dbl{{background:transparent;box-shadow:none;padding:0}}
.chipr{{background:#fff;border-radius:36px;padding:30px 38px;font-size:44px;font-weight:700;display:flex;align-items:center;gap:26px;margin-bottom:22px;box-shadow:0 14px 44px rgba(0,0,0,.28);letter-spacing:-.5px}}
.chipr.warn{{background:#DF502E;color:#fff}}
.chipr .ei{{font-size:54px}}
.end{{padding:40px 50px 38px}}
.end .lg{{width:380px;display:block}}
.t2{{font-size:56px;font-weight:700;line-height:1.1;letter-spacing:-1.2px;margin-top:22px}}
.end .pillg{{font-size:28px;padding:17px 32px;margin-top:22px}}
.leg{{font-size:20px;line-height:1.35;color:#456;margin-top:22px}}
#bott{{left:60px;top:836px;width:430px;height:430px;border-radius:50%;overflow:hidden;border:10px solid #fff;box-shadow:0 18px 54px rgba(0,0,0,.45);opacity:0}}
#bott img{{width:100%;height:100%;object-fit:cover;display:block;transform-origin:50% 50%}}
.chipb{{position:absolute;left:520px;width:420px;background:#fff;border-radius:30px;padding:20px 26px;display:flex;align-items:center;gap:20px;box-shadow:0 12px 36px rgba(0,0,0,.30);opacity:0}}
.ei2{{width:64px;height:64px;border-radius:18px;background:#e2f3e6;display:flex;align-items:center;justify-content:center;font-size:36px;flex:none}}
.cbt{{font-size:34px;font-weight:700;line-height:1.1;letter-spacing:-.5px}}
.cbs{{font-size:21px;color:#456;margin-top:3px}}
.sub{{position:absolute;left:60px;top:1312px;width:900px;height:236px;display:flex;align-items:center;justify-content:center;text-align:center;opacity:0}}
.sb{{font-size:58px;font-weight:700;line-height:1.5;color:#fff;background:rgba(8,34,16,.66);padding:6px 26px;border-radius:26px;-webkit-box-decoration-break:clone;box-decoration-break:clone;text-shadow:0 2px 8px rgba(0,0,0,.45);letter-spacing:-.8px}}
.sb em{{font-style:normal;color:#ffc062}}
#cred{{left:60px;top:1570px;font-size:19px;color:rgba(255,255,255,.82);text-shadow:0 1px 6px rgba(0,0,0,.8)}}
{css_mano}
</style></head><body>
{bg_html}
<div id="shade"></div>
<div id="name" class="abs"><div class="n">{esc(sp.get("nome","Prodotto"))}</div><div class="g"><i></i>{esc(sp['tag'])}</div></div>
<div id="logo" class="abs"><img src="{LOGO.as_uri()}"></div>
{banners}
{bott_html}
{chips}
{subs}
<div id="cred" class="abs">{esc(sp['sfondo']['credito'])}</div>
<script>
const D={data};
const $=id=>document.getElementById(id);
const cl=(x,a=0,b=1)=>Math.max(a,Math.min(b,x));
const eo=x=>1-Math.pow(1-x,3);
const ob=x=>{{const c1=1.70158,c3=c1+1;return 1+c3*Math.pow(x-1,3)+c1*Math.pow(x-1,2)}};
function ap(el,t,tin,tout,dy,din,dout){{
  din=din||.45; dout=dout||.28;
  const pi=cl((t-tin)/din), po=cl((t-tout)/dout);
  el.style.opacity=(eo(pi)*(1-po)).toFixed(3);
  const y=(1-ob(pi))*dy - eo(po)*28;
  el.style.transform='translateY('+y.toFixed(1)+'px) scale('+(0.965+0.035*eo(pi)).toFixed(4)+')';
}}
function setPlate(u){{const im=$('bgi');im.src=u;return im.decode().then(()=>1).catch(()=>0);}}
function render(t){{
  if(!D.mano){{const z=1.03+0.11*(t/D.dur);
  $('bgi').style.transform='scale('+z.toFixed(4)+') translateX('+(-14*(t/D.dur)).toFixed(1)+'px)';}}
  D.tl.forEach((p,i)=>ap($('b'+i),t,p[0],p[1],-46));
  D.chip.forEach((p,i)=>ap($('cb'+i),t,p[0],p[1],30,.4,.25));
  if(!D.mano){{ // flacone nel cerchio
  const pb=cl((t-.35)/.6);
  $('bott').style.opacity=eo(pb).toFixed(3);
  $('bott').style.transform='translateY('+(((1-ob(pb))*60)+Math.sin(t*1.3)*5).toFixed(1)+'px) scale('+(0.9+0.1*eo(pb)).toFixed(4)+')';
  $('botti').style.transform='scale('+(1.0+0.05*Math.sin(t*0.5)+0.0).toFixed(4)+')';}}
  // sottotitoli
  D.sub.forEach(s=>{{
    const el=$(s[0]);
    const pi=cl((t-s[1])/.1), po=cl((t-s[2])/s[3]);
    const o=eo(pi)*(1-po);
    el.style.opacity=o.toFixed(3);
    el.style.transform='translateY('+((1-eo(pi))*16).toFixed(1)+'px)';
  }});
}}
</script></body></html>"""


def cv2_imwrite(path, rgb):
    import cv2
    cv2.imwrite(path, rgb[..., ::-1], [cv2.IMWRITE_JPEG_QUALITY, 94])


def prepara_soggetto(sp, tmp, dur):
    """Estrae i fotogrammi del video girato sul banco e prepara i soggetti (mano+flacone) ridotti. Ritorna il dict per render_range."""
    import glob
    sg = sp["soggetto"]; src = tmp / "src"; spr = tmp / "sprites"
    masks = REPO / sg["maschere"]
    n = len(glob.glob(str(masks / "m_*.png")))
    if not (src / "f_0001.jpg").exists():
        src.mkdir(exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", sg["video"], "-vf", "fps=30,scale=1080:1920:flags=lanczos", "-q:v", "2",
                        str(src / "f_%04d.jpg")], check=True)
    spr.mkdir(exist_ok=True)
    sys.path.insert(0, str(KIT)); import plate_mano as P
    with Pool(2) as pool: pool.map(P.make_sprite, [(i, str(src), str(masks), str(spr), sg.get("scala", 0.88)) for i in range(1, n + 1)])
    return {"bg": str(REPO / sp["sfondo"]["file"]), "sprites": str(spr), "plates": str(tmp / "plates"), "n": n, "dur": dur,
            "dark": sg.get("buio", 0.62)}


def render_range(args):
    htmlp, frames_dir, idx_list, fps, prefix = args[:5]
    mano = args[5] if len(args) > 5 else None     # dict con i percorsi del soggetto, oppure None
    from playwright.sync_api import sync_playwright
    if mano:
        sys.path.insert(0, str(KIT)); import plate_mano as P
        bg = P.load_bg(mano["bg"], dark=mano.get("dark", 0.62)); (frames_dir_p := Path(mano["plates"])).mkdir(exist_ok=True)
    with sync_playwright() as pw:
        br = pw.chromium.launch()
        pg = br.new_page(viewport={"width": W, "height": H})
        pg.goto(Path(htmlp).as_uri()); pg.wait_for_load_state("load"); pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(700)
        for i in idx_list:
            if mano:
                src = P.pingpong(i, mano["n"])
                rgb, al = P.load_sprite(mano["sprites"], src)
                plate = P.compose(P.bg_window(bg, i / fps, mano["dur"]), rgb, al)
                pf = f"{mano['plates']}/p_{prefix}{i:05d}.jpg"
                cv2_imwrite(pf, plate)
                pg.evaluate("u=>setPlate(u)", Path(pf).as_uri())
            pg.evaluate(f"render({i / fps})")
            pg.screenshot(path=f"{frames_dir}/{prefix}{i:05d}.jpg", type="jpeg", quality=92)
        br.close()


def main():
    spec = Path(sys.argv[1]); sp = json.loads(spec.read_text())
    fps = 30
    if "--fps" in sys.argv: fps = int(sys.argv[sys.argv.index("--fps") + 1])
    tmp = Path("/tmp/agr_" + sp["id"]); tmp.mkdir(parents=True, exist_ok=True)
    if not (tmp / "tempi.json").exists() or "--voce" in sys.argv:
        subprocess.run([sys.executable, str(KIT / "voce_tts.py"), str(spec)], check=True)
    tm = json.loads((tmp / "tempi.json").read_text())
    dur = round(tm["durata_audio"] + 0.5, 2)
    pag = build_html(sp, tm, dur); s4kit.controlla_logo(pag)
    hp = tmp / "p.html"; hp.write_text(pag)
    mano = prepara_soggetto(sp, tmp, dur) if "soggetto" in sp else None
    if "--solo" in sys.argv:
        ts = [float(x) for x in sys.argv[sys.argv.index("--solo") + 1].split(",")]
        for t in ts:
            render_range((hp, tmp, [int(round(t * fps))], fps, "s_", mano))
        print("ok", [f"s_{int(round(t * fps)):05d}.jpg" for t in ts]); return
    fdir = tmp / "frames"; shutil.rmtree(fdir, ignore_errors=True); fdir.mkdir()
    n = int(dur * fps)
    idx = list(range(n))
    parts = [idx[k::3] for k in range(3)]
    with Pool(3) as pool: pool.map(render_range, [(hp, fdir, pt, fps, "f_", mano) for pt in parts])
    out = REPO / "reel_tiktok" / f"{sp['id']}_tiktok.mp4"
    tmpout = tmp / "out.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", str(fps), "-i", f"{fdir}/f_%05d.jpg", "-i", str(tmp / "voce.wav"),
                    "-af", "loudnorm=I=-16:TP=-1.5:LRA=9,aresample=44100", "-ac", "2",
                    "-t", str(dur), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(tmpout)], check=True)
    shutil.copy(tmpout, out)
    if sp.get("didascalia"):
        (REPO / "kit" / "agronomo" / f"{sp['id']}_didascalia.txt").write_text(sp["didascalia"])
    print("video:", out, dur, "s")


if __name__ == "__main__":
    main()
