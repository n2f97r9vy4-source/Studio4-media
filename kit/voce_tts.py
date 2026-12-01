#!/usr/bin/env python3
"""Voce narrante italiana + tempi delle parole per i sottotitoli.
Due motori (spec["voce"]["motore"]):
  - "edge"   (predefinito se indicato): voci neurali Microsoft it-IT (DiegoNeural, GiuseppeMultilingualNeural, ...)
             via edge-tts; molto più naturali, accenti italiani corretti. Servizio online NON ufficiale
             (Edge "Leggi ad alta voce"): termini d'uso poco chiari per uso commerciale, vedi bacheca.
             Richiede: pip install --break-system-packages edge-tts
  - "kokoro" (open source Apache-2.0, locale, offline): più meccanico, accenti da controllare a mano.
Uso: python3 kit/voce_tts.py kit/agronomo/<id>.json
Scrive /tmp/agr_<id>/voce.wav e /tmp/agr_<id>/tempi.json.

Requisiti (una volta): pip install --break-system-packages kokoro-onnx soundfile faster-whisper
Modelli (si scaricano da soli in /tmp/tts da Hugging Face, fastrtc/kokoro-onnx; il riconoscimento
vocale 'small' di faster-whisper serve solo a leggere i tempi delle parole della voce sintetica).
Nel testo parlato i numeri si scrivono in lettere (cento, ottocentosettantacinque) e i nomi difficili
con l'accento (Milbenòk); i sottotitoli usano il secondo elemento di ogni chunk."""
import sys, json, re, subprocess, difflib, unicodedata, time, os
from pathlib import Path
import numpy as np
import soundfile as sf

MODELDIR = Path("/tmp/tts")
HF = "https://huggingface.co/fastrtc/kokoro-onnx/resolve/main/"
SR = 24000
GAP = 0.34       # pausa tra le frasi (s)
LEAD = 0.25      # silenzio iniziale (s)


def ensure_models():
    MODELDIR.mkdir(parents=True, exist_ok=True)
    for f in ("kokoro-v1.0.onnx", "voices-v1.0.bin"):
        p = MODELDIR / f
        if not p.exists() or p.stat().st_size < 1_000_000:
            subprocess.run(["curl", "-sL", "-m", "900", "-o", str(p), HF + f], check=True)


def edge_say(testo, nome, rate):
    """Sintetizza una frase con una voce neurale Microsoft (edge-tts) -> array float32 a 24 kHz."""
    import asyncio, ssl, tempfile
    import edge_tts, edge_tts.communicate as ec
    ca = os.environ.get("SSL_CERT_FILE") or "/root/.ccr/ca-bundle.crt"
    if os.path.exists(ca):   # il proxy della sessione ri-firma il TLS: si usa il suo CA (la verifica resta attiva)
        ec.SSL_CTX = ssl.create_default_context(cafile=ca)
    with tempfile.TemporaryDirectory() as td:
        mp3 = os.path.join(td, "x.mp3")
        err = None
        for tent in range(5):
            try:
                asyncio.run(edge_tts.Communicate(testo, nome, rate=rate).save(mp3))
                if os.path.getsize(mp3) > 2000:
                    break
            except Exception as e:
                err = e
            time.sleep(2 * (tent + 1))
        else:
            raise RuntimeError("edge-tts non risponde: %r" % (err,))
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", mp3, "-ar", str(SR), "-ac", "1", "-f", "f32le", "-"],
                             check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype="<f4").copy()


def trim(a, thr=0.012, keep=0.06):
    idx = np.where(np.abs(a) > thr)[0]
    if len(idx) == 0:
        return a
    s = max(0, idx[0] - int(keep * SR)); e = min(len(a), idx[-1] + int(keep * SR))
    return a[s:e]


def norm(w):
    w = unicodedata.normalize("NFD", w.lower())
    w = "".join(c for c in w if c.isalnum())
    return w


def tokens(text):
    return re.findall(r"[\w']+", text, flags=re.U)


def asr_words(path):
    from scipy.signal import resample_poly
    from faster_whisper import WhisperModel
    a, sr = sf.read(path, dtype="float32")
    if a.ndim > 1: a = a.mean(1)
    if sr != 16000: a = resample_poly(a, 16000, sr).astype("float32")
    m = WhisperModel("small", device="cpu", compute_type="int8")
    segs, _ = m.transcribe(a, language="it", word_timestamps=True, beam_size=5, condition_on_previous_text=False)
    out = []
    for s in segs:
        for w in s.words:
            out.append((w.word.strip(), float(w.start), float(w.end)))
    return out


def align(my_tokens, asr, t_lo, t_hi):
    """Tempo (inizio, fine) di ogni parola parlata, agganciando le parole uguali e interpolando le altre."""
    a = [norm(t) for t in my_tokens]
    b = [norm(w[0]) for w in asr]
    sm = difflib.SequenceMatcher(None, a, b, autojunk=False)
    start = [None] * len(a); end = [None] * len(a)
    for i, j, n in sm.get_matching_blocks():
        for k in range(n):
            start[i + k] = asr[j + k][1]; end[i + k] = asr[j + k][2]
    # interpolazione dei buchi
    i = 0
    while i < len(a):
        if start[i] is not None:
            i += 1; continue
        j = i
        while j < len(a) and start[j] is None: j += 1
        t0 = end[i - 1] if i > 0 else t_lo
        t1 = start[j] if j < len(a) else t_hi
        if t1 < t0: t1 = t0 + 0.2 * (j - i)
        lens = [max(1, len(a[k])) for k in range(i, j)]
        tot = sum(lens); acc = t0
        for k, L in zip(range(i, j), lens):
            d = (t1 - t0) * L / tot
            start[k] = acc; end[k] = acc + d; acc += d
        i = j
    return start, end


def main():
    spec = json.loads(Path(sys.argv[1]).read_text())
    out = Path("/tmp/agr_" + spec["id"]); out.mkdir(parents=True, exist_ok=True)
    voce = spec.get("voce", {})
    motore = voce.get("motore", "kokoro")
    if motore == "edge":
        nome, rate = voce.get("nome", "it-IT-DiegoNeural"), voce.get("rate", "+0%")
    else:
        ensure_models()
        from kokoro_onnx import Kokoro
        k = Kokoro(str(MODELDIR / "kokoro-v1.0.onnx"), str(MODELDIR / "voices-v1.0.bin"))
        nome, vel = voce.get("nome", "im_nicola"), voce.get("velocita", 1.0)

    audio = [np.zeros(int(LEAD * SR), dtype="float32")]
    t = LEAD
    frasi = []
    for fr in spec["frasi"]:
        testo = " ".join(c[0] for c in fr["chunks"])
        if motore == "edge":
            s = edge_say(testo, nome, rate)
        else:
            s, sr = k.create(testo, voice=nome, speed=vel, lang="it")
            assert sr == SR
        s = trim(np.asarray(s, dtype="float32"))
        frasi.append({"id": fr["id"], "t0": t, "t1": t + len(s) / SR})
        audio.append(s); t += len(s) / SR
        audio.append(np.zeros(int(GAP * SR), dtype="float32")); t += GAP
    audio.append(np.zeros(int(0.6 * SR), dtype="float32"))
    wav = np.concatenate(audio)
    wav = wav / max(1e-9, np.abs(wav).max()) * 0.89
    sf.write(out / "voce.wav", wav, SR)

    asr = asr_words(str(out / "voce.wav"))
    mytok, owner = [], []
    for fi, fr in enumerate(spec["frasi"]):
        for ci, c in enumerate(fr["chunks"]):
            for w in tokens(c[0]):
                mytok.append(w); owner.append((fi, ci))
    st, en = align(mytok, asr, 0.0, len(wav) / SR)
    for fi, fr in enumerate(spec["frasi"]):
        frasi[fi]["chunks"] = []
        for ci, c in enumerate(fr["chunks"]):
            ks = [k_ for k_, o in enumerate(owner) if o == (fi, ci)]
            frasi[fi]["chunks"].append({"t0": round(min(st[k_] for k_ in ks), 3), "t1": round(max(en[k_] for k_ in ks), 3), "sub": c[1]})
        # i chunk restano dentro la frase
        for ch in frasi[fi]["chunks"]:
            ch["t0"] = max(ch["t0"], frasi[fi]["t0"]); ch["t1"] = min(max(ch["t1"], ch["t0"] + 0.2), frasi[fi]["t1"] + 0.1)
    tot = len(wav) / SR
    (out / "tempi.json").write_text(json.dumps({"durata_audio": round(tot, 3), "frasi": frasi, "asr": [(w, round(a, 2), round(b, 2)) for w, a, b in asr]}, ensure_ascii=False, indent=1))
    print("audio", round(tot, 2), "s")
    for f in frasi:
        print(f["id"], round(f["t0"], 2), "-", round(f["t1"], 2), [(c["t0"], c["t1"]) for c in f["chunks"]])
    print("ASR:", " ".join(w for w, _, _ in asr))


if __name__ == "__main__":
    main()
