# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Punto d'ingresso: python3 -m nxs_presidio [--perimetro [--se-serve]] [--rapporto]

--perimetro            controlla il perimetro dell'ente in uso (riga di comando)
--perimetro --se-serve solo se l'ente ha il controllo automatico acceso, e'
                       autorizzato e l'ultimo giro ha piu' di 20 ore (autostart)
--rapporto             genera il rapporto HTML e ne stampa il percorso
"""
import subprocess
import sys
import time


def _avviso(titolo, testo):
    try:
        subprocess.Popen(["notify-send", "-a", "Presidio NIS2", "-i", "security-high", titolo, testo])
    except OSError:
        pass


def main():
    a = sys.argv[1:]
    if "--perimetro" in a or "--rapporto" in a:
        from nxs_presidio import model
        e = model.ente_corrente()
        if not e:
            print("nessun ente configurato: apri Presidio NIS2", file=sys.stderr)
            return 1
        if "--rapporto" in a:
            from nxs_presidio import rapporto
            print(rapporto.genera(e))
            return 0
        if "--se-serve" in a:
            ult = model.da_iso(model.perimetro(e).get("utc", ""))
            if not (e.get("perimetro_auto") and e.get("autorizzato") and e.get("domini")):
                return 0
            if ult and time.time() - ult.timestamp() < 20 * 3600:
                return 0
        if not e.get("autorizzato"):
            print("ente non autorizzato: conferma l'autorizzazione nei dati dell'ente", file=sys.stderr)
            return 1
        from nxs_presidio import perimetro
        r = perimetro.controlla(e)
        print("novita': %d, errori: %d" % (r["novita"], len(r["errori"])))
        if r["novita"]:
            try:
                from nxs_i18n import t
                _avviso(t("pr.notify.title"), t("pr.notify.body", n=r["novita"], ente=e["nome"]))
            except Exception:          # noqa: BLE001
                _avviso("Presidio NIS2", "%d novità sul perimetro di %s" % (r["novita"], e["nome"]))
        return 0
    from nxs_presidio.view import main as gui
    gui()
    return 0


sys.exit(main())
