#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Font emoji RIDOTTO di sistema: overlay/usr/share/fonts/nexussec/NotoColorEmoji-NexusSec.ttf

La live ha solo DejaVu: senza un font emoji i simboli (bandiere, globo della
lingua, cartelle, lente, scudo, marcatori delle mappe di HORUS...) restano
VUOTI. Qui si raccolgono i simboli usati davvero in TUTTO l'overlay (anche
come &#NNN; / \\uXXXX / \\U000XXXXX) + tutte le bandiere (HORUS le calcola al
volo dal codice paese) e si ricava da Noto Color Emoji (OFL 1.1) un font con
solo quelli. Le bitmap originali (136 px) scendono a 40 ppem e a palette: a
schermo le icone sono di 13-20 px, e il font passa da ~10 MB a ~330 KB (conta:
l'apkovl della ISO aarch64 ha uno spazio FISSO di ~12,8 MB).

Il nome di famiglia resta "Noto Color Emoji": fontconfig lo usa da solo come
ripiego per le emoji in HORUS (WebKit), nel browser e nelle app GTK.

    python3 build/make-emoji-font.py              # rigenera il font
    python3 build/make-emoji-font.py --controlla  # esce 1 se un simbolo usato non
                                                  # ha glifo ne' qui ne' in DejaVu

Da rilanciare quando si aggiunge un'emoji nuova. Servono fontTools
(pyftsubset), Pillow e il font sorgente (NOTO=/percorso per un altro).
"""
import glob
import io
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

RADICE = Path(__file__).resolve().parent.parent
OVERLAY = RADICE / "overlay"
USCITA = OVERLAY / "usr/share/fonts/nexussec/NotoColorEmoji-NexusSec.ttf"
NOTO = os.environ.get("NOTO", "/usr/share/fonts/truetype/noto/NotoColorEmoji.ttf")
DEJAVU = sorted(glob.glob("/usr/share/fonts/truetype/dejavu/DejaVuSans*.ttf"))
PPEM = 40
SALTA = {".png", ".ttf", ".gz", ".apk", ".wav", ".ogg", ".jpg", ".svg", ".pyc", ".bin", ".xbm"}
BANDIERE = list(range(0x1F1E6, 0x1F200))          # indicatori regionali A-Z


def simboli():
    cps = set()
    for p in OVERLAY.rglob("*"):
        if (not p.is_file() or p.is_symlink() or p.suffix in SALTA
                or "/vendor/" in str(p) or p.stat().st_size > 3_000_000):
            continue
        try:
            t = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        t += "".join(chr(int(m)) for m in re.findall(r"&#(\d+);", t))
        t += "".join(chr(int(m, 16)) for m in re.findall(r"&#x([0-9a-fA-F]+);", t))
        t += "".join(chr(int(m, 16)) for m in re.findall(r"\\u\{?([0-9a-fA-F]{4,5})\}?", t))
        t += "".join(chr(int(m, 16)) for m in re.findall(r"\\U000([0-9a-fA-F]{5})", t))
        # dalle frecce in su, esclusi i disegni di riquadri (li ha DejaVu)
        cps |= {ord(c) for c in t if 0x2190 <= ord(c) < 0x110000
                and not 0x2500 <= ord(c) < 0x2580}
    return sorted(cps)


def riduci(src, dst):
    """Bitmap CBDT da 109 a PPEM ppem, PNG a palette. Le metriche in unita'
    del font (hmtx/vmtx) non cambiano: la misura a schermo resta uguale."""
    from fontTools.ttLib import TTFont
    from PIL import Image
    f = TTFont(src)
    r = PPEM / 109
    bs = f["CBLC"].strikes[0].bitmapSizeTable
    bs.ppemX = bs.ppemY = PPEM
    for lm in (bs.hori, bs.vert):
        for a in ("ascender", "descender", "widthMax", "maxBeforeBL", "minAfterBL"):
            setattr(lm, a, round(getattr(lm, a) * r))
    for g in f["CBDT"].strikeData[0].values():
        m = g.metrics
        im = Image.open(io.BytesIO(g.imageData)).convert("RGBA")
        w, h = max(1, round(m.width * r)), max(1, round(m.height * r))
        im = im.resize((w, h), Image.LANCZOS).quantize(128, method=Image.Quantize.FASTOCTREE)
        b = io.BytesIO()
        im.save(b, "PNG", optimize=True)
        g.imageData = b.getvalue()
        m.width, m.height = w, h
        m.BearingX, m.BearingY, m.Advance = (round(m.BearingX * r), round(m.BearingY * r),
                                             round(m.Advance * r))
    f.save(dst)


def main():
    from fontTools.ttLib import TTFont
    cps = simboli()
    if "--controlla" not in sys.argv:
        USCITA.parent.mkdir(parents=True, exist_ok=True)
        uni = ",".join("U+%04X" % c for c in sorted(set(cps + BANDIERE + [0xFE0F, 0x200D])))
        with tempfile.TemporaryDirectory() as tmp:
            sub = os.path.join(tmp, "sub.ttf")
            subprocess.run(["pyftsubset", NOTO, "--unicodes=" + uni, "--layout-features=*",
                            "--output-file=" + sub], check=True)
            riduci(sub, str(USCITA))
        print("scritto %s (%d KB)" % (USCITA.relative_to(RADICE), USCITA.stat().st_size // 1024))
    coperti = set(TTFont(str(USCITA)).getBestCmap())
    for f in DEJAVU:
        coperti |= set(TTFont(f).getBestCmap())
    manca = [c for c in cps if c not in coperti]
    if manca:
        print("SENZA GLIFO (restano vuoti nella live): " +
              " ".join("%s U+%04X" % (chr(c), c) for c in manca))
        sys.exit(1)
    print("%d simboli usati: tutti disegnabili (font emoji o DejaVu)" % len(cps))


if __name__ == "__main__":
    main()
