#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""initramfs-moduli.py - cambia i moduli del kernel DENTRO un initramfs
(cpio newc compresso gzip) senza estrarlo, 2026-12-09.

Da utente non si possono ricreare i nodi di device dell'initramfs (dev/console
& co.): per questo l'archivio NON si scompatta. Si legge voce per voce, si
scartano quelle sotto lib/modules/<vecchia versione>/ e si aggiungono i file di
una cartella preparata (lib/modules/<nuova versione>/...). Tutto il resto
(init, busybox, nodi, firmware) resta identico byte per byte.

Uso: initramfs-moduli.py VECCHIO.gz NUOVO.gz CARTELLA_MODULI VERSIONE_VECCHIA
     CARTELLA_MODULI = cartella che contiene lib/modules/<nuova versione>/
     (nell'initramfs vanno dove stavano i vecchi: lib/ o usr/lib/modules)
     --elenco VECCHIO.gz   stampa i moduli (.ko) dell'initramfs, uno per riga
"""
import gzip
import os
import sys

MAGIC = b"070701"


def leggi(dati):
    """Voci (nome, intestazione_campi, contenuto) di un cpio newc."""
    pos, out = 0, []
    while True:
        h = dati[pos:pos + 110]
        if len(h) < 110 or h[:6] != MAGIC:
            raise SystemExit("cpio newc non valido alla posizione %d" % pos)
        campi = [int(h[6 + 8 * i:14 + 8 * i], 16) for i in range(13)]
        nlen, size = campi[11], campi[6]
        nome = dati[pos + 110:pos + 110 + nlen - 1].decode("utf-8", "replace")
        pos = (pos + 110 + nlen + 3) & ~3
        cont = dati[pos:pos + size]
        pos = (pos + size + 3) & ~3
        if nome == "TRAILER!!!":
            return out, pos
        out.append((nome, campi, cont))


def scrivi(voci):
    parti, ino = [], 1
    for nome, campi, cont in voci + [("TRAILER!!!", [0] * 13, b"")]:
        campi = list(campi)
        campi[0] = ino if nome != "TRAILER!!!" else 0
        ino += 1
        campi[6] = len(cont)
        nb = nome.encode() + b"\0"
        campi[11] = len(nb)
        h = MAGIC + b"".join(b"%08X" % c for c in campi)
        rec = h + nb
        rec += b"\0" * ((4 - len(rec) % 4) % 4)
        rec += cont + b"\0" * ((4 - len(cont) % 4) % 4)
        parti.append(rec)
    return b"".join(parti)


def voce(nome, modo, cont=b"", mtime=0):
    # ino, mode, uid, gid, nlink, mtime, size, devmaj, devmin, rdevmaj, rdevmin, namesize, check
    return (nome, [0, modo, 0, 0, 2 if modo & 0o040000 else 1, mtime, 0, 0, 0, 0, 0, 0, 0], cont)


def main():
    if len(sys.argv) == 3 and sys.argv[1] == "--elenco":
        voci, _ = leggi(gzip.decompress(open(sys.argv[2], "rb").read()))
        for n, _c, _d in voci:
            i = n.find("lib/modules/")
            if i in (0, 4) and n.endswith(".ko"):
                print(n[i:].split("/", 3)[3])
        return
    if len(sys.argv) != 5:
        raise SystemExit(__doc__)
    vecchio, nuovo, cartella, kold = sys.argv[1:]
    dati = gzip.decompress(open(vecchio, "rb").read())
    voci, fine = leggi(dati)
    if dati[fine:].strip(b"\0"):
        raise SystemExit("l'initramfs contiene piu' archivi concatenati: non previsto")
    # i moduli possono stare in lib/modules o (usr unificato) usr/lib/modules
    nomi = {v[0] for v in voci}
    base = "usr/lib/modules" if "usr/lib/modules/" + kold in nomi else "lib/modules"
    pref = "%s/%s" % (base, kold)
    if pref not in nomi:
        raise SystemExit("versione %s non trovata nell'initramfs" % kold)
    tenute = [v for v in voci if v[0] != pref and not v[0].startswith(pref + "/")]
    tolte = len(voci) - len(tenute)
    aggiunte = []
    sorg = os.path.join(cartella, "lib", "modules")
    for radice, dirs, files in os.walk(sorg):
        dirs.sort()
        r = os.path.relpath(radice, sorg)
        rel = base if r == "." else base + "/" + r
        aggiunte.append(voce(rel, 0o040755))
        for f in sorted(files):
            aggiunte.append(voce(rel + "/" + f, 0o100644,
                                 open(os.path.join(radice, f), "rb").read()))
    if not any(n.endswith(".ko") for n, _c, _d in aggiunte):
        raise SystemExit("nessun modulo nella cartella %s" % cartella)
    gia = {v[0] for v in tenute}
    aggiunte = [v for v in aggiunte if v[0] not in gia]    # lib/ e lib/modules/ ci sono gia'
    with open(nuovo, "wb") as f:
        f.write(gzip.compress(scrivi(tenute + aggiunte), 9, mtime=0))
    print("initramfs: tolte %d voci di %s, aggiunte %d" % (tolte, pref, len(aggiunte)))


if __name__ == "__main__":
    main()
