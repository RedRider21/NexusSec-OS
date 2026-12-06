#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Ricomprime SENZA PERDITA i PNG di una cartella (default: overlay/).

Salva di nuovo ogni PNG con la compressione massima di Pillow e lo sostituisce
SOLO se e' piu' piccolo E identico pixel per pixel (stessa modalita', misura e
byte dei pixel; trasparenza e palette comprese). Serve a far entrare l'apkovl
nello spazio fisso della ISO aarch64 (~12,8 MB) senza togliere nulla.

    python3 build/ottimizza-png.py [CARTELLA] [--prova]
"""
import io
import os
import sys
from pathlib import Path

from PIL import Image


def ottimizza(p, prova=False):
    prima = p.stat().st_size
    with Image.open(p) as a:
        a.load()
        info = {k: v for k, v in a.info.items() if k in ("transparency", "dpi", "gamma")}
        buf = io.BytesIO()
        a.save(buf, "PNG", optimize=True, **info)
    if buf.tell() >= prima:
        return 0
    with Image.open(io.BytesIO(buf.getvalue())) as b:
        b.load()
        with Image.open(p) as a:
            a.load()
            uguale = (a.mode == b.mode and a.size == b.size and a.tobytes() == b.tobytes()
                      and a.getpalette() == b.getpalette()
                      and a.info.get("transparency") == b.info.get("transparency"))
    if not uguale:
        return 0
    if not prova:
        mt = p.stat()
        p.write_bytes(buf.getvalue())
        os.utime(p, (mt.st_atime, mt.st_mtime))
    return prima - buf.tell()


def main():
    arg = [a for a in sys.argv[1:] if not a.startswith("--")]
    base = Path(arg[0] if arg else Path(__file__).resolve().parent.parent / "overlay")
    prova = "--prova" in sys.argv
    tot = n = 0
    for p in sorted(base.rglob("*.png")):
        if p.is_symlink():
            continue
        try:
            r = ottimizza(p, prova)
        except Exception as e:                 # noqa: BLE001 - un PNG strano non ferma gli altri
            print("saltato %s: %s" % (p, e))
            continue
        if r:
            tot += r
            n += 1
    print("%s%d PNG ricompressi, %.0f KB in meno (senza perdita)" % ("[prova] " if prova else "", n, tot / 1024))


if __name__ == "__main__":
    main()
