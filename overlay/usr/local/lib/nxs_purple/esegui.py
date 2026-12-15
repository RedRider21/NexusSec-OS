# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Esecuzione degli attacchi del Purple team, in sottofondo.

Ogni prova:
  1) risolve il comando (model.comando) e installa lo strumento se serve;
  2) passa dal perimetro (perimetro.controlla): verso un bersaglio fuori NON
     parte;
  3) gira in un thread, catturando l'uscita in <purple>/<id>.txt;
  4) annota inizio e fine nel registro degli incarichi (origine 'purple').
Mai eccezioni verso la GUI: gli errori arrivano come righe e come esito.
Niente di distruttivo: le tecniche generano telemetria rilevabile; il comando
vero resta nel file della prova e nel registro.
"""
from __future__ import annotations

import os
import re
import signal
import subprocess
import threading
import time
from pathlib import Path

from . import model as M


def _ora():
    return time.strftime("%H:%M:%S")


class Prova:
    """Una tecnica eseguita. Uso nella finestra:
        p = Prova("brute-ssh", su_riga=..., su_fine=...); p.avvia(); p.ferma()
    su_riga(testo) e su_fine(rc, file_uscita) girano nel thread (la GUI le
    riporta nel main loop)."""

    MAX = 200_000

    def __init__(self, tid, bersagli=None, su_riga=None, su_fine=None, limite_s=1800):
        self.tid = tid
        self.bersagli = bersagli
        self.su_riga = su_riga or (lambda _t: None)
        self.su_fine = su_fine or (lambda *_a: None)
        self.limite_s = limite_s
        self.proc = None
        self.fermata = False
        self.rc = None

    def avvia(self):
        threading.Thread(target=self._lavora, daemon=True).start()

    def ferma(self):
        self.fermata = True
        p = self.proc
        if p and p.poll() is None:
            try:
                os.killpg(p.pid, signal.SIGTERM)
            except OSError:
                pass

            def _forte():
                time.sleep(4)
                if p.poll() is None:
                    try:
                        os.killpg(p.pid, signal.SIGKILL)
                    except OSError:
                        pass
            threading.Thread(target=_forte, daemon=True).start()

    def _segna(self, **kw):
        s = M.stato()
        s["prove"].setdefault(self.tid, {}).update(kw)
        M.salva_stato(s)

    def _lavora(self):
        t = M.tecnica(self.tid)
        if not t:
            self.su_fine(127, "")
            return
        M.prepara_wordlist()
        tool, argv = M.comando(self.tid, self.bersagli)
        f_uscita = M.cartella() / (self.tid + ".txt")
        self._segna(inizio=_ora(), fine=None, esito=None, comando="")
        if argv is None:
            self.su_riga("[!] mancano dei bersagli: %s\n" % ", ".join(M.manca_per(self.tid, self.bersagli)))
            self._segna(fine=_ora(), esito="saltata")
            self.su_fine(2, "")
            return
        # perimetro: verso un bersaglio fuori NON si parte
        try:
            from nxs_profiles import perimetro
            if not perimetro.controlla(tool, argv, per="purple", log=self.su_riga):
                self._segna(fine=_ora(), esito="bloccata")
                self.su_fine(3, "")
                return
        except Exception:                               # noqa: BLE001
            pass
        # installa se serve
        try:
            from nxs_profiles import isolation
            if not isolation.is_installed(tool):
                self.su_riga("[*] installo %s (prima volta)...\n" % tool)
                isolation.install(tool, log=self.su_riga)
            riga = isolation.build_cmd(tool, argv, interactive=False, log=self.su_riga)
        except Exception as ex:                          # noqa: BLE001
            self.su_riga("[!] %s\n" % ex)
            riga = None
        if not riga:
            self._segna(fine=_ora(), esito="errore")
            self.su_fine(127, "")
            return
        cmd_txt = tool + " " + " ".join(argv)
        self._segna(comando=cmd_txt)
        try:
            from nxs_profiles import registro
            lancio = registro.Lancio(tool, cmd_txt, "purple", origine="purple")
        except Exception:                               # noqa: BLE001
            lancio = None
        uscita = []
        try:
            if lancio:
                lancio.__enter__()
            try:
                self.proc = subprocess.Popen(
                    riga, cwd=str(M.cartella()), stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                    text=True, errors="replace", start_new_session=True)
            except (FileNotFoundError, OSError) as ex:
                self.rc = 127
                uscita.append("avvio non riuscito: %s\n" % ex)
            else:
                timer = threading.Timer(self.limite_s, self.ferma)
                timer.daemon = True
                timer.start()
                tot = 0
                for r in self.proc.stdout:
                    tot += len(r)
                    if tot <= self.MAX:
                        uscita.append(r)
                    self.su_riga(r)
                self.rc = self.proc.wait()
                timer.cancel()
            if lancio:
                lancio.rc = self.rc
        finally:
            testo = "".join(uscita)
            try:
                with open(f_uscita, "w", encoding="utf-8") as f:
                    f.write("# tecnica: %s (%s)\n# comando: %s\n# esito: %s\n\n%s"
                            % (self.tid, t["att"], cmd_txt, self.rc, testo))
                os.chmod(f_uscita, 0o600)
            except OSError:
                f_uscita = None
            if lancio:
                try:
                    lancio.__exit__(None, None, None)
                except Exception:                        # noqa: BLE001
                    pass
            esito = "fermata" if self.fermata else ("fatta" if self.rc == 0 else "finita")
            self._segna(fine=_ora(), esito=esito, file=str(f_uscita) if f_uscita else "")
            self.su_fine(self.rc, str(f_uscita) if f_uscita else "")


class Sequenza:
    """Esegue piu' tecniche di fila, con una pausa fra una e l'altra (cosi'
    ogni allarme del SOC si attribuisce alla tecnica giusta)."""

    def __init__(self, ids, bersagli=None, pausa_s=120, su_riga=None,
                 su_tecnica=None, su_fine=None):
        self.ids = list(ids)
        self.bersagli = bersagli
        self.pausa_s = pausa_s
        self.su_riga = su_riga or (lambda _t: None)
        self.su_tecnica = su_tecnica or (lambda *_a: None)   # (tid, "inizio"|"fine")
        self.su_fine = su_fine or (lambda: None)
        self.fermata = False
        self._prova = None

    def avvia(self):
        threading.Thread(target=self._lavora, daemon=True).start()

    def ferma(self):
        self.fermata = True
        if self._prova:
            self._prova.ferma()

    def _lavora(self):
        for n, tid in enumerate(self.ids):
            if self.fermata:
                break
            if n and not self.fermata:
                for _ in range(int(self.pausa_s * 2)):
                    if self.fermata:
                        break
                    time.sleep(0.5)
            if self.fermata:
                break
            self.su_tecnica(tid, "inizio")
            fine = threading.Event()
            self._prova = Prova(tid, self.bersagli, su_riga=self.su_riga,
                                su_fine=lambda *_a: fine.set())
            self._prova.avvia()
            fine.wait()
            self.su_tecnica(tid, "fine")
        self.su_fine()
