# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Modalita' testuale di nxs-disks: usata da nxs-install e dal terminale.

Sta qui e non nella GUI perche' nxs-install e' uno script di shell e non puo'
(ne' deve) tirarsi dietro GTK. Stessa logica di model.py, altra vestizione.
"""
from __future__ import annotations

import subprocess
import sys

from nxs_disks import model


def _spazio_libero_sfdisk(disco):
    """Spazio libero via `sfdisk -F` (in settori da 512 byte). Preferito a
    parted: parted NON vede la partizione ISO ibrida che parte dal settore 0
    e segnala come "libero" lo spazio SOPRA la ISO (bug che cancellava la
    distro in nxs-persist, 2026-11-20). None se sfdisk non c'e'/fallisce."""
    try:
        r = subprocess.run(["sfdisk", "-F", disco], capture_output=True, text=True,
                           timeout=15)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode != 0:
        return None
    liberi = []
    for riga in r.stdout.splitlines():
        campi = riga.split()
        if len(campi) >= 3 and campi[0].isdigit() and campi[1].isdigit():
            s, e = int(campi[0]), int(campi[1])
            ini = ((s * 512 + 1048575) // 1048576) * 1048576    # allinea a 1 MiB
            fin = (e + 1) * 512 - 1
            dim = fin - ini + 1
            if dim >= 2 * 1024 ** 3:
                liberi.append((ini, fin, dim))
    return liberi


def _spazio_libero(disco):
    liberi = _spazio_libero_sfdisk(disco)
    if liberi is not None:
        return liberi
    return _spazio_libero_parted(disco)


def _spazio_libero_parted(disco):
    """Blocchi di spazio NON allocato su un disco, via parted.

    Ritorna [(inizio, fine, dimensione)] come stringhe cosi' come le riporta
    parted (con l'unita'), piu' la dimensione in byte per l'ordinamento.
    """
    try:
        r = subprocess.run(["parted", "-s", "-m", disco, "unit", "B", "print", "free"],
                           capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return []
    if r.returncode != 0:
        return []
    liberi = []
    for riga in r.stdout.splitlines():
        campi = riga.strip().rstrip(";").split(":")
        # formato: numero:inizio:fine:dimensione:fs:nome:flag
        if len(campi) >= 5 and campi[4] == "free":
            try:
                ini = int(campi[1].rstrip("B"))
                fin = int(campi[2].rstrip("B"))
                dim = int(campi[3].rstrip("B"))
            except ValueError:
                continue
            # sotto i 2 GiB non ha senso proporlo come destinazione
            if dim >= 2 * 1024 ** 3:
                liberi.append((ini, fin, dim))
    return liberi


def elenco(mostra_liberi=False):
    """Stampa l'elenco leggibile di dischi e partizioni."""
    nodi = model.list_devices()
    if not nodi:
        print("  (nessun disco rilevato)")
        return 1
    for d in nodi:
        if d.type != "disk":
            continue
        # zram = RAM compressa usata come swap, non un disco su cui installare.
        if d.name.startswith("zram"):
            continue
        prot = "  [PROTETTO IN SCRITTURA]" if model.protetto_in_scrittura(d.path) else ""
        print("  %-14s %10s  %s%s" % (d.path, model.human(d.size), d.descrizione, prot))
        for p in model.flatten([d])[1:]:
            mp = ("  ->  %s" % p.mountpoint) if p.mounted else ""
            print("     %-12s %10s  %-10s %-16s%s"
                  % (p.path, model.human(p.size), p.fstype or "(nessuno)",
                     p.label or "", mp))
        if mostra_liberi:
            for ini, _fin, dim in _spazio_libero(d.path):
                print("     %-12s %10s  %s"
                      % ("(libero)", model.human(dim), "spazio non allocato a %s" % model.human(ini)))
    return 0


def elenco_partizioni_installabili():
    """Righe 'percorso<TAB>dimensione<TAB>fs<TAB>etichetta<TAB>montato' delle
    partizioni che possono ospitare un'installazione. Escluse: EFI, swap,
    quelle montate e quelle del supporto da cui stiamo girando."""
    fuori = []
    for n in model.flatten(model.list_devices()):
        if not n.is_partition or n.is_swap:
            continue
        # Senza filesystem non e' una destinazione sensata (es. la "Microsoft
        # reserved partition" da 16 MB: niente fs, troppo piccola per installarci).
        if not n.fstype:
            continue
        # Sotto i 2 GiB e' inutilizzabile come radice (stessa soglia dello spazio
        # libero): non la proponiamo.
        if n.size and n.size < 2 * 1024 ** 3:
            continue
        if n.fstype in ("vfat",) and (n.label or "").upper() in ("SYSTEM", "EFI", "ESP"):
            continue
        if n.mountpoint in ("/", "/boot", "/boot/efi"):
            continue
        # Montata (in uso: formattarla la corromperebbe), persistenza NexusSec
        # (NXSDATA/NXSCRYPT, magari in uso via loop) o sul disco della live:
        # MAI proporla come destinazione da formattare (2026-11-21).
        if n.mounted or model.motivo_sistema(n):
            continue
        fuori.append("%s\t%s\t%s\t%s\t%s"
                     % (n.path, model.human(n.size), n.fstype or "-",
                        n.label or "-", n.mountpoint or "-"))
    return fuori


def spazio_libero_righe(disco):
    """Righe 'inizio<TAB>fine<TAB>dimensione-leggibile' dello spazio libero."""
    return ["%d\t%d\t%s" % (i, f, model.human(d)) for i, f, d in _spazio_libero(disco)]


def main(argv=None):
    argv = list(argv if argv is not None else sys.argv[1:])
    cmd = argv[0] if argv else "--lista"
    if cmd in ("--lista", "--list", "lista"):
        return elenco(mostra_liberi=False)
    if cmd in ("--lista-completa", "--full"):
        return elenco(mostra_liberi=True)
    if cmd in ("--partizioni",):
        for r in elenco_partizioni_installabili():
            print(r)
        return 0
    if cmd in ("--liberi",) and len(argv) > 1:
        for r in spazio_libero_righe(argv[1]):
            print(r)
        return 0
    if cmd == "cancellabili":
        from nxs_disks import cancella as C
        for d in C.candidati(tutti=True):
            if d["escluso"] == "tipo":
                continue
            print("  %-14s %10s  %-5s %-28s S/N %-20s %s" % (
                d["path"], model.human(d["byte"]), d["tipo"], (d["modello"] or "-")[:28],
                d["seriale"] or "-", ("escluso: " + d["escluso"]) if d["escluso"]
                else "metodi: " + ", ".join(C.metodi(d))))
        return 0
    if cmd == "attestato" and len(argv) >= 3:
        # attestato da un ESITO salvato a mano (uscita di nxs-cancella-disco)
        import json
        from nxs_disks import cancella as C
        testo = open(argv[1], encoding="utf-8").read().strip()
        if testo.startswith("ESITO "):
            testo = testo[6:]
        try:
            from nxs_i18n import t as T
        except Exception:                               # noqa: BLE001
            T = None
        html, imp = C.attestato(json.loads(testo), argv[2], argv[3] if len(argv) > 3 else "", testi=T)
        print(html)
        print("sha256 " + imp)
        return 0
    print("uso: nxs-disks [--lista|--lista-completa|--partizioni|--liberi DISCO|"
          "cancellabili|attestato ESITO.json OPERATORE [RIFERIMENTO]|cancella]",
          file=sys.stderr)
    return 2
