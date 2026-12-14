# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Fase 2 - esecuzione CONFERMATA dei comandi proposti dall'agente.

Regole ferme (distro di sicurezza):
- L'agente non esegue nulla da solo. L'utente vede il comando ESATTO e preme
  «Esegui» (o conferma s/N nella chat da terminale).
- Modalita' (config.modo_esecuzione): «spenta» (predefinita, solo consigli),
  «perimetro» (solo comandi locali o verso il perimetro della pratica aperta /
  quello generale), «libera» (anche fuori perimetro e senza pratica).
- In OGNI modalita': blocklist di comandi distruttivi + rispetto del profilo
  (Forensics: nessuna scrittura su disco), registro e audit.
- Dove gira:
  * un comando SEMPLICE di uno strumento del catalogo -> come dal menu
    (isolation.build_cmd: container/Kali/sandbox dello strumento), nella
    cartella dei risultati (pratica aperta o ~/NexusSec-loot);
  * tutto il resto (pipe, comandi generici) -> `nxs-ai-sandbox` (root in sola
    lettura, home isolata, scrivibile solo la cartella dei risultati, rete
    solo se serve).
  L'uscita si salva in <risultati>/ia/ e il lancio entra nel registro
  (origine «ia») con i file prodotti: cosi' arriva a relazione e mappa.
"""
from __future__ import annotations

import datetime as _dt
import os
import re
import shlex
import signal
import subprocess
import sys
import threading
import time

from . import config

sys.path.insert(0, "/usr/local/lib")

# --- comandi/pattern SEMPRE bloccati (rete di sicurezza oltre alla conferma) ---
_DANGER = [re.compile(p, re.I) for p in [
    r"\brm\s+-\w*[rf]", r"\bmkfs\b", r"\bwipefs\b", r"\bshred\b",
    r"\bdd\b", r"\bof\s*=\s*/dev/", r">\s*/dev/(sd|nvme|mmc|vd|mapper)",
    r"\bfdisk\b", r"\bsfdisk\b", r"\bparted\b", r"\bsgdisk\b",
    r"\bcryptsetup\b.*\b(luksFormat|erase|luksKillSlot)",
    r"\bchmod\s+-R\s+0*777\s+/", r"\bchown\s+-R\b.*\s+/\s*$",
    r":\s*\(\s*\)\s*\{", r"\bmkfs\.", r"\bblkdiscard\b",
    r"\b(halt|poweroff|reboot|init\s+0|shutdown)\b",
    r"\bmv\b.*\s+/(bin|sbin|etc|usr|boot|lib)\b",
    r"/dev/(sd|nvme|mmc|vd)[a-z0-9]*",   # riferimenti a dischi reali
    r"\bnxs-panic\b", r"\bnxs-cancella-disco\b", r"\bhdparm\b.*--security", r"\bnvme\s+(format|sanitize)\b",
]]

# tool che richiedono rete: la sandbox va aperta con --net (mostrato all'utente)
_NET = {
    "nmap", "masscan", "naabu", "rustscan", "httpx", "curl", "wget", "dig",
    "host", "nslookup", "whois", "ping", "fping", "hping3", "nc", "ncat",
    "netcat", "socat", "ssh", "scp", "ftp", "telnet", "nikto", "ffuf",
    "gobuster", "feroxbuster", "dirb", "sqlmap", "wpscan", "amass", "subfinder",
    "theharvester", "gau", "waybackurls", "uncover", "tlsx", "katana",
    "dnsx", "dnsrecon", "fierce", "arp-scan", "netdiscover", "smbclient",
    "enum4linux", "crackmapexec", "nxc", "tor", "proxychains", "torsocks",
    "git", "pip", "pip3", "apk", "wpscan", "nuclei", "interactsh-client",
    "hydra", "medusa", "whatweb", "wafw00f", "sslscan", "testssl.sh", "testssl",
}
_SPECIALI = re.compile(r"[|;&<>`$()]")     # comando non "semplice"


def extract_commands(reply: str) -> list[str]:
    """Estrae i comandi dai blocchi ``` della risposta (una riga = un comando;
    scarta commenti, prompt e righe vuote)."""
    cmds: list[str] = []
    for block in re.findall(r"```[a-zA-Z0-9]*\n(.*?)```", reply, re.S):
        for line in block.splitlines():
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            s = re.sub(r"^\$\s+", "", s)        # togli prompt "$ "
            s = re.sub(r"^(nexus@\S+[:~][^\$#]*[\$#]\s+)", "", s)
            if s:
                cmds.append(s)
    # dedup mantenendo l'ordine
    seen, out = set(), []
    for c in cmds:
        if c not in seen:
            seen.add(c); out.append(c)
    return out


def _active_profile() -> str:
    try:
        from nxs_profiles import model
        return model.current_profile()
    except Exception:                          # noqa: BLE001
        return "base"


def _programmi(cmd: str) -> set[str]:
    """Nomi dei programmi richiamati (primo token di ogni pezzo della pipe)."""
    out = set()
    for pezzo in re.split(r"\|\||&&|[|;&]", cmd):
        tok = pezzo.strip().split()
        while tok and re.match(r"^\w+=", tok[0]):      # VAR=valore comando
            tok = tok[1:]
        if tok:
            out.add(re.sub(r"^.*/", "", tok[0]))
    return out


def strumento_catalogo(cmd: str) -> str:
    """Nome del tool del catalogo se il comando e' UNA sola invocazione semplice
    (niente pipe/redirezioni) di uno strumento di repo.json; altrimenti ''."""
    if _SPECIALI.search(cmd):
        return ""
    try:
        tok = shlex.split(cmd)
    except ValueError:
        return ""
    if not tok:
        return ""
    nome = re.sub(r"^.*/", "", tok[0])
    try:
        from nxs_profiles import model
        tools = model.repo()
        if nome in tools:
            return nome
        for k, d in tools.items():                       # bin diverso dal nome
            if d.get("bin") == nome:
                return k
    except Exception:                          # noqa: BLE001
        pass
    return ""


def _perimetro_vuoto(d) -> bool:
    return not (d.get("reti") or d.get("domini"))


def valuta(cmd: str, modo: str | None = None, registra: bool = True) -> dict:
    """Semaforo di un comando proposto, senza eseguirlo.
    {livello: ok|bloccato, rete: bool, motivo: str, note: [str],
     strumento: nome catalogo o '', installato: bool|None, modo: ...}"""
    modo = modo or config.modo_esecuzione()
    esito = {"livello": "ok", "rete": False, "motivo": "", "note": [],
             "strumento": "", "installato": None, "modo": modo}
    if modo == "spenta":
        esito.update(livello="bloccato", motivo="spenta")
        return esito
    for rx in _DANGER:
        if rx.search(cmd):
            esito.update(livello="bloccato", motivo="distruttivo")
            return esito
    if _active_profile() == "forensics" and re.search(
            r"\b(mount\b(?!.*\bro\b)|umount|mkfs|dd)\b", cmd):
        esito.update(livello="bloccato", motivo="forensics")
        return esito
    progs = _programmi(cmd)
    esito["rete"] = bool(progs & _NET) or "http://" in cmd or "https://" in cmd
    if modo == "perimetro":
        try:
            from nxs_profiles import perimetro as P
            d = P.carica()
            trovati = [b for b in P.bersagli(cmd) if not P._locale(b)]
            if trovati and _perimetro_vuoto(d):
                esito.update(livello="bloccato", motivo="senza-perimetro")
            elif trovati:
                e = P.verifica(cmd, per="ia", dati=dict(d, limite_ia="perimetro"))
                if not e["ok"]:
                    esito.update(livello="bloccato", motivo="fuori-perimetro",
                                 note=e["motivi"])
                    if registra:
                        P._registro("fuori-perimetro", strumento="ia", comando=cmd,
                                    origine="ia", motivi=e["motivi"])
                else:
                    esito["note"].append("nel-perimetro")
        except Exception:                      # noqa: BLE001
            pass
    st = strumento_catalogo(cmd)
    if st:
        esito["strumento"] = st
        try:
            from nxs_profiles import isolation
            esito["installato"] = bool(isolation.is_installed(st))
        except Exception:                      # noqa: BLE001
            esito["installato"] = None
    return esito


# testi dei motivi (chiavi i18n ia.why.*), usati da CLI e finestra
def motivo_testo(esito: dict, t=None) -> str:
    t = t or (lambda k, **kw: k)
    m = esito.get("motivo")
    if not m:
        return ""
    testo = t("ia.why." + m)
    if esito.get("note") and m == "fuori-perimetro":
        testo += ": " + "; ".join(esito["note"])
    return testo


def classify(cmd: str) -> tuple[str, bool, str]:
    """Compatibilita' (chat da terminale): (livello 'blocked'|'ok', rete, motivo)."""
    e = valuta(cmd)
    if e["livello"] != "ok":
        motivi = {"spenta": "esecuzione spenta (Centro di Controllo -> Assistente IA)",
                  "distruttivo": "comando potenzialmente distruttivo o su disco/sistema reale",
                  "forensics": "profilo Forensics attivo: niente operazioni di scrittura sui dischi",
                  "senza-perimetro": "nessun perimetro compilato: apri una pratica, compila il "
                                     "perimetro o passa alla modalita' libera",
                  "fuori-perimetro": "fuori dal perimetro autorizzato: " + "; ".join(e["note"])}
        return ("blocked", False, motivi.get(e["motivo"], e["motivo"]))
    return ("ok", e["rete"], "")


# ---------------------------------------------------------------- esecuzione
def cartella_lavoro():
    """Cartella dei risultati (pratica aperta o ~/NexusSec-loot) e sottocartella ia/."""
    from pathlib import Path
    try:
        from nxs_pratiche import corrente
        base = Path(corrente.loot())
    except Exception:                          # noqa: BLE001
        base = Path.home() / "NexusSec-loot"
    ia = base / "ia"
    ia.mkdir(parents=True, exist_ok=True)
    return base, ia


def comando_effettivo(cmd: str, esito: dict, log=print) -> tuple[list[str] | None, str]:
    """Riga da eseguire e metodo ('catalogo:<metodo>' o 'sandbox-ia')."""
    base, _ia = cartella_lavoro()
    st = esito.get("strumento")
    if st and esito.get("installato"):
        try:
            from nxs_profiles import isolation
            argv = shlex.split(cmd)[1:]
            riga = isolation.build_cmd(st, argv, interactive=False, log=log)
            if riga:
                # container: la cartella corrente deve essere /loot (i file
                # relativi finiscono nei risultati), salvo workdir del tool
                if "podman" in riga[:3] and "-w" not in riga and "--workdir" not in riga:
                    i = riga.index("run") + 1 if "run" in riga else None
                    if i:
                        riga = riga[:i] + ["-w", "/loot"] + riga[i:]
                return riga, "catalogo:" + isolation._method(st)
        except Exception as ex:                # noqa: BLE001
            log("[!] %s" % ex)
    riga = ["nxs-ai-sandbox"] + (["--net"] if esito.get("rete") else []) + \
        ["--dir", str(base), "--", "sh", "-c", cmd]
    return riga, "sandbox-ia"


class Esecuzione:
    """Un comando confermato, eseguito in un thread. Uso nella finestra:
        e = Esecuzione(cmd, esito, su_riga=..., su_fine=...); e.avvia(); e.ferma()
    su_riga(testo) e su_fine(rc, uscita, file_uscita, prodotti) sono chiamate
    dal thread di lavoro (la GUI le riporta nel main loop)."""

    MAX_USCITA = 200_000

    def __init__(self, cmd, esito, su_riga=None, su_fine=None, limite_s=7200):
        self.cmd, self.esito = cmd, esito
        self.su_riga = su_riga or (lambda _t: None)
        self.su_fine = su_fine or (lambda *_a: None)
        self.limite_s = limite_s
        self.proc = None
        self.fermata = False
        self.inizio = None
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

    def _lavora(self):
        base, ia = cartella_lavoro()
        nome = (self.esito.get("strumento") or next(iter(_programmi(self.cmd)), "comando"))
        nome = re.sub(r"[^A-Za-z0-9._-]+", "_", nome)[:40] or "comando"
        f_uscita = ia / ("%s-%s.txt" % (_dt.datetime.now().strftime("%Y%m%d-%H%M%S"), nome))
        riga, metodo = comando_effettivo(self.cmd, self.esito, log=self.su_riga)
        uscita, prodotti = [], []
        self.inizio = time.time()
        try:
            from nxs_profiles import registro
            lancio = registro.Lancio(nome, self.cmd, metodo, origine="ia")
        except Exception:                      # noqa: BLE001
            lancio = None
        try:
            if lancio:
                lancio.__enter__()
            try:
                self.proc = subprocess.Popen(riga, cwd=str(base), stdout=subprocess.PIPE,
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
                    if tot <= self.MAX_USCITA:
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
                    f.write("# comando: %s\n# metodo: %s\n# uscita: %s\n\n%s" % (
                        self.cmd, metodo, self.rc, testo))
            except OSError:
                f_uscita = None
            if lancio:
                try:
                    lancio.__exit__(None, None, None)
                    prodotti = getattr(lancio, "prodotti", []) or []
                except Exception:              # noqa: BLE001
                    pass
            _audit(self.cmd, testo)
            self.su_fine(self.rc, testo, str(f_uscita) if f_uscita else "", prodotti)


def run_confirmed(cmd: str, needs_net: bool, log=print, timeout: int = 300) -> tuple[int, str]:
    """Chat da terminale: esegue il comando gia' confermato (stesse regole della
    finestra, uscita salvata e lancio nel registro). Ritorna (rc, uscita)."""
    esito = valuta(cmd, registra=False)
    if esito["livello"] != "ok":
        return 126, "bloccato"
    esito["rete"] = esito["rete"] or needs_net
    fatto = threading.Event()
    ris = {}

    def fine(rc, testo, f, prodotti):
        ris.update(rc=rc, testo=testo, f=f)
        fatto.set()
    e = Esecuzione(cmd, esito, su_riga=lambda r: log(r.rstrip("\n")), su_fine=fine,
                   limite_s=timeout)
    log(f"[IA] eseguo: {cmd}")
    e.avvia()
    try:
        fatto.wait()
    except KeyboardInterrupt:
        e.ferma()
        fatto.wait()
    if ris.get("f"):
        log(f"[IA] uscita salvata in {ris['f']}")
    log(f"[IA] (uscita: {ris.get('rc')})")
    return ris.get("rc") if ris.get("rc") is not None else 1, ris.get("testo", "")


def _audit(cmd: str, output: str) -> None:
    try:
        config.CONF_DIR.mkdir(parents=True, exist_ok=True)
        ts = _dt.datetime.now().isoformat(timespec="seconds")
        with open(config.AUDIT, "a") as f:
            f.write(f"[{ts}] EXEC: {cmd}\n")
            f.write(f"[{ts}] EXIT/OUT: {output[:400]}\n")
    except Exception:                          # noqa: BLE001
        pass
