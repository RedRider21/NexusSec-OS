#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""make-logo-truecolor.py - logo del terminale (nxs-fetch) a colori pieni.

2026-11-29, approvato dall'utente ("logo bellissimo stavolta"): l'emblema VERO
(branding/png/emblema-trasparente.png: esagono esterno, esagono interno, N)
reso a "mezzi blocchi" (▀/▄) con colore truecolor per ogni mezza cella: la
parte alta del carattere e' un pixel, quella bassa un altro. Luminosita' presa
dall'emblema, tinta = accent del profilo, bordi sfumati verso lo sfondo del
terminale (#050a14). Un file per profilo: logo-<profilo>.ans.

Ogni riga e' larga ESATTAMENTE W colonne visibili (le celle vuote sono spazi),
cosi' nxs-fetch affianca le info senza calcolare larghezze. Sulla console
testuale (TERM=linux, niente truecolor) nxs-fetch usa ancora logo-emblem.txt.

Uso:  python3 build/make-logo-truecolor.py
"""
import json
import os

from PIL import Image

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
EMBLEMA = os.path.join(ROOT, "branding", "png", "emblema-trasparente.png")
SHARE = os.path.join(ROOT, "overlay", "usr", "local", "share", "nexussec")
W = 30                      # colonne del logo
BG = (5, 10, 20)            # sfondo dei terminali NexusSec (#050a14)


def colore(p, acc):
    r, g, b, a = p
    if a < 20:
        return None
    lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255
    lum = 0.3 + 0.7 * min(1.0, lum * 1.25)
    k = a / 255
    return tuple(int(BG[i] * (1 - k) + acc[i] * lum * k) for i in range(3))


def logo(acc):
    em = Image.open(EMBLEMA).convert("RGBA")
    bb = em.getchannel("A").point(lambda a: 255 if a > 40 else 0).getbbox()
    em = em.crop(bb)
    h = int(round(W * em.size[1] / em.size[0] / 2)) * 2
    px = em.resize((W, h), Image.LANCZOS).load()
    righe = []
    for y in range(0, h, 2):
        out = []
        for x in range(W):
            alto, basso = colore(px[x, y], acc), colore(px[x, y + 1], acc)
            if alto and basso:
                out.append("\033[38;2;%d;%d;%dm\033[48;2;%d;%d;%dm▀\033[0m" % (alto + basso))
            elif alto:
                out.append("\033[38;2;%d;%d;%dm▀\033[0m" % alto)
            elif basso:
                out.append("\033[38;2;%d;%d;%dm▄\033[0m" % basso)
            else:
                out.append(" ")
        righe.append("".join(out))
    return righe


def main():
    prof = json.load(open(os.path.join(SHARE, "profiles.json")))["profiles"]
    for nome, p in prof.items():
        hx = p.get("accent", "#00e5ff").lstrip("#")
        acc = tuple(int(hx[i:i + 2], 16) for i in (0, 2, 4))
        righe = logo(acc)
        with open(os.path.join(SHARE, "logo-%s.ans" % nome), "w", encoding="utf-8") as f:
            f.write("\n".join(righe) + "\n")
        print("logo-%s.ans: %d righe x %d colonne" % (nome, len(righe), W))


if __name__ == "__main__":
    main()
