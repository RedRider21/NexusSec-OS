# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""nxs-pratiche: comandi di testo (stato/apri/sospendi/elenco) o finestre."""
import sys

from nxs_pratiche import corrente, model as M


def _testo(argv):
    cmd = argv[0]
    if cmd == "stato":
        e = corrente.etichetta()
        print("Pratica aperta: %s" % e if e else "Nessuna pratica aperta (esercitazione libera)")
        if e:
            print("Cartella dei risultati: %s" % corrente.loot())
        return 0
    if cmd == "apri" and len(argv) == 2:
        M.apri(argv[1])
        print("Aperta %s. I terminali NUOVI partono in %s" % (argv[1], corrente.loot()))
        return 0
    if cmd == "sospendi":
        M.metti_da_parte()
        print("Nessuna pratica aperta: i comandi tornano liberi.")
        return 0
    if cmd == "elenco":
        cl = {c["id"]: c.get("ragione", "") for c in M.clienti()}
        aperta = corrente.aperta()
        for p in M.pratiche():
            print("%s  %-9s %-9s %-28s %s%s" % (p["numero"], p.get("tipologia", ""), p.get("stato", ""),
                                               cl.get(p.get("cliente"), "?")[:28], p.get("oggetto", ""),
                                               "   <- aperta" if p["numero"] == aperta else ""))
        return 0
    return None


def main():
    argv = sys.argv[1:]
    if argv and argv[0] in ("stato", "apri", "sospendi", "elenco"):
        try:
            rc = _testo(argv)
        except ValueError as e:
            print("nxs-pratiche: %s" % e, file=sys.stderr)
            return 1
        if rc is not None:
            return rc
    if argv and argv[0] in ("-h", "--help", "aiuto"):
        print(open("/usr/local/bin/nxs-pratiche").read().split("for c in")[0])
        return 0
    from nxs_pratiche import view
    return view.main(argv)


if __name__ == "__main__":
    sys.exit(main())
