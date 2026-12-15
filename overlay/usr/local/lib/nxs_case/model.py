# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Caso forense - logica pura, senza GTK.

PERCHE' ESISTE: gli strumenti forensi veri (The Sleuth Kit, libewf) sono
eccellenti motori ma non tengono traccia di NULLA. In un accertamento serio il
problema non e' estrarre i dati: e' poter dimostrare, mesi dopo, COSA e' stato
fatto, QUANDO, con quale strumento e su quale reperto, e che il reperto non e'
cambiato. E' esattamente il valore che Autopsy aggiunge sopra TSK.

Qui quel registro e' automatico: ogni operazione scrive da sola nella catena di
custodia, con orario UTC, versione dello strumento e hash. Non c'e' un modo di
"dimenticarsi" di annotare, perche' non lo fa l'operatore.

Struttura di un caso:

    <base>/casi/<slug>/
        caso.json                  metadati (nome, operatore, riferimento, date)
        catena-di-custodia.log     registro append-only di OGNI azione
        immagini/                  acquisizioni E01 + log di ewfacquire
        analisi/                   partizioni, elenco file, timeline
        reperti/                   file estratti
        relazione.html             la relazione finale

Usa solo strumenti presenti sul media: ewfacquire/ewfverify (libewf), mmls/fls/
mactime (sleuthkit), sha256sum. Nessuna dipendenza Python esterna.
"""
from __future__ import annotations

import contextlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from datetime import datetime, timezone

BASE_DEFAULT = os.path.expanduser("~/NexusSec-loot/casi")
_SLUG = re.compile(r"[^A-Za-z0-9._-]+")


def ora_utc():
    """Orario UTC in ISO 8601. In perizia l'ora locale e' ambigua (fuso, ora
    legale): il registro usa sempre UTC, esplicito."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def slug(nome):
    s = _SLUG.sub("-", (nome or "").strip()).strip("-")
    return s or ("caso-%s" % time.strftime("%Y%m%d-%H%M%S"))


def have(prog):
    return shutil.which(prog) is not None


def versione(prog):
    """Versione dello strumento, da mettere agli atti: una timeline prodotta da
    TSK 4.12 e una da TSK 4.15 non sono lo stesso reperto."""
    for flag in ("-V", "--version", "-v"):
        try:
            r = subprocess.run([prog, flag], capture_output=True, text=True, timeout=8)
            testo = (r.stdout or r.stderr).strip().splitlines()
            if testo:
                return testo[0][:120]
        except (OSError, subprocess.SubprocessError):
            continue
    return "sconosciuta"


def _priv(args):
    if os.geteuid() != 0:
        if shutil.which("doas"):
            return ["doas"] + args
        if shutil.which("sudo"):
            return ["sudo"] + args
    return args


def sha256(percorso, blocco=1 << 20):
    """SHA-256 di un file. Calcolato a blocchi: le immagini sono enormi."""
    import hashlib
    h = hashlib.sha256()
    try:
        with open(percorso, "rb") as f:
            while True:
                b = f.read(blocco)
                if not b:
                    break
                h.update(b)
    except OSError:
        return None
    return h.hexdigest()


class Caso:
    def __init__(self, cartella):
        self.dir = os.path.abspath(cartella)
        self.meta = {}
        self._carica()

    # --- creazione / apertura -------------------------------------------
    @classmethod
    def crea(cls, base, nome, operatore, riferimento="", note="", certificabile=False,
             qualifica="", luogo="", presenti="", tsa=True, tsa_url=None):
        """certificabile=True: catena firmata e concatenata DALL'APERTURA
        (nxs_case.certifica). Si sceglie qui e non si cambia piu'."""
        d = os.path.join(base, slug(nome))
        if os.path.exists(d):
            d = "%s-%s" % (d, time.strftime("%H%M%S"))
        for sub in ("", "immagini", "analisi", "reperti"):
            os.makedirs(os.path.join(d, sub), exist_ok=True)
        c = cls(d)
        c.meta = {
            "nome": nome,
            "operatore": operatore,
            "riferimento": riferimento,
            "note": note,
            "aperto": ora_utc(),
            "chiuso": None,
            "sistema": "NexusSec OS",
        }
        if certificabile:
            from nxs_case import certifica
            certifica.attiva(c, qualifica, luogo, presenti, tsa, tsa_url)
        c._salva()
        apertura = "nome=%s operatore=%s riferimento=%s" % (nome, operatore, riferimento or "-")
        if certificabile:
            cfg = c.meta["certificabile"]
            apertura += " tipo=CERTIFICABILE qualifica=%s luogo=%s presenti=%s chiave=%s" % (
                qualifica or "-", luogo or "-", presenti or "-", cfg["chiave"])
        c.registra("APERTURA CASO", apertura)
        return c

    @classmethod
    def elenco(cls, base=BASE_DEFAULT):
        fuori = []
        if not os.path.isdir(base):
            return fuori
        for n in sorted(os.listdir(base)):
            d = os.path.join(base, n)
            if os.path.isfile(os.path.join(d, "caso.json")):
                try:
                    fuori.append(cls(d))
                except Exception:            # noqa: BLE001
                    pass
        return fuori

    def _carica(self):
        p = os.path.join(self.dir, "caso.json")
        if os.path.isfile(p):
            try:
                self.meta = json.load(open(p, encoding="utf-8"))
            except (OSError, ValueError):
                self.meta = {}

    def _salva(self):
        with open(os.path.join(self.dir, "caso.json"), "w", encoding="utf-8") as f:
            json.dump(self.meta, f, indent=2, ensure_ascii=False)

    # --- catena di custodia ---------------------------------------------
    @property
    def registro(self):
        return os.path.join(self.dir, "catena-di-custodia.log")

    def registra(self, azione, dettagli="", file=None):
        """Aggiunge una riga al registro. APPEND-ONLY: non esiste una funzione
        per cancellare o modificare righe, di proposito. Nei casi
        certificabili la stessa riga entra anche nella catena firmata e
        concatenata (`file` = percorsi di cui mettere l'impronta)."""
        riga = "%s\t%s\t%s\n" % (ora_utc(), azione, dettagli.replace("\n", " | "))
        with open(self.registro, "a", encoding="utf-8") as f:
            f.write(riga)
        if self.meta.get("certificabile"):
            try:
                from nxs_case import certifica
                certifica.aggiungi(self, azione, dettagli.replace("\n", " | "), file)
            except Exception as e:                      # noqa: BLE001
                # mai far fallire il lavoro: la verifica segnalera' il passo
                # mancante nella catena (registro semplice piu' lungo)
                with open(self.registro, "a", encoding="utf-8") as f:
                    f.write("%s\tCATENA CERTIFICATA NON AGGIORNATA\t%s\n" % (ora_utc(), str(e)[:200]))
        return riga

    def righe_registro(self):
        try:
            with open(self.registro, encoding="utf-8") as f:
                return [r.rstrip("\n").split("\t", 2) for r in f if r.strip()]
        except OSError:
            return []

    def nota(self, testo):
        self.registra("NOTA", testo)

    # --- acquisizione ----------------------------------------------------
    def acquisisci(self, device, descrizione="", progresso=None):
        """Acquisisce un dispositivo in formato E01 con ewfacquire.

        E01 e non un .img grezzo perche' incorpora NELL'IMMAGINE i metadati del
        caso e gli hash, e si verifica con ewfverify. Un .img con l'hash in un
        file a fianco e' molto piu' fragile da difendere.

        Il device viene prima messo in sola lettura a livello di blocco: la
        protezione deve valere DURANTE la copia, non solo prima.
        """
        if not have("ewfacquire"):
            return (False, "ewfacquire non disponibile (pacchetto libewf)")
        nome = os.path.basename(device).replace("/", "_")
        target = os.path.join(self.dir, "immagini", nome)
        log = target + ".log"

        # write-block a livello di blocco, per tutta la durata dell acquisizione
        bloccato = False
        if have("nxs-writeblock"):
            r = subprocess.run(_priv(["nxs-writeblock", "lock", device]),
                               capture_output=True, text=True)
            bloccato = (r.returncode == 0)
        self.registra("WRITE-BLOCK", "%s -> %s" % (device, "attivo" if bloccato else "NON attivabile"))

        self.registra("ACQUISIZIONE INIZIO",
                      "device=%s formato=E01 strumento=%s" % (device, versione("ewfacquire")))
        cmd = _priv([
            "ewfacquire", "-u",                 # non interattivo
            "-t", target,
            "-f", "encase6",
            "-c", "deflate:best",
            "-d", "sha256",                     # oltre a MD5, che e il default
            "-C", self.meta.get("riferimento") or self.meta.get("nome", "caso"),
            "-D", descrizione or ("Acquisizione di %s" % device),
            "-e", self.meta.get("operatore", "-"),
            "-E", nome,
            "-N", self.meta.get("note", "") or "-",
            "-l", log,
            device,
        ])
        ok, uscita = _esegui(cmd, progresso)
        if not ok:
            self.registra("ACQUISIZIONE FALLITA", uscita[-400:])
            return (False, uscita[-400:] or "ewfacquire fallito")

        immagine = target + ".E01"
        if not os.path.exists(immagine):
            trovate = [f for f in os.listdir(os.path.join(self.dir, "immagini"))
                       if f.startswith(nome) and f.endswith(".E01")]
            immagine = os.path.join(self.dir, "immagini", trovate[0]) if trovate else ""
        hashes = _hash_da_log(log)
        self.registra("ACQUISIZIONE COMPLETATA",
                      "immagine=%s md5=%s sha256=%s"
                      % (os.path.basename(immagine), hashes.get("MD5", "-"), hashes.get("SHA256", "-")))
        return (True, immagine)

    def verifica(self, immagine, progresso=None):
        """Riverifica l'immagine con ewfverify: ricalcola gli hash e li confronta
        con quelli scritti dentro l'immagine al momento dell'acquisizione."""
        if not have("ewfverify"):
            return (False, "ewfverify non disponibile")
        self.registra("VERIFICA INIZIO", os.path.basename(immagine))
        ok, uscita = _esegui(["ewfverify", "-d", "sha256", immagine], progresso)
        esito = "INTEGRA" if ok else "NON CORRISPONDENTE"
        self.registra("VERIFICA ESITO", "%s -> %s" % (os.path.basename(immagine), esito))
        return (ok, uscita[-600:])

    # --- analisi ----------------------------------------------------------
    def analizza(self, immagine, progresso=None):
        """Partizioni (mmls), elenco file compresi i cancellati (fls) e TIMELINE
        (mactime). La timeline e' l'artefatto centrale di un accertamento: dice
        in che ordine sono successe le cose."""
        if not have("mmls"):
            return (False, "sleuthkit non disponibile")
        ana = os.path.join(self.dir, "analisi")
        os.makedirs(ana, exist_ok=True)
        base = os.path.basename(immagine).split(".")[0]
        self.registra("ANALISI INIZIO",
                      "immagine=%s strumento=%s" % (os.path.basename(immagine), versione("mmls")))
        try:
            with immagine_raw(self, immagine, progresso) as raw:
                n = self._analizza_raw(raw, base, ana, os.path.basename(immagine), progresso)
        except RuntimeError as e:
            self.registra("ANALISI NON ESEGUITA", str(e))
            return (False, str(e))
        self.registra("ANALISI COMPLETATA", "timeline=%d righe" % n)
        return (True, "timeline: %d righe" % n)

    def _analizza_raw(self, immagine, base, ana, nome_img, progresso):
        def _scrivi(nome, argv):
            p = os.path.join(ana, nome)
            try:
                r = subprocess.run(argv, capture_output=True, text=True, timeout=1800)
                with open(p, "w", encoding="utf-8", errors="replace") as f:
                    f.write(r.stdout or "")
                    if r.returncode != 0 and r.stderr:
                        f.write("\n--- stderr ---\n" + r.stderr)
                return p, r.returncode == 0
            except (OSError, subprocess.SubprocessError):
                return p, False

        if progresso:
            progresso("Tabella delle partizioni (mmls)...")
        _scrivi("%s-partizioni.txt" % base, ["mmls", immagine])

        if progresso:
            progresso("Elenco file, cancellati compresi (fls)...")
        corpo = os.path.join(ana, "%s-corpo.body" % base)
        # Un disco intero ha una tabella delle partizioni: fls va lanciato su
        # ogni partizione col suo inizio (-o), altrimenti non trova nessun file
        # system. I nomi prendono il prefisso /pN; la mappa prefisso -> inizio
        # serve poi per estrarre i file (icat) dalla partizione giusta.
        parti = partizioni(immagine)
        mappa, ok_fls = {}, 0
        with open(corpo, "w", encoding="utf-8", errors="replace") as f:
            for pref, inizio in (parti or [("", 0)]):
                argv = ["fls", "-r", "-m", ("/" + pref) if pref else "/"]
                if inizio:
                    argv += ["-o", str(inizio)]
                try:
                    r = subprocess.run(argv + [immagine], capture_output=True, text=True, timeout=3600)
                except (OSError, subprocess.SubprocessError):
                    continue
                if r.returncode == 0 and r.stdout:
                    f.write(r.stdout)
                    mappa[pref] = inizio
                    ok_fls += 1
        with open(os.path.join(ana, "%s-partizioni.json" % base), "w", encoding="utf-8") as f:
            json.dump(mappa, f)
        self.registra("ELENCO FILE", "immagine=%s file_system_letti=%d di %d partizioni=%s"
                      % (nome_img, ok_fls, len(parti) or 1,
                         ",".join("%s@%s" % kv for kv in mappa.items()) or "-"))

        tl = os.path.join(ana, "%s-timeline.txt" % base)
        if os.path.exists(corpo) and os.path.getsize(corpo):
            if progresso:
                progresso("Costruzione della timeline (mactime)...")
            try:
                r = subprocess.run(["mactime", "-b", corpo, "-d"],
                                   capture_output=True, text=True, timeout=3600)
                with open(tl, "w", encoding="utf-8", errors="replace") as f:
                    f.write(r.stdout or "")
            except (OSError, subprocess.SubprocessError):
                pass
        n = 0
        try:
            with open(tl, encoding="utf-8", errors="replace") as f:
                n = sum(1 for _ in f)
        except OSError:
            pass
        return n

    def chiudi(self):
        self.meta["chiuso"] = ora_utc()
        self._salva()
        self.registra("CHIUSURA CASO", "")


def _tsk_legge_ewf():
    """Lo sleuthkit di Alpine e' compilato SENZA libewf: legge solo raw."""
    try:
        r = subprocess.run(["mmls", "-i", "list"], capture_output=True, text=True, timeout=30)
        return "ewf" in (r.stdout + r.stderr).lower()
    except (OSError, subprocess.SubprocessError):
        return False


# Motori forensi: stanno nel repository del SUPPORTO di avvio (mkimg) ma non
# sono preinstallati, e il profilo Forensics non porta libewf: senza questo
# controllo nella live «Acquisisci» diceva solo "ewfacquire non disponibile".
_MOTORI = (("ewfacquire", "libewf"), ("ewfverify", "libewf"), ("ewfmount", "libewf"),
           ("mmls", "sleuthkit"), ("fls", "sleuthkit"), ("icat", "sleuthkit"),
           ("mactime", "sleuthkit"), ("fusermount", "fuse"))


def motori_mancanti():
    """Pacchetti apk da installare perche' acquisizione e analisi funzionino."""
    return sorted({pkg for prog, pkg in _MOTORI if not have(prog)})


def installa_motori(pacchetti=None):
    """apk add dei motori (dal supporto di avvio: funziona anche senza rete).
    Ritorna (ok, messaggio)."""
    pacchetti = list(pacchetti or motori_mancanti())
    if not pacchetti:
        return (True, "")
    try:
        r = subprocess.run(_da_root(["apk", "add"] + pacchetti),
                           capture_output=True, text=True, timeout=600)
    except (OSError, subprocess.SubprocessError) as e:
        return (False, str(e))
    restano = motori_mancanti()
    if restano:
        return (False, ((r.stderr or r.stdout or "").strip()[-400:]) or ", ".join(restano))
    return (True, "")


def _da_root(argv):
    return argv if os.geteuid() == 0 else ["doas"] + argv


def _byte_ewf(immagine):
    try:
        r = subprocess.run(["ewfinfo", immagine], capture_output=True, text=True, timeout=120)
        m = re.search(r"Media size:.*?\((\d+) bytes\)", r.stdout or "")
        return int(m.group(1)) if m else 0
    except (OSError, subprocess.SubprocessError):
        return 0


@contextlib.contextmanager
def immagine_raw(caso, immagine, progresso=None):
    """Rende leggibile dallo sleuthkit un'immagine E01.

    Lo sleuthkit di Alpine legge solo immagini raw. Si monta la E01 con
    ewfmount (FUSE, per costruzione in SOLA LETTURA: la E01 non cambia) e si
    lavora sul file raw virtuale `ewf1`; alla fine si smonta. Se il montaggio
    non riesce si esporta una copia raw accanto all'analisi (ewfexport), solo
    se c'e' spazio. Tutto resta nella catena di custodia."""
    if not immagine.lower().endswith((".e01", ".ex01")) or _tsk_legge_ewf():
        yield immagine
        return
    ana = os.path.join(caso.dir, "analisi")
    copia = os.path.join(ana, os.path.basename(immagine).split(".")[0] + ".raw")
    if os.path.isfile(copia):
        yield copia
        return
    mp = None
    if have("ewfmount"):
        mp = tempfile.mkdtemp(prefix="nxs-ewf-", dir=os.environ.get("XDG_RUNTIME_DIR") or None)
        if progresso:
            progresso("Apertura dell'immagine in sola lettura (ewfmount)...")
        try:
            r = subprocess.run(_da_root(["ewfmount", "-X", "allow_other", immagine, mp]),
                               capture_output=True, text=True, timeout=300)
            ok = r.returncode == 0 and os.path.exists(os.path.join(mp, "ewf1"))
        except (OSError, subprocess.SubprocessError):
            ok = False
        if not ok:
            os.rmdir(mp) if not os.listdir(mp) else None
            mp = None
    if mp:
        caso.registra("IMMAGINE APERTA IN SOLA LETTURA", "immagine=%s strumento=%s"
                      % (os.path.basename(immagine), versione("ewfmount")))
        try:
            yield os.path.join(mp, "ewf1")
        finally:
            for argv in (["fusermount", "-u", mp], _da_root(["umount", mp])):
                try:
                    if subprocess.run(argv, capture_output=True, timeout=60).returncode == 0:
                        break
                except (OSError, subprocess.SubprocessError):
                    pass
            try:
                os.rmdir(mp)
            except OSError:
                pass
        return
    if not have("ewfexport"):
        raise RuntimeError("immagine E01 non leggibile: mancano ewfmount ed ewfexport")
    serve = _byte_ewf(immagine)
    libero = shutil.disk_usage(ana).free
    if not serve or serve > libero * 0.9:
        raise RuntimeError("immagine E01 non montabile (ewfmount) e spazio insufficiente per una "
                           "copia raw (servono %d MiB, liberi %d MiB)" % (serve >> 20, libero >> 20))
    if progresso:
        progresso("Copia raw dell'immagine per l'analisi (ewfexport)...")
    r = subprocess.run(["ewfexport", "-u", "-q", "-f", "raw", "-t", copia[:-4], immagine],
                       capture_output=True, text=True, timeout=86400)
    if r.returncode != 0 or not os.path.isfile(copia):
        raise RuntimeError("copia raw non riuscita: %s" % (r.stderr or r.stdout or "")[-300:])
    caso.registra("COPIA RAW PER L'ANALISI", "immagine=%s copia=%s strumento=%s sha256=%s"
                  % (os.path.basename(immagine), os.path.basename(copia), versione("ewfexport"), sha256(copia)))
    yield copia


_MMLS = re.compile(r"^\s*\d+:\s+(\d+:\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s+(.*)$")


def partizioni(immagine):
    """[(prefisso, settore_iniziale)] dalle partizioni allocate (mmls).
    Vuoto se l'immagine non ha tabella delle partizioni (file system nudo)."""
    try:
        r = subprocess.run(["mmls", immagine], capture_output=True, text=True, timeout=300)
    except (OSError, subprocess.SubprocessError):
        return []
    out = []
    for riga in (r.stdout or "").splitlines():
        m = _MMLS.match(riga)
        if m and int(m.group(4)) > 0:
            out.append(("p%d" % (len(out) + 1), int(m.group(2))))
    return out


def _esegui(cmd, progresso=None):
    """Esegue un comando lungo inoltrando l'avanzamento alla GUI."""
    try:
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, bufsize=1)
    except (OSError, subprocess.SubprocessError) as e:
        return (False, str(e))
    righe = []
    for riga in p.stdout:
        riga = riga.rstrip()
        righe.append(riga)
        if progresso and riga:
            progresso(riga)
    p.wait()
    return (p.returncode == 0, "\n".join(righe[-40:]))


def _hash_da_log(log):
    """Estrae MD5/SHA256 dal log di ewfacquire."""
    out = {}
    try:
        with open(log, encoding="utf-8", errors="replace") as f:
            for r in f:
                m = re.match(r"\s*(MD5|SHA1|SHA256) hash calculated over data:\s*(\S+)", r)
                if m:
                    out[m.group(1)] = m.group(2)
    except OSError:
        pass
    return out
