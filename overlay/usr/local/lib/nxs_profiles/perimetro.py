# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Perimetro autorizzato - gli strumenti restano dentro l'incarico.

Impostazione (Centro di Controllo -> Perimetro autorizzato, o nxs-perimetro):
  limite     "nessuno"   = nessun limite (come prima)
             "perimetro" = gli strumenti di rete partono solo verso bersagli
                           dentro il perimetro, nel periodo e nell'orario
  limite_ia  stessa scelta, a parte, per i comandi proposti dall'IA

Il perimetro: reti (CIDR o IP), domini (con i sottodomini), esclusioni (che
vincono sempre), periodo dal/al, fascia oraria, dati dell'incarico (committente,
chi autorizza, riferimento). Salvarlo scrive nel registro degli incarichi la
sua impronta: si puo' dimostrare quale perimetro valeva in un certo momento.

Dove vale: nxs-tool launch (menu, shim del terminale), pacchetti Kali, comandi
dell'IA e - con il limite acceso - i comandi digitati in terminale per gli
strumenti di rete del catalogo (cartella "guardia" in testa al PATH, rigenerata
da `aggiorna_guardia`). Un programma lanciato col percorso completo non passa
di qui: il perimetro e' una protezione dagli errori, non una gabbia.

Solo stdlib, nessuna GUI. Mai eccezioni verso chi chiama per un perimetro
illeggibile: si comporta come "nessun limite" e lo dice.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import ipaddress
import json
import os
import re
import shlex
from pathlib import Path
from urllib.parse import urlsplit

CONF_DIR = Path(os.environ.get("NXS_CONF_DIR") or os.path.expanduser("~/.config/nxs"))
FILE = CONF_DIR / "perimetro.json"       # senza pratica aperta (vedi _file)


def _file():
    """Con una pratica aperta vale il SUO perimetro (nxs_pratiche)."""
    try:
        from nxs_pratiche import corrente
        return corrente.perimetro_file()
    except Exception:                                   # noqa: BLE001
        return FILE
GUARDIA = Path(os.environ.get("NXS_PERIMETRO_GUARDIA")
               or os.path.expanduser("~/.cache/nxs/perimetro-guardia"))
REPO = os.environ.get("NXS_REPO_JSON") or "/usr/local/share/nexussec/repo.json"

LIMITI = ("nessuno", "perimetro")
# categorie del catalogo che parlano con altri computer: in terminale passano
# dalla guardia quando il limite e' acceso
CATEGORIE_RETE = ("recon", "web", "vuln", "exploit", "pivoting", "bruteforce",
                  "password", "wireless", "sniffing", "osint")

VUOTO = {
    "limite": "nessuno", "limite_ia": "nessuno",
    "incarico": "", "committente": "", "autorizzato_da": "", "riferimento": "",
    "reti": [], "domini": [], "esclusi": [],
    "dal": "", "al": "", "orario": "",
}

# estensioni di file che sembrano domini (nmap.xml, lista.txt, regole.yar...)
_EST_FILE = set("""txt xml json jsonl ndjson csv tsv lst list log out gnmap nmap html htm py sh pl rb
js php conf cfg ini yaml yml md gz zip tar tgz xz bz2 7z rar pcap pcapng cap png jpg jpeg
gif bmp pdf doc docx xls xlsx nse rc yar yara rules bin exe dll so img iso e01 raw dd mem
db sqlite key pem crt cer der p12 pfx hash hashes pot dic wordlist ovpn kdbx apk jar war
ps1 bat cmd vbs lua go rs c h cpp java class sql bak tmp old new orig swp""".split())
_DOMINIO = re.compile(r"^(?=.{1,253}\.?$)(?:[a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9])?\.)+"
                      r"[a-z][a-z0-9-]{1,62}\.?$", re.I)
_RANGE4 = re.compile(r"^(\d{1,3}(?:\.\d{1,3}){3})-(\d{1,3}(?:\.\d{1,3}){3}|\d{1,3})$")
_OPZ_FILE = {"-iL", "--input-file", "-l", "--list", "-list", "-H", "--hosts-file",
             "-T", "--targets", "-hL"}
_MAX_RIGHE = 20000
# opzioni con cui il comando stesso ESCLUDE indirizzi (nmap, masscan, naabu...)
_OPZ_ESCLUDI = {"--exclude", "--exclude-hosts", "--excludefile", "-eh", "-exclude-hosts"}


# --------------------------------------------------------------- lettura/scrittura
def carica():
    d = dict(VUOTO)
    try:
        dati = json.loads(_file().read_text(encoding="utf-8"))
        if isinstance(dati, dict):
            d.update({k: v for k, v in dati.items() if k in VUOTO})
    except (OSError, ValueError):
        pass
    for k in ("reti", "domini", "esclusi"):
        if not isinstance(d[k], list):
            d[k] = [x for x in re.split(r"[\s,;]+", str(d[k])) if x]
    for k in ("limite", "limite_ia"):
        if d[k] not in LIMITI:
            d[k] = "nessuno"
    return d


def impronta(d):
    canon = {k: d.get(k, VUOTO[k]) for k in sorted(VUOTO)}
    return hashlib.sha256(json.dumps(canon, sort_keys=True, ensure_ascii=False)
                          .encode()).hexdigest()


def problemi(d):
    """Errori di compilazione del perimetro (lista di frasi, vuota = ok)."""
    err = []
    for r in d.get("reti", []):
        try:
            _rete(r)
        except ValueError:
            err.append("rete non valida: %s" % r)
    for x in d.get("esclusi", []):
        if _norm_dominio(x) is None:
            try:
                _rete(x)
            except ValueError:
                err.append("esclusione non valida: %s" % x)
    for dm in d.get("domini", []):
        if _norm_dominio(dm) is None:
            err.append("dominio non valido: %s" % dm)
    for k in ("dal", "al"):
        if d.get(k) and _data(d[k]) is None:
            err.append("data non valida (%s): %s" % (k, d[k]))
    if d.get("orario") and _fascia(d["orario"]) is None:
        err.append("orario non valido: %s (es. 09:00-18:00)" % d["orario"])
    return err


def salva(d):
    """Salva il perimetro e ne scrive l'impronta nel registro degli incarichi."""
    pulito = dict(VUOTO)
    pulito.update({k: d.get(k, VUOTO[k]) for k in VUOTO})
    for k in ("reti", "domini", "esclusi"):
        v = pulito[k]
        if isinstance(v, str):
            v = re.split(r"[\s,;]+", v)
        pulito[k] = [x.strip() for x in v if x and x.strip()]
    err = problemi(pulito)
    if err:
        raise ValueError("; ".join(err))
    dest = _file()
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".tmp")
    tmp.write_text(json.dumps(pulito, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, dest)
    _registro("perimetro-impostato", limite=pulito["limite"], limite_ia=pulito["limite_ia"],
              incarico=pulito["incarico"], committente=pulito["committente"],
              autorizzato_da=pulito["autorizzato_da"], riferimento=pulito["riferimento"],
              reti=pulito["reti"], domini=pulito["domini"], esclusi=pulito["esclusi"],
              dal=pulito["dal"], al=pulito["al"], orario=pulito["orario"],
              impronta=impronta(pulito))
    try:
        aggiorna_guardia(pulito)
    except OSError:
        pass
    return pulito


def _registro(evento, **dati):
    try:
        from nxs_profiles import registro
        registro.annota(evento, **dati)
    except Exception:                                   # noqa: BLE001
        pass


# --------------------------------------------------------------- bersagli
def _rete(s):
    return ipaddress.ip_network(s.strip(), strict=False)


def _norm_dominio(s):
    s = s.strip().lower().rstrip(".")
    if s.startswith("*."):
        s = s[2:]
    return s if _DOMINIO.match(s) else None


def _e_file(tok):
    if os.path.exists(tok):
        return True
    est = tok.rsplit(".", 1)[-1].lower()
    return est in _EST_FILE


def _da_token(tok):
    """Bersagli riconosciuti in una parola: lista di (tipo, valore, testo)."""
    out = []
    tok = tok.strip().strip("'\"[](){}<>")
    if not tok or tok.startswith("-") and "=" not in tok:
        return out
    if "=" in tok and tok.startswith("-"):           # --url=https://x
        tok = tok.split("=", 1)[1]
    for parte in tok.split(","):
        parte = parte.strip()
        if not parte:
            continue
        if "://" in parte:
            try:
                h = urlsplit(parte).hostname or ""
            except ValueError:
                h = ""
            if h:
                out += _da_token(h)
            continue
        if "@" in parte and not parte.startswith("@"):  # utente@host (ssh), mail
            parte = parte.rsplit("@", 1)[1]
        m = _RANGE4.match(parte)
        if m:
            a = m.group(1)
            b = m.group(2) if "." in m.group(2) else a.rsplit(".", 1)[0] + "." + m.group(2)
            try:
                out.append(("intervallo", (ipaddress.ip_address(a), ipaddress.ip_address(b)), parte))
            except ValueError:
                pass
            continue
        try:
            out.append(("ip", ipaddress.ip_address(parte), parte))
            continue
        except ValueError:
            pass
        if "/" in parte:
            try:
                out.append(("rete", _rete(parte), parte))
                continue
            except ValueError:
                pass
        hp = re.match(r"^(\d{1,3}(?:\.\d{1,3}){3}):\d{1,5}$", parte)
        if hp:
            out += _da_token(hp.group(1))
            continue
        hd = re.match(r"^([^:/]+):\d{1,5}(/.*)?$", parte)
        if hd:
            parte = hd.group(1)
        dm = _norm_dominio(parte)
        if dm and not _e_file(parte):
            out.append(("dominio", dm, parte))
    return out


def bersagli(argomenti):
    """Bersagli di rete presenti negli argomenti (stringa o lista)."""
    if isinstance(argomenti, str):
        try:
            argomenti = shlex.split(argomenti)
        except ValueError:
            argomenti = argomenti.split()
    out, salta = [], False
    for i, tok in enumerate(argomenti):
        if salta:
            salta = False
            continue
        if tok in _OPZ_ESCLUDI:
            salta = True
            continue
        if tok.split("=", 1)[0] in _OPZ_ESCLUDI:
            continue
        if tok in _OPZ_FILE and i + 1 < len(argomenti):
            out += _da_file(argomenti[i + 1])
            salta = True
            continue
        if tok.startswith("-iL") and len(tok) > 3:
            out += _da_file(tok[3:].lstrip("="))
            continue
        out += _da_token(tok)
    visti, unici = set(), []
    for b in out:
        k = (b[0], str(b[1]))
        if k not in visti:
            visti.add(k)
            unici.append(b)
    return unici


def esclusioni_comando(argomenti):
    """Indirizzi/reti che il comando stesso esclude (--exclude A,B / --excludefile F)."""
    if isinstance(argomenti, str):
        try:
            argomenti = shlex.split(argomenti)
        except ValueError:
            argomenti = argomenti.split()
    out = []
    for i, tok in enumerate(argomenti):
        chiave, _, valore = tok.partition("=")
        if chiave not in _OPZ_ESCLUDI:
            continue
        if not valore and i + 1 < len(argomenti):
            valore = argomenti[i + 1]
        if chiave == "--excludefile":
            out += _da_file(valore)
        else:
            out += _da_token(valore)
    return out


def _da_file(percorso):
    out = []
    try:
        with open(os.path.expanduser(percorso), encoding="utf-8", errors="replace") as f:
            for n, riga in enumerate(f):
                if n >= _MAX_RIGHE:
                    break
                for tok in riga.split():
                    if not tok.startswith("#"):
                        out += _da_token(tok)
    except OSError:
        pass
    return out


# --------------------------------------------------------------- tempo
def _data(s):
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return _dt.datetime.strptime(s.strip(), fmt).date()
        except ValueError:
            continue
    return None


def _fascia(s):
    m = re.match(r"^\s*(\d{1,2})[:.](\d{2})\s*-\s*(\d{1,2})[:.](\d{2})\s*$", s or "")
    if not m:
        return None
    a = _dt.time(int(m.group(1)) % 24, int(m.group(2)))
    b = _dt.time(int(m.group(3)) % 24, int(m.group(4)))
    return a, b


def fuori_tempo(d, ora=None):
    """Frase se adesso e' fuori dal periodo o dalla fascia oraria, altrimenti ''."""
    ora = ora or _dt.datetime.now()
    dal, al = _data(d.get("dal", "")), _data(d.get("al", ""))
    if dal and ora.date() < dal:
        return "l'incarico inizia il %s" % dal.strftime("%d/%m/%Y")
    if al and ora.date() > al:
        return "l'incarico e' finito il %s" % al.strftime("%d/%m/%Y")
    f = _fascia(d.get("orario", ""))
    if f:
        a, b = f
        t = ora.time()
        dentro = (a <= t <= b) if a <= b else (t >= a or t <= b)
        if not dentro:
            return "fuori dalla fascia oraria autorizzata (%s)" % d["orario"]
    return ""


# --------------------------------------------------------------- verifica
def _locale(b):
    tipo, v, _ = b
    if tipo == "ip":
        return v.is_loopback
    if tipo == "rete":
        return v.network_address.is_loopback and v.broadcast_address.is_loopback
    if tipo == "dominio":
        return v in ("localhost", "localhost.localdomain") or v.endswith(".localhost")
    return False


def _dentro_reti(b, reti):
    tipo, v, _ = b
    for r in reti:
        if tipo == "ip" and v.version == r.version and v in r:
            return True
        if tipo == "rete" and v.version == r.version and v.subnet_of(r):
            return True
        if tipo == "intervallo" and v[0].version == r.version and v[0] in r and v[1] in r:
            return True
    return False


def _tocca(b, rete_o_dom):
    tipo, v, _ = b
    if isinstance(rete_o_dom, str):
        return tipo == "dominio" and (v == rete_o_dom or v.endswith("." + rete_o_dom))
    r = rete_o_dom
    if tipo == "ip":
        return v.version == r.version and v in r
    if tipo == "rete":
        return v.version == r.version and v.overlaps(r)
    if tipo == "intervallo":
        return v[0].version == r.version and (v[0] in r or v[1] in r or
                                              (v[0] <= r.network_address and v[1] >= r.broadcast_address))
    return False


def _breve(rete):
    return str(rete.network_address) if rete.num_addresses == 1 else str(rete)


def _copre(b, rete):
    """Il bersaglio b (dal comando) copre tutta la rete esclusa?"""
    tipo, v, _ = b
    if tipo == "ip":
        return rete.num_addresses == 1 and v == rete.network_address
    if tipo == "rete":
        return v.version == rete.version and rete.subnet_of(v)
    if tipo == "intervallo":
        return v[0] <= rete.network_address and v[1] >= rete.broadcast_address
    return False


def verifica(argomenti, per="strumento", dati=None, ora=None):
    """Decide se un comando puo' partire.
    Ritorna dict: ok, controllato, limite, bersagli [(testo, ok, motivo)], motivi."""
    d = dati or carica()
    limite = d["limite_ia"] if per == "ia" else d["limite"]
    trovati = bersagli(argomenti)
    esito = {"ok": True, "controllato": limite == "perimetro", "limite": limite,
             "bersagli": [], "motivi": []}
    if limite != "perimetro":
        esito["bersagli"] = [(b[2], True, "") for b in trovati]
        return esito
    reti, esclusi_r, esclusi_d, domini = [], [], [], []
    for r in d["reti"]:
        try:
            reti.append(_rete(r))
        except ValueError:
            pass
    for x in d["esclusi"]:
        dm = _norm_dominio(x)
        if dm and not re.match(r"^[\d.]+$", x):
            esclusi_d.append(dm)
        else:
            try:
                esclusi_r.append(_rete(x))
            except ValueError:
                pass
    domini = [x for x in (_norm_dominio(y) for y in d["domini"]) if x]
    t = fuori_tempo(d, ora) if trovati else ""
    for b in trovati:
        if _locale(b):
            esito["bersagli"].append((b[2], True, "questo computer"))
            continue
        motivo = ""
        toccati = [x for x in esclusi_r + esclusi_d if _tocca(b, x)]
        if toccati and b[0] in ("rete", "intervallo"):
            # una rete che CONTIENE indirizzi esclusi va bene solo se il comando
            # li esclude a sua volta (es. nmap --exclude)
            cmd_escl = esclusioni_comando(argomenti)
            scoperti = [x for x in toccati if not isinstance(x, str) and
                        not any(_copre(c, x) for c in cmd_escl)]
            if scoperti:
                motivo = ("contiene indirizzi esclusi (%s): toglili dal comando, "
                          "es. --exclude %s" % (", ".join(map(_breve, scoperti)),
                                                ",".join(map(_breve, scoperti))))
            elif not _dentro_reti(b, reti):
                motivo = "indirizzo fuori dalle reti autorizzate"
        elif toccati:
            motivo = "escluso espressamente dal perimetro"
        elif b[0] == "dominio":
            if not any(_tocca(b, dm) for dm in domini):
                motivo = "dominio fuori dal perimetro"
        elif not _dentro_reti(b, reti):
            motivo = "indirizzo fuori dalle reti autorizzate"
        if not motivo and t:
            motivo = t
        esito["bersagli"].append((b[2], not motivo, motivo))
        if motivo:
            esito["ok"] = False
            esito["motivi"].append("%s: %s" % (b[2], motivo))
    return esito


def controlla(strumento, argomenti, per="strumento", log=print):
    """Usato prima di un lancio. True = si parte. Se blocca lo scrive nel
    registro e spiega cosa fare. Mai eccezioni."""
    try:
        e = verifica(argomenti, per)
    except Exception as ex:                             # noqa: BLE001
        log("[!] perimetro non verificabile (%s): procedo senza limite." % ex)
        return True
    if e["ok"]:
        return True
    cmd = argomenti if isinstance(argomenti, str) else " ".join(shlex.quote(a) for a in argomenti)
    _registro("fuori-perimetro", strumento=strumento, comando=cmd, origine=per,
              motivi=e["motivi"], impronta_perimetro=impronta(carica()))
    log("[!] BLOCCATO: fuori dal perimetro autorizzato.")
    for m in e["motivi"]:
        log("    - " + m)
    log("    Il perimetro si cambia da Centro di Controllo -> Perimetro autorizzato")
    log("    (oppure: nxs-perimetro stato). Con «Nessun limite» non si blocca nulla.")
    return False


# --------------------------------------------------------------- guardia del terminale
def _strumenti_rete():
    try:
        dati = json.load(open(REPO, encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    tools = dati.get("tools", dati)
    nomi = {}
    for tid, info in tools.items():
        if isinstance(info, dict) and info.get("category") in CATEGORIE_RETE:
            for n in {tid, info.get("bin") or tid}:
                if n and "/" not in n and re.match(r"^[A-Za-z0-9._+-]+$", n):
                    nomi[n] = tid
    return nomi


def _pratica_aperta():
    try:
        from nxs_pratiche import corrente
        return corrente.aperta()
    except Exception:                                   # noqa: BLE001
        return None


def aggiorna_guardia(d=None):
    """Cartella in testa al PATH con un piccolo script per ogni strumento di
    rete del catalogo. Attiva se il limite e' acceso OPPURE se c'e' una
    pratica aperta: lo script passa da `nxs-perimetro esegui`, che controlla
    il perimetro (blocca solo col limite acceso) e, con una pratica aperta,
    annota il lancio nel SUO registro (comando, esito, file prodotti).
    Senza limite e senza pratica la cartella si svuota (come prima)."""
    d = d or carica()
    GUARDIA.mkdir(parents=True, exist_ok=True)
    c_erano = False
    for p in GUARDIA.iterdir():
        if p.is_file():
            p.unlink()
            c_erano = True
    attiva = d["limite"] == "perimetro" or bool(_pratica_aperta())
    # Spenta: se prima c'erano dei controlli, al loro posto restano semplici
    # passaggi al programma vero. Le shell gia' aperte si ricordano il percorso
    # (hash): cancellarli darebbe "File o directory non esistente".
    if not attiva and not c_erano:
        return 0
    n = 0
    for nome, tid in _strumenti_rete().items():
        p = GUARDIA / nome
        if attiva:
            corpo = "exec nxs-perimetro esegui %s -- \"$@\"\n" % shlex.quote(nome)
        else:
            corpo = ("P=$(printf '%%s' \"$PATH\" | tr ':' '\\n' | grep -v -e '/perimetro-guardia' -e '^/run/nxs-shims' | paste -sd: -)\n"
                     "R=$(PATH=\"$P\" command -v %s 2>/dev/null)\n"
                     "[ -n \"$R\" ] && exec \"$R\" \"$@\"\n"
                     "[ -x /run/nxs-shims/%s ] && exec /run/nxs-shims/%s \"$@\"\n"
                     "echo \"%s: non installato\" >&2; exit 127\n"
                     % (shlex.quote(nome), nome, nome, nome))
        p.write_text("#!/bin/sh\n# Guardia del perimetro e della pratica (NexusSec): "
                     "generata, non modificare.\n" + corpo, encoding="utf-8")
        os.chmod(p, 0o755)
        n += 1
    return n if attiva else 0


def _vero(nome):
    """Il programma vero: nel PATH SENZA la guardia e senza gli shim."""
    import shutil
    parti = [x for x in os.environ.get("PATH", "").split(":")
             if x and "/perimetro-guardia" not in x and not x.startswith("/run/nxs-shims")]
    return shutil.which(nome, path=":".join(parti))


def esegui(nome, argomenti):
    """Lancio dal terminale attraverso la guardia. Ritorna il codice d'uscita.
    - programma vero non installato -> shim del catalogo (nxs-tool launch fa
      gia' perimetro e registro: qui solo il controllo, niente doppioni);
    - pratica aperta -> lancio annotato nel registro della pratica;
    - altrimenti -> exec diretto, come prima."""
    import signal
    import subprocess
    import sys
    if not controlla(nome, argomenti, log=lambda *a: print(*a, file=sys.stderr)):
        return 126
    vero = _vero(nome)
    if not vero:
        shim = "/run/nxs-shims/" + nome
        if os.access(shim, os.X_OK):
            os.execv(shim, [shim] + list(argomenti))
        print("%s: non installato" % nome, file=sys.stderr)
        return 127
    if not _pratica_aperta():
        os.execv(vero, [nome] + list(argomenti))
    try:
        from nxs_profiles import registro
        reg = registro.Lancio(nome, " ".join(shlex.quote(a) for a in argomenti),
                              "terminale", origine="terminale")
    except Exception:                                   # noqa: BLE001
        os.execv(vero, [nome] + list(argomenti))
    # Ctrl+C va al programma, non a questo intermediario (che deve annotare la fine)
    vecchio = signal.signal(signal.SIGINT, signal.SIG_IGN)
    with reg:
        try:
            rc = subprocess.call([vero] + list(argomenti), executable=vero,
                                 preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
        except OSError as e:
            print("%s: %s" % (nome, e), file=sys.stderr)
            rc = 126
        reg.rc = rc
    signal.signal(signal.SIGINT, vecchio)
    return 128 - rc if rc < 0 else rc
