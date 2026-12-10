#!/usr/bin/env python3
"""STUDIO 4 MEDIA — foto libere di insetti e malattie per le infografiche (kit/infografica.py).

Legge kit/infografiche/foto/manifesto.json, scarica gli originali dall'archivio aperto di iNaturalist
(https://inaturalist-open-data.s3.amazonaws.com/photos/<id>/original.<ext>), li ritaglia e scrive:
  kit/infografiche/foto/<file>.jpg      la foto ritagliata che entra nel riquadro
  kit/infografiche/foto/crediti.json    autore, licenza e fonte di ogni file (lo legge kit/infografica.py)
  kit/infografiche/foto/CREDITI.md      la stessa cosa da leggere

Uso:  python3 kit/infografica_foto.py [nome_file ...]      senza nomi rifà tutte le foto del manifesto

Regole:
  - solo foto con licenza CC0 o CC BY (mai NC, SA, ND): la licenza si legge nei metadati ufficiali di iNaturalist
    (inaturalist-open-data, photos.csv.gz) o nella scheda GBIF dell'osservazione, e si scrive nel manifesto con la data del controllo;
  - "ritaglio" è [x0, y0, x1, y1] in frazioni dell'originale; "copri" toglie una scala graduata o una scritta copiando
    sopra un pezzo di sfondo vicino ([x0, y0, x1, y1] da coprire, "da" = spostamento [dx, dy] del pezzo copiato);
  - nel riquadro la scritta sta in basso: il soggetto va tenuto nel 60% alto del ritaglio.
Gli originali restano in ~/.cache/studio4/inat/ e non vanno nel repository.
"""
import json, subprocess, sys
from pathlib import Path
from PIL import Image, ImageFilter

KIT = Path(__file__).resolve().parent
DIR = KIT / "infografiche" / "foto"
CACHE = Path.home() / ".cache" / "studio4" / "inat"
LICENZE = {"CC0": "CC0 1.0 (pubblico dominio)", "CC BY": "CC BY 4.0"}


def originale(pid, ext):
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / f"{pid}.{ext}"
    if not p.exists() or p.stat().st_size < 2000:
        u = f"https://inaturalist-open-data.s3.amazonaws.com/photos/{pid}/original.{ext}"
        r = subprocess.run(["curl", "-sS", "-f", "-m", "90", "--retry", "3", "-o", str(p), u], capture_output=True, text=True)
        if r.returncode != 0 or not p.exists() or p.stat().st_size < 2000:
            p.unlink(missing_ok=True)
            raise SystemExit(f"non riesco a scaricare {u}: {r.stderr.strip()[:160]}")
    return p


def prepara(v):
    if v["licenza"] not in LICENZE:
        raise SystemExit(f"{v['file']}: licenza '{v['licenza']}' non ammessa (solo CC0 o CC BY)")
    im = Image.open(originale(v["inat"], v["ext"])).convert("RGB"); w, h = im.size
    for c in v.get("copri", []):
        x0, y0, x1, y1 = [int(round(a * b)) for a, b in zip(c["zona"], (w, h, w, h))]
        dx, dy = int(round(c["da"][0] * w)), int(round(c["da"][1] * h))
        pezzo = im.crop((x0 + dx, y0 + dy, x1 + dx, y1 + dy))
        m = Image.new("L", pezzo.size, 0); bordo = max(2, min(pezzo.size) // 6)
        m.paste(255, (bordo, bordo, pezzo.size[0] - bordo, pezzo.size[1] - bordo)); m = m.filter(ImageFilter.GaussianBlur(bordo / 2))
        im.paste(pezzo, (x0, y0), m)
    x0, y0, x1, y1 = v["ritaglio"]
    im = im.crop((int(round(x0 * w)), int(round(y0 * h)), int(round(x1 * w)), int(round(y1 * h))))
    lato = v.get("lato", 420)
    if im.width > lato:
        im = im.resize((lato, max(1, round(im.height * lato / im.width))), Image.LANCZOS)
    im.save(DIR / v["file"], quality=90, optimize=True)
    return im.size


def main():
    man = json.loads((DIR / "manifesto.json").read_text(encoding="utf-8"))
    solo = set(sys.argv[1:])
    nomi = [v["file"] for v in man]
    if len(nomi) != len(set(nomi)):
        raise SystemExit("manifesto: nomi di file ripetuti")
    for v in man:
        if solo and v["file"] not in solo:
            continue
        print(v["file"], prepara(v), v["licenza"], v["autore"])
    cred = {}
    righe = ["# Crediti delle foto di insetti e malattie", "",
             "Foto prese da [iNaturalist](https://www.inaturalist.org), solo con licenza CC0 o CC BY, e ritagliate per i riquadri delle infografiche.",
             "Nelle infografiche gli autori delle foto CC BY sono scritti sotto la tabella e nella didascalia. Elenco generato da `kit/infografica_foto.py`.", "",
             "| File | Soggetto (come identificato su iNaturalist) | Autore | Licenza | Fonte | Modifiche |", "|---|---|---|---|---|---|"]
    for v in man:
        fonte = f"https://www.inaturalist.org/photos/{v['inat']}"
        cred[v["file"]] = {"autore": v["autore"], "licenza": v["licenza"], "fonte": fonte, "soggetto": v["soggetto"], "osservazione": v.get("osservazione", ""),
                           "controllo_licenza": v.get("controllo", "")}
        mod = "ritagliata" + (", tolta la scala graduata" if v.get("copri") else "")
        righe.append(f"| `{v['file']}` | {v['soggetto']} | {v['autore']} | {LICENZE[v['licenza']]} | [foto {v['inat']}]({fonte}) | {mod} |")
    (DIR / "crediti.json").write_text(json.dumps(cred, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (DIR / "CREDITI.md").write_text("\n".join(righe) + "\n", encoding="utf-8")
    print(len(man), "foto nel manifesto; crediti scritti in", DIR / "crediti.json")


if __name__ == "__main__":
    main()
