# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Caso certificabile («valigetta forense certificabile») - logica, senza GTK.

La scelta si fa ALL'APERTURA del caso e non si cambia piu': una catena di
custodia vale solo se non ha buchi (ISO/IEC 27037 la fa partire
dall'identificazione del reperto). Niente attivazione a meta': un caso di
lavoro che diventa importante si porta in un NUOVO caso certificabile
collegato (`collegato()`), dove entra come «attivita' preliminare
documentata».

Catena certificata = `catena-certificata.jsonl`, una voce per riga:

    {"n", "utc", "azione", "dettagli", "file": [{"nome","sha256"}],
     "prev": <hash voce precedente>, "hash": sha256(json canonico senza
     hash/firma), "firma": base64 Ed25519 di "hash" (chiave della postazione)}

Il file e' SOLO in aggiunta. Le marche temporali RFC 3161 non toccano le
righe: stanno in `marche/<n>.tsr` (marca dell'hash della voce) e si possono
aggiungere dopo, quando c'e' rete. Tutto e' verificabile senza NexusSec:
sha256sum, openssl (>= 3, per Ed25519) e lo script autonomo che finisce nel
pacchetto (`verifica-catena.py`, solo stdlib + openssl).

NexusSec AIUTA a rispettare ISO/IEC 27037 e L. 48/2008: la validita' come
prova la valuta sempre il giudice.
"""
from __future__ import annotations

import base64
import fcntl
import hashlib
import json
import os
import shutil
import stat
import subprocess
import tempfile
import time
import urllib.request
import zipfile
from datetime import datetime, timezone

CATENA = "catena-certificata.jsonl"
CHIAVE_PUB = "chiave-pubblica-postazione.pem"
MARCHE = "marche"
TSA_PREDEFINITA = "https://freetsa.org/tsr"
MAX_IN_PACCHETTO = 50 * 1024 * 1024        # file piu' grandi: solo l'impronta

# file che non entrano nel manifesto (cambiano da soli o sono il manifesto)
_FUORI_MANIFESTO = {"manifesto.sha256", "manifesto.sig"}


def ora_utc():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sha256_file(percorso, blocco=1 << 20):
    h = hashlib.sha256()
    with open(percorso, "rb") as f:
        for pezzo in iter(lambda: f.read(blocco), b""):
            h.update(pezzo)
    return h.hexdigest()


def _canonico(voce):
    """JSON canonico della voce SENZA hash e firma (chiavi ordinate, niente
    spazi, UTF-8): e' la stringa di cui si calcola l'impronta."""
    v = {k: voce[k] for k in voce if k not in ("hash", "firma")}
    return json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


# --- chiave della postazione (la stessa degli attestati di cancellazione) ----
def _chiave():
    """(privata, pubblica_pem). Riusa la chiave Ed25519 della postazione
    (nxs_disks.cancella), cosi' c'e' una sola identita' di firma."""
    try:
        from nxs_disks.cancella import _chiave_postazione
        return _chiave_postazione()
    except Exception:                                   # noqa: BLE001
        return None, ""


def impronta_chiave(pub_pem):
    """Impronta corta della chiave pubblica (sha256 del PEM normalizzato)."""
    if not pub_pem:
        return ""
    h = hashlib.sha256(pub_pem.strip().encode()).hexdigest().upper()
    return "%s…%s" % (h[:4], h[-4:])


def _firma(dati: bytes) -> str:
    priv, _pub = _chiave()
    if not priv:
        return ""
    with tempfile.NamedTemporaryFile(delete=False) as f:
        f.write(dati)
        nome = f.name
    try:
        r = subprocess.run(["openssl", "pkeyutl", "-sign", "-inkey", str(priv), "-rawin", "-in", nome],
                           capture_output=True)
        return base64.b64encode(r.stdout).decode() if r.returncode == 0 else ""
    finally:
        os.unlink(nome)


def _verifica_firma(dati: bytes, firma_b64: str, pub_file: str) -> bool:
    if not firma_b64 or not os.path.isfile(pub_file):
        return False
    with tempfile.TemporaryDirectory() as d:
        fd, fs = os.path.join(d, "dati"), os.path.join(d, "firma")
        open(fd, "wb").write(dati)
        try:
            open(fs, "wb").write(base64.b64decode(firma_b64))
        except ValueError:
            return False
        r = subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", pub_file,
                            "-rawin", "-in", fd, "-sigfile", fs], capture_output=True)
        return r.returncode == 0


# --- stato -------------------------------------------------------------------
def attivo(caso) -> bool:
    return bool((caso.meta or {}).get("certificabile"))


def _file_catena(caso):
    return os.path.join(caso.dir, CATENA)


def voci(caso_o_dir):
    d = caso_o_dir if isinstance(caso_o_dir, str) else caso_o_dir.dir
    try:
        with open(os.path.join(d, CATENA), encoding="utf-8") as f:
            return [json.loads(r) for r in f if r.strip()]
    except (OSError, ValueError):
        return []


def attiva(caso, qualifica="", luogo="", presenti="", tsa=True, tsa_url=None):
    """Chiamata da Caso.crea PRIMA della riga di apertura: prepara la chiave,
    copia la chiave pubblica nel caso e segna il caso come certificabile."""
    priv, pub = _chiave()
    if not priv:
        raise RuntimeError("openssl non disponibile: impossibile firmare la catena")
    with open(os.path.join(caso.dir, CHIAVE_PUB), "w", encoding="utf-8") as f:
        f.write(pub)
    os.makedirs(os.path.join(caso.dir, MARCHE), exist_ok=True)
    caso.meta["certificabile"] = {
        "dal": ora_utc(), "qualifica": qualifica, "luogo": luogo, "presenti": presenti,
        "tsa": bool(tsa), "tsa_url": tsa_url or os.environ.get("NXS_TSA_URL", TSA_PREDEFINITA),
        "chiave": impronta_chiave(pub),
    }


def aggiungi(caso, azione, dettagli="", file=None):
    """Aggiunge una voce concatenata e firmata. `file` = percorsi da
    impronta nella voce (foto, ricevute, esportazioni). Ritorna la voce."""
    percorso = _file_catena(caso)
    with open(percorso, "a+", encoding="utf-8") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        righe = [r for r in f.read().splitlines() if r.strip()]
        prev = json.loads(righe[-1])["hash"] if righe else "0" * 64
        elenco = []
        for p in file or []:
            try:
                elenco.append({"nome": os.path.relpath(p, caso.dir), "sha256": sha256_file(p)})
            except OSError:
                elenco.append({"nome": os.path.basename(p), "sha256": "ILLEGGIBILE"})
        voce = {"n": len(righe) + 1, "utc": ora_utc(), "azione": azione,
                "dettagli": dettagli, "file": elenco, "prev": prev}
        voce["hash"] = hashlib.sha256(_canonico(voce)).hexdigest()
        voce["firma"] = _firma(voce["hash"].encode())
        f.seek(0, os.SEEK_END)
        f.write(json.dumps(voce, ensure_ascii=False) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return voce


# --- marche temporali RFC 3161 ------------------------------------------------
def _marca_file(caso, n):
    return os.path.join(caso.dir, MARCHE, "%06d.tsr" % n)


def in_attesa(caso):
    cfg = (caso.meta or {}).get("certificabile") or {}
    if not cfg.get("tsa"):
        return []
    return [v["n"] for v in voci(caso) if not os.path.isfile(_marca_file(caso, v["n"]))]


def _chiedi_marca(hash_hex, url, timeout=15):
    """Richiesta RFC 3161 per un'impronta sha256. Ritorna i byte della
    risposta (.tsr) o solleva un'eccezione."""
    with tempfile.TemporaryDirectory() as d:
        req = os.path.join(d, "req.tsq")
        r = subprocess.run(["openssl", "ts", "-query", "-digest", hash_hex, "-sha256",
                            "-cert", "-out", req], capture_output=True)
        if r.returncode != 0:
            raise RuntimeError(r.stderr.decode(errors="replace")[-200:])
        dati = open(req, "rb").read()
    rq = urllib.request.Request(url, data=dati, method="POST",
                                headers={"Content-Type": "application/timestamp-query"})
    with urllib.request.urlopen(rq, timeout=timeout) as risp:
        tsr = risp.read()
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "r.tsr")
        open(p, "wb").write(tsr)
        r = subprocess.run(["openssl", "ts", "-reply", "-in", p, "-text"], capture_output=True, text=True)
        if r.returncode != 0 or "Granted" not in r.stdout:
            raise RuntimeError("risposta della TSA non valida")
    return tsr


def aggiungi_marche(caso, log=None):
    """Chiede le marche temporali per le voci in attesa. Ritorna
    (fatte, ancora_in_attesa, errore_o_vuoto)."""
    cfg = (caso.meta or {}).get("certificabile") or {}
    url = cfg.get("tsa_url") or TSA_PREDEFINITA
    fatte, errore = 0, ""
    per_n = {v["n"]: v for v in voci(caso)}
    for n in in_attesa(caso):
        try:
            tsr = _chiedi_marca(per_n[n]["hash"], url)
        except Exception as e:                          # noqa: BLE001
            errore = str(e)[:200]
            break
        with open(_marca_file(caso, n), "wb") as f:
            f.write(tsr)
        fatte += 1
        if log:
            log("marca %d ok" % n)
    return fatte, len(in_attesa(caso)), errore


def marca_di(tsr_file, hash_hex):
    """True se la marca contiene proprio quest'impronta (letta dalla
    struttura ASN.1: nel testo di openssl l'impronta e' spezzata su piu'
    righe). Non verifica la catena di certificati della TSA: per quella
    serve il certificato CA della TSA (vedi COME-VERIFICARE.txt)."""
    if not hash_hex:
        return False
    r = subprocess.run(["openssl", "asn1parse", "-inform", "DER", "-in", tsr_file],
                       capture_output=True, text=True)
    return r.returncode == 0 and hash_hex.upper() in r.stdout.upper().replace(":", "")


def info_marca(caso, n):
    """Ora della marca (dal .tsr) o ''."""
    p = _marca_file(caso, n)
    if not os.path.isfile(p):
        return ""
    r = subprocess.run(["openssl", "ts", "-reply", "-in", p, "-text"], capture_output=True, text=True)
    for riga in r.stdout.splitlines():
        if riga.strip().startswith("Time stamp:"):
            return riga.split(":", 1)[1].strip()
    return "?"


# --- verifica ------------------------------------------------------------------
def verifica(caso_o_dir, controlla_file=True):
    """Controlla catena, firme, impronte dei file e marche.
    Ritorna {"ok", "voci", "problemi": [(n, codice, testo)], "attesa": [n]}."""
    d = caso_o_dir if isinstance(caso_o_dir, str) else caso_o_dir.dir
    pub = os.path.join(d, CHIAVE_PUB)
    problemi, prev = [], "0" * 64
    elenco = voci(d)
    for i, v in enumerate(elenco, 1):
        if v.get("n") != i:
            problemi.append((i, "numero", "numerazione interrotta (attesa %d, trovata %s)" % (i, v.get("n"))))
        if v.get("prev") != prev:
            problemi.append((i, "catena", "la voce non continua la precedente (riga tolta o cambiata)"))
        h = hashlib.sha256(_canonico(v)).hexdigest()
        if h != v.get("hash"):
            problemi.append((i, "impronta", "contenuto della voce modificato"))
        if not _verifica_firma(v.get("hash", "").encode(), v.get("firma", ""), pub):
            problemi.append((i, "firma", "firma mancante o non valida"))
        if controlla_file:
            for fv in v.get("file", []):
                p = os.path.join(d, fv["nome"])
                if not os.path.isfile(p):
                    problemi.append((i, "file", "file mancante: %s" % fv["nome"]))
                elif sha256_file(p) != fv["sha256"]:
                    problemi.append((i, "file", "file modificato: %s" % fv["nome"]))
        mf = os.path.join(d, MARCHE, "%06d.tsr" % i)
        if os.path.isfile(mf):
            if not marca_di(mf, v.get("hash", "")):
                problemi.append((i, "marca", "la marca temporale non corrisponde alla voce"))
        prev = v.get("hash", "")
    meta = {}
    try:
        meta = json.load(open(os.path.join(d, "caso.json"), encoding="utf-8"))
    except (OSError, ValueError):
        pass
    attesa = []
    if (meta.get("certificabile") or {}).get("tsa"):
        attesa = [v["n"] for v in elenco if not os.path.isfile(os.path.join(d, MARCHE, "%06d.tsr" % v["n"]))]
    # righe del registro semplice dopo l'apertura che non sono nella catena
    try:
        n_log = sum(1 for r in open(os.path.join(d, "catena-di-custodia.log"), encoding="utf-8") if r.strip())
    except OSError:
        n_log = 0
    if meta.get("certificabile") and n_log > len(elenco):
        problemi.append((0, "mancanti", "%d passi del registro non sono nella catena certificata"
                         % (n_log - len(elenco))))
    return {"ok": not problemi, "voci": len(elenco), "problemi": problemi, "attesa": attesa}


# --- sigilli, foto e consegne ------------------------------------------------------
def _copia_dentro(caso, sorgenti, sotto):
    dest = os.path.join(caso.dir, "certificazione", sotto)
    os.makedirs(dest, exist_ok=True)
    fuori = []
    for s in sorgenti or []:
        nome = os.path.basename(s)
        p = os.path.join(dest, nome)
        if os.path.exists(p):
            base, est = os.path.splitext(nome)
            p = os.path.join(dest, "%s-%s%s" % (base, time.strftime("%H%M%S"), est))
        shutil.copy2(s, p)
        os.chmod(p, 0o400)
        fuori.append(p)
    return fuori


def sigillo(caso, reperto, numero, foto=None, note=""):
    """Sigillo apposto su un reperto, con le foto (copiate nel caso, sola
    lettura, impronta nella voce)."""
    copie = _copia_dentro(caso, foto, "foto")
    caso.registra("SIGILLO", "reperto=%s sigillo=%s foto=%d note=%s"
                  % (reperto, numero, len(copie), note or "-"), file=copie)
    return copie


def consegna(caso, da, a, reperti, motivo="", lingua=None):
    """Passaggio di mano. Scrive la ricevuta HTML da stampare e firmare a mano
    (la scansione firmata si allega dopo con allega())."""
    from nxs_case import verbale
    p = verbale.ricevuta(caso, da, a, reperti, motivo, lingua)
    caso.registra("CONSEGNA", "da=%s a=%s reperti=%s motivo=%s"
                  % (da, a, "; ".join(reperti), motivo or "-"), file=[p])
    return p


def allega(caso, percorso, descrizione=""):
    copie = _copia_dentro(caso, [percorso], "allegati")
    caso.registra("ALLEGATO", "file=%s descrizione=%s" % (os.path.basename(copie[0]), descrizione or "-"),
                  file=copie)
    return copie[0]


# --- caso collegato (da un caso di lavoro) ----------------------------------------------
def collegato(caso_lavoro, base, nome, operatore, riferimento="", **dati):
    """Nuovo caso certificabile in cui il caso di lavoro entra come «attivita'
    preliminare documentata» (copia in sola lettura + manifesto)."""
    from nxs_case import model
    nuovo = model.Caso.crea(base, nome, operatore, riferimento,
                            "collegato a %s" % caso_lavoro.meta.get("nome", ""),
                            certificabile=True, **dati)
    dest = os.path.join(nuovo.dir, "preliminare", os.path.basename(caso_lavoro.dir))
    shutil.copytree(caso_lavoro.dir, dest, symlinks=True)
    righe = []
    for radice, _dirs, files in os.walk(dest):
        for f in sorted(files):
            p = os.path.join(radice, f)
            if os.path.islink(p):
                continue
            righe.append("%s  %s" % (sha256_file(p), os.path.relpath(p, nuovo.dir)))
            os.chmod(p, 0o444)
    man = os.path.join(nuovo.dir, "preliminare", "manifesto-preliminare.sha256")
    with open(man, "w", encoding="utf-8") as f:
        f.write("\n".join(righe) + "\n")
    os.chmod(man, 0o444)
    nuovo.registra("ATTIVITA' PRELIMINARE DOCUMENTATA",
                   "caso=%s aperto=%s file=%d (documentata, NON certificata)"
                   % (caso_lavoro.meta.get("nome", ""), caso_lavoro.meta.get("aperto", "-"), len(righe)),
                   file=[man])
    try:
        caso_lavoro.registra("PORTATO IN UN CASO CERTIFICABILE", nuovo.dir)
    except Exception:                                   # noqa: BLE001
        pass
    return nuovo


# --- manifesto e pacchetto ------------------------------------------------------------
def manifesto(caso):
    """Scrive manifesto.sha256 (tutti i file del caso) + manifesto.sig."""
    righe = []
    for radice, dirs, files in os.walk(caso.dir):
        dirs[:] = sorted(x for x in dirs if x != "__pycache__")
        for f in sorted(files):
            p = os.path.join(radice, f)
            rel = os.path.relpath(p, caso.dir)
            if rel in _FUORI_MANIFESTO or os.path.islink(p):
                continue
            righe.append("%s  %s" % (sha256_file(p), rel))
    m = os.path.join(caso.dir, "manifesto.sha256")
    dati = ("\n".join(righe) + "\n").encode("utf-8")
    with open(m, "wb") as f:
        f.write(dati)
    firma = _firma(dati)
    with open(os.path.join(caso.dir, "manifesto.sig"), "wb") as f:
        f.write(base64.b64decode(firma) if firma else b"")
    return m, len(righe)


_COME_VERIFICARE = """COME VERIFICARE QUESTO PACCHETTO (senza NexusSec)
=================================================

Servono: sha256sum e OpenSSL 3 (per le firme Ed25519). Per la catena anche
Python 3 (solo libreria standard).

1) Firma del manifesto (elenco delle impronte di tutti i file del caso):

   openssl pkeyutl -verify -pubin -inkey chiave-pubblica-postazione.pem \\
       -rawin -in manifesto.sha256 -sigfile manifesto.sig

   Deve rispondere: Signature Verified Successfully

2) Impronte dei file presenti nel pacchetto:

   sha256sum -c --ignore-missing manifesto.sha256

   I file grandi (immagini dei dischi) non sono nel pacchetto: la loro
   impronta e' nel manifesto e nella catena; si controllano dove sono
   custoditi con lo stesso comando, o con ewfverify per le immagini E01.

3) Catena di custodia (ogni voce contiene l'impronta della precedente ed e'
   firmata):

   python3 verifica-catena.py

4) Marche temporali RFC 3161 (cartella marche/, una per voce, 000001.tsr = voce 1):

   openssl ts -reply -in marche/000001.tsr -text
   openssl ts -verify -digest <hash della voce> -in marche/000001.tsr \\
       -CAfile <certificato CA della TSA, dal sito della TSA>

Chiave della postazione: %s
Pacchetto creato: %s

NexusSec aiuta a rispettare ISO/IEC 27037 e L. 48/2008; la validita' come
prova e' valutata dal giudice.
"""

_VERIFICA_CATENA_PY = r'''#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
# Verifica autonoma della catena certificata: solo libreria standard + openssl.
import base64, hashlib, json, os, subprocess, sys, tempfile
d = os.path.dirname(os.path.abspath(__file__))
pub = os.path.join(d, "chiave-pubblica-postazione.pem")
prev, errori, n = "0" * 64, 0, 0
for n, riga in enumerate(open(os.path.join(d, "catena-certificata.jsonl"), encoding="utf-8"), 1):
    v = json.loads(riga)
    c = json.dumps({k: v[k] for k in v if k not in ("hash", "firma")}, sort_keys=True,
                   separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ok = v["prev"] == prev and hashlib.sha256(c).hexdigest() == v["hash"]
    with tempfile.TemporaryDirectory() as t:
        open(os.path.join(t, "d"), "wb").write(v["hash"].encode())
        open(os.path.join(t, "s"), "wb").write(base64.b64decode(v.get("firma") or ""))
        f = subprocess.run(["openssl", "pkeyutl", "-verify", "-pubin", "-inkey", pub, "-rawin",
                            "-in", os.path.join(t, "d"), "-sigfile", os.path.join(t, "s")],
                           capture_output=True).returncode == 0
    stato = "OK" if ok and f else "ERRORE"
    errori += stato != "OK"
    print("%4d  %s  %s  %s" % (n, v["utc"], stato, v["azione"]))
    prev = v["hash"]
print("\nVoci: %d  Errori: %d  ->  %s" % (n, errori, "CATENA INTEGRA" if not errori else "CATENA NON INTEGRA"))
sys.exit(1 if errori else 0)
'''


def pacchetto(caso, dest=None, lingua=None):
    """Zip per il perito. Ritorna (percorso, esclusi_per_dimensione)."""
    from nxs_case import verbale
    v = verbale.salva(caso, lingua)
    caso.registra("VERBALE GENERATO", os.path.basename(v), file=[v])
    man, n = manifesto(caso)
    _priv, pub = _chiave()
    dest = dest or os.path.join(caso.dir, "pacchetto-%s.zip" % time.strftime("%Y%m%d-%H%M%S"))
    esclusi = []
    with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as z:
        for radice, dirs, files in os.walk(caso.dir):
            dirs[:] = sorted(x for x in dirs if x != "__pycache__")
            for f in sorted(files):
                p = os.path.join(radice, f)
                rel = os.path.relpath(p, caso.dir)
                if os.path.abspath(p) == os.path.abspath(dest) or rel.startswith("pacchetto-"):
                    continue
                if os.path.islink(p):
                    continue
                if os.path.getsize(p) > MAX_IN_PACCHETTO:
                    esclusi.append(rel)
                    continue
                z.write(p, rel)
        z.writestr("COME-VERIFICARE.txt", _COME_VERIFICARE % (impronta_chiave(pub), ora_utc()))
        info = zipfile.ZipInfo("verifica-catena.py")
        info.external_attr = (stat.S_IFREG | 0o755) << 16
        z.writestr(info, _VERIFICA_CATENA_PY)
    caso.registra("PACCHETTO CREATO", "file=%s voci_manifesto=%d esclusi_per_dimensione=%d sha256=%s"
                  % (os.path.basename(dest), n, len(esclusi), sha256_file(dest)))
    return dest, esclusi
