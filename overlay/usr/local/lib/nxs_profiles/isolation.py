# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Gestione ed esecuzione dei tool NexusSec (base Alpine Linux).

Cinque metodi, scelti per tool in repo.json (campo 'method'):

- 'apk'       : pacchetto nativo Alpine. install = `apk add`; run dal PATH.
- 'pip'       : tool Python. install = `pipx install`; run dal PATH.
- 'container' : immagine OCI eseguita con **Podman** (daemonless, rootless).
                Adatto a tool pesanti o non in apk (Metasploit, ZAP, WPScan).
                install = `podman pull`; run = `podman run --rm -it ...`.
- 'git'       : clone del repo upstream + venv dedicato (quando il tool non e'
                un pacchetto PyPI installabile, es. metagoofil = solo script).
                install = git clone + python -m venv + pip install; run = launcher
                in ~/.local/bin che invoca lo script nel venv.
- 'kali'      : tool eseguito in un AMBIENTE Kali rolling CONDIVISO E PERSISTENTE.
                CANALE DURATURO per qualsiasi tool dell'arsenale Kali (~600+) non
                disponibile come apk/pip su Alpine (musl). La base kali-rolling si
                scarica UNA SOLA VOLTA; ogni tool si aggiunge con `apt install` a
                un'unica immagine che ACCUMULA (localhost/nxs-kali) e viene
                ricommittata -> lo strumento resta disponibile (persistente su
                disco). run = `podman run` in quell'ambiente condiviso.

ISOLAMENTO (regola base: il core del SO non si tocca):

- 'container'        -> gia' isolato per natura (namespace del container).
- 'apk' / 'pip'      -> sandbox **bubblewrap ATTIVA DI DEFAULT**: filesystem
                        di sistema in sola lettura (vedi _bwrap). Disattivabile
                        solo con NXS_ISOLATE=0 (debug).
- tool 'privileged'  -> ECCEZIONE: i tool che richiedono raw socket / monitor
                        mode / sniffing (nmap-SYN, masscan, aircrack, bettercap,
                        ettercap, responder, wifite) girano con privilegi e
                        senza bwrap (lo romperebbe), oppure container --privileged.
                        Il core resta protetto dalla natura live/RAM read-only.

Il codice resta semplice: e' un direttore d'orchestra sopra apk, pip e podman.
"""
from __future__ import annotations

import os
import shlex
import shutil
import subprocess
import time
from pathlib import Path

from . import model

try:
    from nxs_i18n import t as _t
except Exception:                       # noqa: BLE001
    def _t(chiave, **kw):               # ripiego: mostra la chiave
        return chiave

# Tool che NexusSec compila dai sorgenti originali e pubblica nel proprio
# repository apk (non esistono nei repo Alpine). Tutti gli altri arrivano dalle
# fonti dei loro autori.
_COMPILATI_DA_NEXUSSEC = {"bulk-extractor", "chkrootkit", "dirb", "dmitry",
                          "foremost", "medusa", "rkhunter", "scalpel"}


def _fonte(tool: str) -> str:
    """Da dove arriva il tool, detto in chiaro (per l'avviso al primo download)."""
    td = model.tool_data(tool)
    m = _method(tool)
    if m == "apk":
        if (td.get("apk") or tool) in _COMPILATI_DA_NEXUSSEC or tool in _COMPILATI_DA_NEXUSSEC:
            return _t("tool.src.nexussec")
        return _t("tool.src.alpine") % (td.get("apk") or tool)
    if m == "container":
        return _t("tool.src.image") % (_image(tool) or "?")
    if m == "kali":
        return _t("tool.src.kali") % td.get("apt", tool)
    if m == "pip":
        return _t("tool.src.pypi") % td.get("pip", tool)
    if m == "git":
        return _t("tool.src.git") % (td.get("git") or "?")
    if m in ("go", "cargo"):
        if td.get("gh_repo"):
            return _t("tool.src.release") % td["gh_repo"]
        return _t("tool.src.build") % (td.get(m) or tool)
    return m

LOOT = Path(os.path.expanduser("~")) / "NexusSec-loot"   # output condiviso coi container


def _loot() -> Path:
    """Cartella dei risultati: quella della pratica aperta (nxs_pratiche),
    altrimenti ~/NexusSec-loot. Ricalcolata a ogni lancio."""
    try:
        from nxs_pratiche import corrente
        return corrente.loot()
    except Exception:                                   # noqa: BLE001
        return LOOT
GIT_BASE = Path(os.path.expanduser("~")) / ".local" / "share" / "nexussec" / "git"
LOCAL_BIN = Path(os.path.expanduser("~")) / ".local" / "bin"
# Binari release che hanno bisogno di un LANCIATORE (campo `lanciatore` di
# repo.json): il binario vero sta qui, in ~/.local/bin resta lo script di
# /usr/local/share/nexussec/lanciatori/<nome>.sh (es. hayabusa: regole fisse).
TOOLS_DATA = Path(os.path.expanduser("~")) / ".local" / "share" / "nexussec" / "tools"
GO_BASE = Path(os.path.expanduser("~")) / ".local" / "share" / "nexussec" / "go"
CARGO_ROOT = Path(os.path.expanduser("~")) / ".local"   # bin -> ~/.local/bin

# --- Persistenza tool (solo se NXSDATA e' montato) --------------------------
# I tool 'container'/'kali' e quelli 'pip'/'git' (che vivono in ~/.local) sono
# gia' persistiti dalla partizione dati. Restano da gestire i tool 'apk', che
# vivono in /usr (RAM della live): li registriamo qui e li reinstalla il boot
# (offline, dalla cache). In live NUDA (niente NXSDATA) tutto questo e' inattivo.
NXS_DATA = Path("/var/nxs-data")
PERSIST_TOOLS = NXS_DATA / "tool-state" / "apk-tools"


def _persist_active() -> bool:
    """True se la persistenza NXSDATA e' montata."""
    try:
        return os.path.ismount(str(NXS_DATA))
    except OSError:
        return False


def _persist_record_apk(pkgs) -> None:
    """Registra i pacchetti apk installati a runtime (dedup). Best-effort."""
    if not _persist_active():
        return
    try:
        PERSIST_TOOLS.parent.mkdir(parents=True, exist_ok=True)
        have_lines = set(PERSIST_TOOLS.read_text().split()) if PERSIST_TOOLS.exists() else set()
        new = [p for p in pkgs if p and p not in have_lines]
        if new:
            with PERSIST_TOOLS.open("a") as f:
                for p in new:
                    f.write(p + "\n")
    except OSError:
        pass


def _persist_forget_apk(pkgs) -> None:
    """Toglie pacchetti dalla lista di persistenza (dopo un uninstall/forget)."""
    try:
        if not PERSIST_TOOLS.exists():
            return
        drop = set(pkgs)
        keep = [l for l in PERSIST_TOOLS.read_text().split() if l and l not in drop]
        PERSIST_TOOLS.write_text("".join(x + "\n" for x in keep))
    except OSError:
        pass


def persisted_apk_tools():
    """Elenco dei pacchetti apk registrati per la persistenza (vuoto se assente)."""
    try:
        return [l for l in PERSIST_TOOLS.read_text().split() if l]
    except OSError:
        return []
KALI_IMG = "docker.io/kalilinux/kali-rolling:latest"     # base Debian/Kali (scaricata UNA volta)

# Ambiente Kali CONDIVISO E PERSISTENTE: un'unica immagine che ACCUMULA i tool.
# Invece di un'immagine derivata per ogni tool (spreco: N copie della base ~450MB),
# manteniamo localhost/nxs-kali:latest e ci facciamo `apt install` dentro, poi la
# ricommittiamo. Cosi la base si scarica una sola volta e QUALSIASI tool/metapacchetto
# dell'arsenale Kali (~600+) e a un apt di distanza. Persiste su disco (installazione
# o persistenza live); l'elenco dei pacchetti gia dentro sta in un file di stato.
KALI_ENV = "localhost/nxs-kali:latest"
KALI_STATE = model.CONF_DIR / "kali_installed.txt"       # un pacchetto apt per riga
# Ambiente Kali di ROOT (stesso nome d'immagine, ma nello storage di root, via
# doas podman) per i tool `privileged` (cattura, wireless, raw socket): da podman
# senza privilegi NON si cattura dalle interfacce vere, nemmeno con --privileged
# ("Operation not permitted"). Si crea solo al primo uso di uno di questi tool;
# gli altri tool Kali restano nell'ambiente dell'utente.
KALI_STATE_ROOT = model.CONF_DIR / "kali_installed_root.txt"


def _kali_root(tool: str) -> bool:
    return bool(model.tool_data(tool).get("privileged"))


def _pod(root: bool = False) -> list[str]:
    """Comando podman: dell'utente o di root (doas) per l'ambiente di root."""
    return priv(["podman"]) if root else ["podman"]


def have(cmd: str) -> bool:
    return shutil.which(cmd) is not None


# Cartella degli shim dei tool del catalogo (generati a boot da nxs-gen-shims,
# in CODA al PATH): servono a lanciare un tool scritto per nome nel terminale.
_SHIM_DIR = "/run/nxs-shims"


def _which_real(name: str) -> str | None:
    """which() che IGNORA gli shim di /run/nxs-shims.

    Uno shim NON e' il tool installato: e' un lanciatore che richiama
    `nxs-tool launch`. Se is_installed()/build_cmd() lo scambiassero per il
    binario vero, (1) crederebbero il tool gia' presente e salterebbero
    l'installazione, e (2) ESEGUIREBBERO lo shim, che richiama nxs-tool launch
    -> ritrova lo shim -> RICORSIONE (il tool "cicla" e non parte mai). Qui lo
    filtriamo: uno shim non conta come installazione reale.
    """
    if not name:
        return None
    p = shutil.which(name)
    if p:
        try:
            if os.path.dirname(os.path.realpath(p)) == os.path.realpath(_SHIM_DIR):
                return None
        except OSError:
            pass
    return p


def priv(cmd: list[str]) -> list[str]:
    """Anteprone doas/sudo se serve (no-op se gia' root o assenti)."""
    if os.geteuid() == 0:
        return cmd
    if have("doas"):
        return ["doas"] + cmd
    if have("sudo"):
        return ["sudo"] + cmd
    return cmd


# ---------------------------------------------------------------- helper repo
def _method(tool: str) -> str:
    return (model.tool_data(tool).get("method") or "apk")


def _apk_name(tool: str) -> str | None:
    data = model.tool_data(tool)
    return data.get("apk", tool) if "apk" in data or _method(tool) == "apk" else None


def _image(tool: str) -> str:
    """Immagine container del tool. Se repo.json indica un 'digest'
    (sha256:...), l'immagine viene PINNATA per digest (integrita' della
    supply-chain: si esegue esattamente quel contenuto). Senza digest si usa
    il tag (comportamento rolling, adatto ai tool Kali sempre aggiornati)."""
    data = model.tool_data(tool)
    img = data.get("image", "")
    digest = data.get("digest", "")
    if img and digest and "@" not in img:
        base = img.split(":", 1)[0] if ":" in img.rsplit("/", 1)[-1] else img
        return "%s@%s" % (base, digest)
    return img


def _bin(tool: str) -> str:
    """Nome del comando eseguibile (puo' differire dal nome del tool/pacchetto:
    es. netexec -> nxc, enum4linux -> enum4linux-ng)."""
    return model.tool_data(tool).get("bin", tool)


# ---------------------------------------------------------------- stato
def _image_exists(img: str, root: bool = False) -> bool:
    # root=True: immagine nello storage di root (tool `root` di repo.json).
    # doas -n: mai chiedere la password solo per sapere se c'e'.
    pre = (["doas", "-n"] if (root and os.geteuid() != 0 and have("doas")) else [])
    return bool(img) and have("podman") and subprocess.run(
        pre + ["podman", "image", "exists", img],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def _root_tool(tool: str) -> bool:
    """Container che deve girare con podman di ROOT: catturare il traffico
    dalle interfacce vere non e' possibile da podman senza privilegi (anche
    con --privileged: "Operation not permitted"). Es. ntopng."""
    return bool(model.tool_data(tool).get("root"))


def _kali_pkg(tool: str) -> str:
    """Pacchetto apt Kali del tool (campo 'apt', default = nome tool)."""
    return model.tool_data(tool).get("apt", tool)


def _kali_installed_pkgs(root: bool = False) -> set[str]:
    """Pacchetti gia presenti nell'ambiente Kali condiviso (file di stato)."""
    try:
        f = KALI_STATE_ROOT if root else KALI_STATE
        return {ln.strip() for ln in f.read_text().splitlines() if ln.strip()}
    except OSError:
        return set()


def _kali_mark(pkg: str, present: bool, root: bool = False) -> None:
    pkgs = _kali_installed_pkgs(root)
    pkgs.add(pkg) if present else pkgs.discard(pkg)
    f = KALI_STATE_ROOT if root else KALI_STATE
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("\n".join(sorted(pkgs)) + ("\n" if pkgs else ""))
    except OSError:
        pass


def is_installed(tool: str) -> bool:
    m = _method(tool)
    if m == "container":
        return _image_exists(_image(tool), _root_tool(tool))
    if m == "kali":
        # installato = l'ambiente condiviso esiste E contiene gia il pacchetto.
        r = _kali_root(tool)
        return _image_exists(KALI_ENV, r) and _kali_pkg(tool) in _kali_installed_pkgs(r)
    if m in ("git", "go", "cargo"):
        return _which_real(_bin(tool)) is not None or (LOCAL_BIN / _bin(tool)).exists()
    # apk / pip: il comando vive nel PATH una volta installato. NB: _which_real
    # ignora gli shim (altrimenti which(<id>) trova lo shim e il tool sembra
    # installato quando non lo e' -> ricorsione in esecuzione).
    if _which_real(_bin(tool)) or _which_real(tool):
        return True
    if m == "apk":
        pkg = _apk_name(tool)
        if pkg and have("apk"):
            return subprocess.run(["apk", "info", "-e", pkg],
                                  stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL).returncode == 0
    return False


# ---------------------------------------------------------------- git (clone+venv)
def _git_url(tool: str) -> str:
    """URL del repo: campo 'git' o 'pip' tipo 'git+https://...'."""
    url = model.tool_data(tool).get("git") or model.tool_data(tool).get("pip", "")
    return url[4:] if url.startswith("git+") else url


# Compilatori e -dev installati TEMPORANEAMENTE quando un pacchetto Python deve
# compilare estensioni C (musl, nessun wheel pronto). NON sono preinstallati nella
# live (terrebbero ~centinaia di MB): si aggiungono al volo e si rimuovono dopo,
# cosi' "il compilatore c'e' quando serve" senza gonfiare l'ISO. Servono rete+apk.
BUILD_DEPS = ["python3-dev", "gcc", "g++", "musl-dev", "libffi-dev",
              "openssl-dev", "make", "linux-headers", "curl-dev",
              "libxml2-dev", "libxslt-dev"]


def _retry_with_build_deps(attempt, log=print, extra=()) -> bool:
    """Esegue attempt() (-> bool). Se fallisce, installa i compilatori temporanei
    (.nxs-pipbuild), riprova e poi li rimuove (nessun bloat permanente).
    `extra` = header in piu' richiesti da UN tool (campo `build_deps` di
    repo.json, es. sigma-cli -> google-re2 vuole re2-dev + abseil-cpp-dev);
    le librerie che servono anche DOPO vanno in `apk_deps`."""
    if attempt():
        return True
    if not have("apk"):
        return False
    log("[*] riprovo con compilatori temporanei (.nxs-pipbuild)...")
    subprocess.run(priv(["apk", "add", "--no-cache", "--virtual",
                         ".nxs-pipbuild"] + BUILD_DEPS + list(extra)))
    try:
        return attempt()
    finally:
        subprocess.run(priv(["apk", "del", ".nxs-pipbuild"]))


def _pip_user(args: list[str], log=print, extra=()) -> bool:
    """pip --user robusto. Su Alpine (PEP 668) serve --break-system-packages;
    sui pip piu' vecchi quel flag non esiste -> riprova senza. Se la build di
    un'estensione C fallisce, riprova coi compilatori temporanei."""
    pip = "pip3" if have("pip3") else ("pip" if have("pip") else None)
    if not pip:
        log("[!] pip non disponibile (apk add py3-pip).")
        return False

    def _try():
        rc = subprocess.run([pip, "install", "--user",
                             "--break-system-packages"] + args).returncode
        if rc != 0:
            rc = subprocess.run([pip, "install", "--user"] + args).returncode
        return rc == 0

    return _retry_with_build_deps(_try, log, extra)


def _install_git(tool: str, log=print) -> bool:
    url = _git_url(tool)
    if not url:
        log(f"[!] {tool}: manca l'URL git in repo.json.")
        return False
    if not have("git"):
        log("[!] git non disponibile (apk add git).")
        return False
    dest = GIT_BASE / tool
    GIT_BASE.mkdir(parents=True, exist_ok=True)
    if (dest / ".git").exists():
        log(f"[*] git -C {dest} pull --ff-only")
        subprocess.run(["git", "-C", str(dest), "pull", "--ff-only"])
    else:
        log(f"[*] git clone --depth 1 {url}")
        if subprocess.run(["git", "clone", "--depth", "1", url, str(dest)]).returncode != 0:
            return False

    binname = _bin(tool)
    # Caso A: il repo E' un pacchetto installabile -> pipx (gestisce il venv da
    # solo, gia' affidabile su Alpine; mette il bin in ~/.local/bin).
    if ((dest / "pyproject.toml").exists() or (dest / "setup.py").exists()) and have("pipx"):
        log(f"[*] pipx install {dest}")
        if subprocess.run(["pipx", "install", str(dest)]).returncode == 0:
            return True
        log("[*] pipx fallito: ripiego su pip --user + launcher.")

    # Caso B: solo script (es. metagoofil) o pipx assente. NB: su Alpine NON si
    # usa `python3 -m venv` (ensurepip assente): installo i requirements in user
    # site e creo un launcher che esegue lo script col python di sistema.
    if (dest / "requirements.txt").exists():
        log("[*] pip --user -r requirements.txt")
        _pip_user(["-r", str(dest / "requirements.txt")], log)
    entry = model.tool_data(tool).get("entry")
    if not entry:
        log(f"[!] {tool}: definisci 'entry' in repo.json (script da eseguire).")
        return False
    LOCAL_BIN.mkdir(parents=True, exist_ok=True)
    launcher = LOCAL_BIN / binname
    launcher.write_text(
        f'#!/bin/sh\n# launcher NexusSec (metodo git) per {tool}\n'
        f'exec python3 "{dest}/{entry}" "$@"\n')
    launcher.chmod(0o755)
    log(f"[+] {tool} pronto: {launcher}")
    return True


# ---------------------------------------------------------------- go (compila binari Go)
def _go_arch_tokens() -> tuple[list[str], list[str]]:
    """(token che identificano QUESTA architettura, token da ESCLUDERE) per
    riconoscere l'asset giusto nei release GitHub (evita di prendere un binario
    arm o a 32-bit su una macchina amd64 e viceversa)."""
    m = os.uname().machine
    off32 = ["386", "i386", "i686", "x32", "armv5", "armv6", "armv7", "armhf",
             "armel", "mips", "mipsle", "mips64", "ppc", "s390", "riscv"]
    if m in ("x86_64", "amd64"):
        return (["amd64", "x86_64", "x64", "64bit"],
                ["arm64", "aarch64", "arm"] + off32)
    if m in ("aarch64", "arm64"):
        return (["arm64", "aarch64"],
                ["amd64", "x86_64", "x64"] + off32)
    return ([m], [])


def _elf_interp(path: Path) -> str | None:
    """Se il file e' un ELF *dinamico*, ritorna il path del suo interprete
    (loader), es. '/lib64/ld-linux-x86-64.so.2'; None se statico o non-ELF."""
    try:
        blob = open(path, "rb").read(8192)
    except Exception:                          # noqa: BLE001
        return None
    if blob[:4] != b"\x7fELF":
        return None
    import re
    m = re.search(rb"/lib[0-9a-z/_-]*ld-[^\x00]*", blob)
    return m.group(0).decode("latin1") if m else None


def _runnable(path: Path, log=print) -> bool:
    """Verifica che il binario possa essere ESEGUITO su questo sistema (musl).
    I binari statici vanno sempre; per quelli dinamici-glibc serve il loader
    (fornito da gcompat) -> se manca prova a installarlo on-demand."""
    interp = _elf_interp(path)
    if not interp:
        return True                            # statico: gira sempre
    if not Path(interp).exists():
        if not have("apk"):
            return False
        log("[*] binario glibc: installo gcompat (loader di compatibilita')")
        subprocess.run(priv(["apk", "add", "--no-cache", "gcompat"]),
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if not Path(interp).exists():
            return False
    return _parte_davvero(path, log)


def _parte_davvero(path: Path, log=print) -> bool:
    """Il loader c'e', ma gcompat non copre TUTTA la glibc: alcuni binari
    (es. loki2: `__res_init`) muoiono subito con "Error relocating ... symbol
    not found". Si prova a lanciarlo (--help, 10 s) e si guarda SOLO quel
    tipo di errore del loader: il codice d'uscita non conta (molti tool
    escono != 0 su --help)."""
    try:
        os.chmod(path, 0o755)
        r = subprocess.run([str(path), "--help"], stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=10)
        err = (r.stderr + r.stdout).decode("utf-8", "replace")
    except subprocess.TimeoutExpired:
        return True                            # parte (e aspetta): va bene
    except OSError as e:
        log(f"[*] il binario non si avvia ({e}).")
        return False
    if "Error relocating" in err or "symbol not found" in err:
        riga = next((l for l in err.splitlines() if "relocating" in l or "symbol" in l), "")
        log(f"[*] binario glibc non compatibile con gcompat: {riga.strip()[:120]}")
        return False
    return True


def _extract_one(path: Path, dest: Path) -> None:
    """Estrae UN archivio (zip/tar[.gz]/tgz) o scompatta un .gz singolo in dest."""
    import gzip
    import tarfile
    import zipfile
    low = str(path).lower()
    dest.mkdir(parents=True, exist_ok=True)
    if low.endswith(".zip"):
        with zipfile.ZipFile(path) as z:
            z.extractall(dest)
    elif low.endswith((".tar.gz", ".tgz")):
        with tarfile.open(path, "r:gz") as t:
            t.extractall(dest)
    elif low.endswith(".tar"):
        with tarfile.open(path, "r:") as t:
            t.extractall(dest)
    elif low.endswith(".gz"):                   # gzip di un singolo file (es. x8.gz)
        out = dest / Path(path).name[:-3]
        with gzip.open(path, "rb") as g, open(out, "wb") as f:
            shutil.copyfileobj(g, f)


def _unpack(pkg: Path, dest: Path) -> Path:
    """Estrae pkg in dest gestendo gli archivi ANNIDATI (alcuni release sono uno
    zip che contiene un .tar.gz, es. rustscan). Max 3 livelli, best-effort."""
    _extract_one(pkg, dest)
    for _ in range(3):
        nested = [p for p in dest.rglob("*")
                  if p.is_file() and str(p).lower().endswith(
                      (".zip", ".tar.gz", ".tgz", ".tar", ".gz"))]
        if not nested:
            break
        for p in nested:
            try:
                _extract_one(p, p.parent)
                p.unlink()
            except Exception:                  # noqa: BLE001
                pass
    return dest


def _install_gobin(tool: str, log=print) -> bool:
    """Scarica il BINARIO release dal repo GitHub (campo 'gh_repo': 'owner/nome')
    e lo mette in ~/.local/bin, senza compilare. E' il modo giusto nella live
    (che sta in RAM/tmpfs): un download di pochi MB invece di ~450MB di toolchain
    + build che riempirebbero il tmpfs. Sceglie l'asset per architettura (niente
    arm/32-bit), preferendo build statiche/musl; i binari glibc girano tramite
    gcompat. Ritorna False (fallback su go install) se nessun asset e' adatto."""
    import json as _json
    import tempfile
    import urllib.request

    td = model.tool_data(tool)
    repo = td.get("gh_repo")
    if not repo:
        return False
    binname = _bin(tool)
    want, avoid = _go_arch_tokens()
    api = f"https://api.github.com/repos/{repo}/releases/latest"
    req = urllib.request.Request(
        api, headers={"User-Agent": "nxs-tool",
                      "Accept": "application/vnd.github+json"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            rel = _json.load(r)
    except Exception as e:                     # noqa: BLE001
        log(f"[*] {tool}: release GitHub non raggiungibili ({e}).")
        return False
    assets = rel.get("assets") or []
    other_os = ("windows", "win32", "win64", "win-", "_win", ".exe", "darwin",
                "macos", "mac.", "_mac", "-mac", "apple", "freebsd", "openbsd",
                "netbsd", "android", ".dmg", ".msi", ".apk")
    skip_ext = (".sha256", ".sha512", ".txt", ".sig", ".pem", ".deb", ".rpm",
                ".md5", ".asc", ".json", "checksums")
    hint = (td.get("asset") or "").lower()     # disambigua i casi limite (repo.json)

    import re
    clean_re = re.compile(re.escape(binname) + r"[-_.](v?\d)", re.I)

    def _ok(n: str) -> bool:
        n = n.lower()
        if any(o in n for o in other_os) or any(a in n for a in avoid):
            return False
        if n.endswith(skip_ext):
            return False
        if hint and hint not in n:
            return False
        return any(w in n for w in want) or ("linux" in n)

    def _rank(name: str) -> tuple:
        low = name.lower()
        clean = 0 if clean_re.match(name) else 1        # nome "pulito" (no -web/-nolocal)
        musl = 0 if "musl" in low else 1                # build musl: gira senza gcompat
        arch = 0 if any(w in low for w in want) else 1  # arch esplicita > solo "linux"
        arc = 0 if low.endswith((".zip", ".tar.gz", ".tgz")) else 1
        return (clean, musl, arch, arc)

    cands = sorted(
        ((_rank(a["name"]), a["name"], a["browser_download_url"])
         for a in assets
         if a.get("browser_download_url") and _ok(a.get("name", ""))),
        key=lambda c: c[0])
    if not cands:
        log(f"[*] {tool}: nessun binario release per questa architettura.")
        return False

    LOCAL_BIN.mkdir(parents=True, exist_ok=True)
    # prova i candidati migliori finche' uno produce un eseguibile compatibile
    for _r, name, url in cands[:4]:
        log(f"[*] scarico il binario release: {name}")
        try:
            with tempfile.TemporaryDirectory(prefix="nxs-gobin-") as tmp:
                tmp = Path(tmp)
                pkg = tmp / Path(name).name
                with urllib.request.urlopen(
                        urllib.request.Request(url, headers={"User-Agent": "nxs-tool"}),
                        timeout=300) as r, open(pkg, "wb") as f:
                    shutil.copyfileobj(r, f)
                if name.lower().endswith((".zip", ".tar.gz", ".tgz", ".tar", ".gz")):
                    _unpack(pkg, tmp / "x")     # gestisce anche archivi ANNIDATI (zip->tar.gz)
                    src = _find_bin(tmp / "x", binname)
                else:
                    src = pkg                   # binario nudo
                if not src or not src.exists():
                    log(f"[*] {tool}: '{binname}' non trovato in {name}, provo un altro asset.")
                    continue
                if not _runnable(src, log):
                    log(f"[*] {tool}: {name} non compatibile con musl, provo un altro asset.")
                    continue
                dst = LOCAL_BIN / binname
                shutil.copyfile(src, dst)
                dst.chmod(0o755)
                _metti_lanciatore(tool)
        except Exception as e:                 # noqa: BLE001
            log(f"[*] {tool}: {name} non utilizzabile ({e}).")
            continue
        _ensure_apk_deps(tool, log)
        log(f"[+] {tool} pronto in ~/.local/bin (binario release, nessuna compilazione).")
        return True
    log(f"[*] {tool}: nessun binario release utilizzabile.")
    return False


def _metti_lanciatore(tool: str) -> None:
    """Se repo.json da' un `lanciatore`, il comando vero (binario o link di
    pipx) va in ~/.local/share/nexussec/tools/<tool>/ e in ~/.local/bin resta
    lo script share/nexussec/lanciatori/<nome>.sh (@DIR@/@BIN@ sostituiti).
    Serve ai tool che da soli non partono bene (regole da scaricare, ecc.)."""
    lanc = model.tool_data(tool).get("lanciatore")
    if not lanc:
        return
    binname = _bin(tool)
    dst = LOCAL_BIN / binname
    casa = TOOLS_DATA / tool
    casa.mkdir(parents=True, exist_ok=True)
    modello = (model.PREFIX / "lanciatori" / f"{lanc}.sh").read_text()
    if _method(tool) == "apk":
        # apk: il binario di sistema resta dov'e'; lo script in ~/.local/bin
        # (prima nel PATH) lo richiama col percorso assoluto.
        vero_sys = shutil.which(binname, path=os.pathsep.join(
            d for d in os.environ.get("PATH", "").split(os.pathsep)
            if d and Path(d) != LOCAL_BIN and "nxs-shims" not in d
            and "perimetro-guardia" not in d))
        if not vero_sys:
            return
        LOCAL_BIN.mkdir(parents=True, exist_ok=True)
        dst.write_text(modello.replace("@DIR@", str(casa)).replace("@BIN@", vero_sys))
        dst.chmod(0o755)
        return
    vero = casa / binname
    if vero.exists() or vero.is_symlink():
        vero.unlink()
    if dst.is_symlink():                       # pipx: si tiene il link al venv
        vero.symlink_to(os.path.realpath(dst))
        dst.unlink()
    else:
        shutil.move(str(dst), str(vero))
        vero.chmod(0o755)
    dst.write_text(modello.replace("@DIR@", str(casa)).replace("@BIN@", binname))
    dst.chmod(0o755)


def _find_bin(root: Path, binname: str) -> Path | None:
    """Cerca l'eseguibile 'binname' in un albero estratto. Ordine: match esatto
    del nome; poi un file che inizia col nome (es. 'httpx_1.6' -> 'httpx'); infine,
    se il tool e' stato rinominato a monte (es. cvemap -> vulnx), ripiega
    sull'UNICO file ELF presente nell'archivio."""
    exact, prefix, elfs = None, None, []
    for p in root.rglob("*"):
        if not p.is_file():
            continue
        nm = p.name
        if nm == binname:
            exact = p
            break
        if prefix is None and (nm.startswith(binname + "_") or nm.startswith(binname + "-") or nm == binname + ".exe"):
            prefix = p
        try:
            if open(p, "rb").read(4) == b"\x7fELF":
                elfs.append(p)
        except Exception:                      # noqa: BLE001
            pass
    if exact or prefix:
        return exact or prefix
    return elfs[0] if len(elfs) == 1 else None


def _install_go(tool: str, log=print) -> bool:
    """Installa un tool Go. Strategia: PRIMA il binario release statico
    (leggero, niente toolchain, ideale per la live in RAM); se non disponibile,
    ripiega sulla compilazione con `go install`."""
    if _install_gobin(tool, log):
        return True
    if model.tool_data(tool).get("gh_repo"):
        log(f"[*] {tool}: nessun binario release utilizzabile, provo a compilare.")
    return _install_go_compile(tool, log)


def _install_go_compile(tool: str, log=print) -> bool:
    """Compila un tool Go con `go install <module>@<ver>`. Il binario finisce in
    ~/.local/bin (GOBIN). Toolchain Go installata on-demand (apk add go). NB:
    nella live in RAM la toolchain (~450MB) + build possono esaurire il tmpfs;
    usare la persistenza NXSDATA o preferire il binario release."""
    ref = model.tool_data(tool).get("go")
    if not ref:
        log(f"[!] {tool}: manca il campo 'go' (modulo) in repo.json.")
        return False
    if "@" not in ref:
        ref += "@latest"
    if not have("go"):
        log("[*] apk add go (toolchain, una tantum)")
        if subprocess.run(priv(["apk", "add", "--no-cache", "go", "git"])).returncode != 0:
            log("[!] impossibile installare la toolchain Go.")
            return False
    LOCAL_BIN.mkdir(parents=True, exist_ok=True)
    GO_BASE.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ,
               GOBIN=str(LOCAL_BIN), GOPATH=str(GO_BASE),
               GOCACHE=str(GO_BASE / "cache"),
               GOFLAGS="-buildvcs=false", CGO_ENABLED="0")
    log(f"[*] go install {ref}")
    ok = subprocess.run(["go", "install", ref], env=env).returncode == 0
    if ok:
        _ensure_apk_deps(tool, log)
        log(f"[+] {tool} pronto in ~/.local/bin.")
    else:
        log(f"[!] {tool}: 'go install' fallito.")
    return ok


# ---------------------------------------------------------------- cargo (compila binari Rust)
def _install_cargo(tool: str, log=print) -> bool:
    """Installa un tool Rust. Strategia: PRIMA il binario release (statico/musl,
    leggero) se il repo lo pubblica (campo 'gh_repo'); solo se non utilizzabile
    ripiega su `cargo install` (compilazione: nella live in RAM richiede molto
    spazio -> serve persistenza NXSDATA). Campo 'cargo' = crate; 'cargo_git' = repo."""
    if _install_gobin(tool, log):
        return True
    td = model.tool_data(tool)
    crate = td.get("cargo")
    giturl = td.get("cargo_git")
    if not crate and not giturl:
        log(f"[!] {tool}: manca 'cargo' o 'cargo_git' in repo.json.")
        return False
    if td.get("gh_repo"):
        log(f"[*] {tool}: nessun binario release utilizzabile, compilo con cargo "
            "(serve spazio: usa la persistenza NXSDATA se la live e' in RAM).")
    if not have("cargo") or not have("cc"):
        # Rust su Alpine musl: servono anche i build tools (gcc/musl-dev) e, per
        # i crate con TLS/openssl-sys, openssl-dev + pkgconf.
        log("[*] apk add cargo + build tools (Rust toolchain, una tantum)")
        if subprocess.run(priv(["apk", "add", "--no-cache", "cargo",
                                "build-base", "openssl-dev", "pkgconf"])).returncode != 0:
            log("[!] impossibile installare la toolchain Rust.")
            return False
    LOCAL_BIN.mkdir(parents=True, exist_ok=True)
    cmd = ["cargo", "install", "--root", str(CARGO_ROOT)]
    cmd += (["--git", giturl] if giturl else [crate])
    log(f"[*] {' '.join(cmd)}")
    ok = subprocess.run(cmd).returncode == 0
    if ok:
        _ensure_apk_deps(tool, log)
        log(f"[+] {tool} pronto in ~/.local/bin.")
    else:
        log(f"[!] {tool}: 'cargo install' fallito.")
    return ok


# ---------------------------------------------------------------- kali (container Debian)
def install_kali_pkg(pkg: str, log=print, root: bool = False) -> bool:
    """Installa UN pacchetto apt nell'ambiente Kali condiviso e lo persiste.

    Base = l'ambiente condiviso se esiste (cosi accumula), altrimenti kali-rolling
    (scaricata la prima volta). Dopo l'install, ricommitta l'immagine su KALI_ENV:
    il pacchetto resta disponibile per sempre (finche lo storage e persistente).
    Ritorna True se il pacchetto e ora presente nell'ambiente.
    """
    if not have("podman"):
        log("[!] podman non disponibile (apk add podman).")
        return False
    pod = _pod(root)
    env_ready = _image_exists(KALI_ENV, root)
    base = KALI_ENV if env_ready else KALI_IMG
    if root:
        log("[*] strumento di cattura: uso l'ambiente Kali di root (doas podman).")
    if not env_ready:
        log(f"[*] primo uso Kali: podman pull {KALI_IMG} (una sola volta)...")
        if subprocess.run(pod + ["pull", KALI_IMG]).returncode != 0:
            log("[!] impossibile scaricare la base Kali (rete? spazio su disco?).")
            return False
    # Se costruiamo dalla base grezza servono gli indici apt (update); se invece
    # ripartiamo dall'ambiente gia commitato, gli indici sono gia dentro -> salto.
    cname = "nxs-kali-build"
    log(f"[*] apt install {pkg} nell'ambiente Kali condiviso...")
    # Fino a 3 tentativi: assorbe gli intoppi di rete (mirror lento/indice
    # parziale) che davano errori apt confusi. L'apt-get update ha a sua volta un
    # retry interno. Dai tentativi >1 forziamo l'update anche se l'ambiente era
    # gia' pronto (indici del commit potrebbero essere vecchi in kali-rolling).
    rc = 1
    for attempt in range(1, 4):
        do_upd = (not env_ready) or attempt > 1
        upd = ("for i in 1 2 3; do apt-get update && break || sleep 3; done; "
               if do_upd else "")
        subprocess.run(pod + ["rm", "-f", cname],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        rc = subprocess.run(pod + ["run", "--name", cname, base, "sh", "-c",
                             f"{upd}DEBIAN_FRONTEND=noninteractive "
                             f"apt-get install -y --no-install-recommends {pkg}"]).returncode
        if rc == 0:
            break
        log(f"[!] apt install {pkg}: tentativo {attempt}/3 non riuscito "
            f"(rete?), riprovo...")
        time.sleep(3)
    if rc != 0:
        subprocess.run(pod + ["rm", "-f", cname],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        log(f"[!] apt install {pkg} fallito dopo 3 tentativi.")
        return False
    ok = subprocess.run(pod + ["commit", cname, KALI_ENV]).returncode == 0
    subprocess.run(pod + ["rm", "-f", cname],
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if ok:
        _kali_mark(pkg, True, root)
        log(f"[+] {pkg} pronto nell'ambiente Kali ({KALI_ENV}).")
    return ok


def _install_kali(tool: str, log=print) -> bool:
    return install_kali_pkg(_kali_pkg(tool), log, root=_kali_root(tool))


def launch_kali_pkg(pkg: str, binname: str = "", args_string: str = "",
                    net_host: bool = True, log=print) -> bool:
    """Installa-se-serve ed ESEGUE un QUALSIASI pacchetto dell'arsenale Kali
    (~600+), anche NON elencato in repo.json: e la porta d'accesso "come Kali,
    tutti gli strumenti dentro". binname default = nome pacchetto (per i tool il
    cui comando differisce dal pacchetto, aggiungili a repo.json con 'bin')."""
    try:
        from nxs_profiles import perimetro
        if not perimetro.controlla(binname or pkg, args_string, log=log):
            return False
    except Exception:                                   # noqa: BLE001
        pass
    if not (_image_exists(KALI_ENV) and pkg in _kali_installed_pkgs()):
        if not install_kali_pkg(pkg, log):
            return False
    _loot().mkdir(parents=True, exist_ok=True)
    cmd = _podman_flags(True) + _x11_flags()
    if net_host:
        cmd += ["--net", "host"]
    cmd.append(KALI_ENV)
    cmd += [binname or pkg] + (shlex.split(args_string) if args_string else [])
    log(f"[*] Kali: {' '.join(cmd)}")
    try:
        from nxs_profiles import registro
        reg = registro.Lancio(binname or pkg, args_string, "kali")
    except Exception:                                   # noqa: BLE001
        reg = None
    try:
        if reg:
            with reg:
                reg.rc = subprocess.run(cmd).returncode
        else:
            subprocess.run(cmd)
        return True
    except (FileNotFoundError, OSError) as e:
        log(f"[!] avvio fallito: {e}")
        return False


def kali_env_pkgs() -> list[str]:
    """Elenco dei tool Kali gia installati (ambiente dell'utente + di root)."""
    return sorted(_kali_installed_pkgs() | _kali_installed_pkgs(True))


def local_images() -> set[str]:
    """Insieme delle immagini container presenti in locale (per lo stato 'fast'
    del menu). Ritorna sia 'repo:tag' sia il solo 'repo', cosi' il pannello puo'
    riconoscere un tool 'container' come installato con un'UNICA chiamata a
    podman (invece di 'podman image exists' per ogni tool)."""
    if not have("podman"):
        return set()
    try:
        r = subprocess.run(["podman", "images", "--format", "{{.Repository}}:{{.Tag}}"],
                           capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return set()
    out = set()
    for ln in r.stdout.split():
        ln = ln.strip()
        if ln and ln != "<none>:<none>":
            out.add(ln)
            out.add(ln.rsplit(":", 1)[0])   # anche senza tag
    return out


def _make_cli_shim(tool: str, log=print) -> None:
    """Crea ~/.local/bin/<bin> per i tool CONTAINERIZZATI (kali/container), il
    cui binario NON sta nel PATH host: cosi' dopo l'installazione il tool si
    lancia anche da un TERMINALE qualsiasi (es. `amap ...`), non solo dal menu.
    Lo shim inoltra a `nxs-tool launch` (installa-se-serve + esegue nel
    container). apk/pip/git non ne hanno bisogno (binario gia' nel PATH).
    NB: ~/.local/bin e' gia' nel PATH della live (vedi home/nexus/.profile)."""
    binname = model.tool_data(tool).get("bin") or tool
    if not binname or not all(c.isalnum() or c in "._+-" for c in binname):
        return                                   # nome non sicuro: niente shim
    try:
        bindir = Path(os.path.expanduser("~")) / ".local" / "bin"
        bindir.mkdir(parents=True, exist_ok=True)
        shim = bindir / binname
        shim.write_text(
            "#!/bin/sh\n"
            f"# NexusSec: shim CLI del tool containerizzato '{tool}' (lo esegue\n"
            "# nel container). Generato automaticamente all'installazione.\n"
            f'exec nxs-tool launch {tool} "$@"\n')
        shim.chmod(0o755)
        log(f"[+] '{binname}' ora disponibile anche da terminale (~/.local/bin).")
    except OSError as e:
        log(f"[!] shim CLI non creato per {tool}: {e}")


# ---------------------------------------------------------------- installazione
def _ensure_apk_deps(tool: str, log=print) -> None:
    """Installa i pacchetti apk RUNTIME dichiarati in 'apk_deps': binari host di
    cui il tool ha bisogno ma che NON arrivano col pip/git install. Esempio:
    enum4linux(-ng) chiama smbclient/rpcclient/nmblookup/net -> apk 'samba-client'.
    Best-effort: un fallimento qui NON annulla l'installazione del tool (il tool
    parte, degradando le funzioni che richiedono i binari mancanti)."""
    deps = list(model.tool_data(tool).get("apk_deps", []))
    if not deps:
        return
    if not have("apk"):
        log(f"[!] apk non disponibile: dipendenze non installate ({' '.join(deps)}).")
        return
    if _persist_active():
        # come per apk_extra: niente --no-cache, cosi' restano in cache per la
        # reinstallazione OFFLINE al boot, e le registriamo per la persistenza.
        log(f"[*] apk add (dipendenze runtime) {' '.join(deps)}")
        if subprocess.run(priv(["apk", "add"] + deps)).returncode == 0:
            _persist_record_apk(deps)
    else:
        log(f"[*] apk add --no-cache (dipendenze runtime) {' '.join(deps)}")
        subprocess.run(priv(["apk", "add", "--no-cache"] + deps))


def _notify(summary: str, body: str = "", urgency: str = "normal") -> None:
    """Notifica desktop best-effort (dunst via notify-send). Solo se c'e' una
    sessione grafica (DISPLAY) e notify-send e' presente; non blocca e non alza
    eccezioni. Usata per dare feedback sulle installazioni on-demand (spesso
    lente al primo avvio, soprattutto i container)."""
    if not os.environ.get("DISPLAY") or not have("notify-send"):
        return
    try:
        subprocess.Popen(["notify-send", "-a", "NexusSec", "-u", urgency,
                          summary, body],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def install(tool: str, log=print) -> bool:
    """Installa il tool (se non gia' presente) dando anche un feedback grafico
    via notifica desktop. La logica vera e' in _install_impl."""
    already = is_installed(tool)
    if not already:
        # Trasparenza: da dove arriva e a quali condizioni (una riga, solo al
        # primo download). Il tool non e' parte di NexusSec: e' dei suoi autori.
        log(_t("tool.src.note") % (tool, _fonte(tool)))
        _notify(f"Installo {tool}...", f"metodo: {_method(tool)}", "low")
    ok = _install_impl(tool, log)
    if ok:
        _lanciatore_apk(tool, log)
    if not already:
        if ok:
            _notify(f"{tool} pronto", "installazione completata", "low")
        else:
            _notify(f"{tool}: installazione fallita",
                    "controlla il terminale", "critical")
    return ok


def _install_impl(tool: str, log=print) -> bool:
    m = _method(tool)
    if m == "git":
        ok = _install_git(tool, log)
        if ok:
            _ensure_apk_deps(tool, log)
        return ok
    if m == "go":
        return _install_go(tool, log)
    if m == "cargo":
        return _install_cargo(tool, log)
    if m == "kali":
        ok = _install_kali(tool, log)
        if ok:
            _make_cli_shim(tool, log)
        return ok
    if m == "container":
        img = _image(tool)
        if not img:
            note = model.tool_data(tool).get("note", "immagine non definita in repo.json")
            log(f"[!] {tool}: {note}")
            return False
        if not have("podman"):
            log("[!] podman non disponibile (apk add podman).")
            return False
        pull = ["podman", "pull", img]
        if _root_tool(tool):
            pull = priv(pull)              # storage di root: serve a catturare
        log(f"[*] {' '.join(pull)}")
        ok = subprocess.run(pull).returncode == 0
        if ok:
            _make_cli_shim(tool, log)
        return ok

    if m == "pip":
        ref = model.tool_data(tool).get("pip", tool)
        extra = model.tool_data(tool).get("build_deps", [])
        if have("pipx"):
            # Alcuni tool pip compilano estensioni C (musl, niente wheel): se la
            # prima pipx install fallisce, _retry_with_build_deps riprova coi
            # compilatori temporanei e poi li rimuove (live snella).
            log(f"[*] pipx install {ref}")
            ok = _retry_with_build_deps(
                lambda: subprocess.run(["pipx", "install", ref]).returncode == 0,
                log, extra)
        elif have("pip3") or have("pip"):
            log(f"[*] pip install --user {ref}")
            ok = _pip_user([ref], log, extra)
        else:
            log("[!] ne' pipx ne' pip disponibili (apk add pipx).")
            return False
        if ok:
            _ensure_apk_deps(tool, log)     # binari host runtime (es. samba-client)
            try:
                _metti_lanciatore(tool)
            except Exception as e:             # noqa: BLE001
                log(f"[*] {tool}: lanciatore non applicato ({e}).")
        return ok

    pkg = _apk_name(tool)
    if not pkg:
        log(f"[!] {tool}: nessun pacchetto apk associato.")
        return False
    if not have("apk"):
        log("[!] apk non disponibile: non e' un sistema Alpine?")
        return False
    # apk_extra: pacchetti companion necessari al pieno funzionamento (es. nmap
    # -> nmap-scripts per gli script NSE / rilevamento debolezze).
    # apk_deps: dipendenze runtime aggiuntive (stesso trattamento; separate solo
    # per chiarezza semantica e riuso col meccanismo pip/git).
    td = model.tool_data(tool)
    pkgs = [pkg] + list(td.get("apk_extra", [])) + list(td.get("apk_deps", []))
    if _persist_active():
        # Persistenza attiva: NON --no-cache, cosi' il pacchetto resta nella cache
        # (su NXSDATA) per la reinstallazione OFFLINE al boot; poi lo registriamo.
        log(f"[*] apk add {' '.join(pkgs)}")
        ok = subprocess.run(priv(["apk", "add"] + pkgs)).returncode == 0
        if ok:
            _persist_record_apk(pkgs)
        return ok
    log(f"[*] apk add --no-cache {' '.join(pkgs)}")
    return subprocess.run(priv(["apk", "add", "--no-cache"] + pkgs)).returncode == 0


def _lanciatore_apk(tool: str, log=print) -> None:
    """Dopo l'install (o se il pacchetto c'era gia'): mette lo script del
    lanciatore per i tool apk che lo prevedono, se manca."""
    if _method(tool) != "apk" or not model.tool_data(tool).get("lanciatore"):
        return
    if (LOCAL_BIN / _bin(tool)).exists():
        return
    try:
        _metti_lanciatore(tool)
    except Exception as e:                     # noqa: BLE001
        log(f"[*] {tool}: lanciatore non applicato ({e}).")


def uninstall(tool: str, log=print) -> bool:
    m = _method(tool)
    if m == "git":
        # se installato via pipx (pacchetto), prova a rimuoverlo da pipx
        if have("pipx"):
            for nm in {_bin(tool), tool}:
                subprocess.run(["pipx", "uninstall", nm],
                               stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        binp = LOCAL_BIN / _bin(tool)
        if binp.exists():
            binp.unlink()
        dest = GIT_BASE / tool
        if dest.exists():
            shutil.rmtree(dest, ignore_errors=True)
        log(f"[*] {tool}: rimosso clone e launcher.")
        return True
    if m in ("go", "cargo"):
        binp = LOCAL_BIN / _bin(tool)
        if binp.exists():
            binp.unlink()
        shutil.rmtree(TOOLS_DATA / tool, ignore_errors=True)   # lanciatore
        log(f"[*] {tool}: binario rimosso da ~/.local/bin.")
        return True
    if m == "kali":
        # NON cancellare l'ambiente condiviso (ci vivono gli altri tool Kali):
        # rimuovo solo QUESTO pacchetto e ricommitto, poi aggiorno lo stato.
        pkg = _kali_pkg(tool)
        r = _kali_root(tool)
        pod = _pod(r)
        if not (have("podman") and _image_exists(KALI_ENV, r)):
            _kali_mark(pkg, False, r)
            log(f"[*] {tool}: ambiente Kali assente, niente da rimuovere.")
            return True
        cname = "nxs-kali-build"
        subprocess.run(pod + ["rm", "-f", cname],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        log(f"[*] apt-get purge {pkg} dall'ambiente Kali condiviso...")
        rc = subprocess.run(pod + ["run", "--name", cname, KALI_ENV, "sh", "-c",
                             f"DEBIAN_FRONTEND=noninteractive apt-get purge -y {pkg} "
                             f"&& apt-get autoremove -y"]).returncode
        if rc == 0:
            subprocess.run(pod + ["commit", cname, KALI_ENV],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run(pod + ["rm", "-f", cname],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        _kali_mark(pkg, False, r)
        return rc == 0
    if m == "container":
        img = _image(tool)
        if img and have("podman"):
            rmi = ["podman", "rmi", img]
            if _root_tool(tool):
                rmi = priv(rmi)
            log(f"[*] {' '.join(rmi)}")
            return subprocess.run(rmi).returncode == 0
        log(f"[!] {tool}: niente immagine da rimuovere.")
        return False
    if m == "pip":
        ref = model.tool_data(tool).get("pip", tool)
        if have("pipx"):
            log(f"[*] pipx uninstall {ref}")
            ok = subprocess.run(["pipx", "uninstall", ref]).returncode == 0
            if (TOOLS_DATA / tool).exists():       # lanciatore: script + dati
                shutil.rmtree(TOOLS_DATA / tool, ignore_errors=True)
                (LOCAL_BIN / _bin(tool)).unlink(missing_ok=True)
            return ok
        log(f"[!] {tool}: rimozione pip manuale (pip uninstall {ref}).")
        return False
    pkg = _apk_name(tool)
    if model.tool_data(tool).get("lanciatore"):
        (LOCAL_BIN / _bin(tool)).unlink(missing_ok=True)
        shutil.rmtree(TOOLS_DATA / tool, ignore_errors=True)
    if pkg and have("apk"):
        log(f"[*] apk del {pkg}")
        ok = subprocess.run(priv(["apk", "del", pkg])).returncode == 0
        if ok:
            # non reinstallarlo piu' al boot
            _persist_forget_apk([pkg] + list(model.tool_data(tool).get("apk_extra", [])))
        return ok
    log(f"[!] {tool}: niente da rimuovere.")
    return False


# ---------------------------------------------------------------- esecuzione
_BWRAP_OK: bool | None = None   # cache del test "bwrap funziona davvero?"


def _bwrap_argv(cmd: list[str]) -> list[str]:
    """Costruisce la riga di comando bwrap COMPLETA, senza decidere se usarla.

    Condivisa da bwrap_works() e da _bwrap(): e' ESSENZIALE che il collaudo usi
    gli STESSI flag del lancio reale, altrimenti un test piu' permissivo passa e
    poi il lancio vero fallisce (bug osservato in VM: il test con solo
    --unshare-pid riusciva, il lancio reale moriva con
    `unshare user ns: No space left on device` e il tool non partiva mai).
    """
    home = os.path.expanduser("~")
    for d in (_loot(), Path(home) / ".config", Path(home) / ".cache", TOOLS_DATA):
        try:
            d.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass
    return [
        "bwrap",
        "--ro-bind", "/", "/",                       # core in sola lettura
        "--dev", "/dev", "--proc", "/proc",
        "--tmpfs", "/tmp",
        "--ro-bind-try", "/tmp/.X11-unix", "/tmp/.X11-unix",
        "--bind-try", str(_loot()), str(_loot()),          # output condiviso
        "--bind-try", f"{home}/.config", f"{home}/.config",
        "--bind-try", f"{home}/.cache", f"{home}/.cache",
        # dati dei lanciatori (regole di hayabusa/capa/yara scaricate al primo
        # uso): l'unica parte di ~/.local scrivibile dalla sandbox
        "--bind-try", str(TOOLS_DATA), str(TOOLS_DATA),
        "--chdir", str(_loot()),
        "--unshare-pid", "--die-with-parent",
    ] + cmd


def bwrap_works() -> bool:
    """Verifica UNA VOLTA che bwrap riesca davvero a creare la sandbox.

    bwrap da utente non privilegiato apre SEMPRE uno user namespace: se il
    kernel li tiene disabilitati o a zero (`user.max_user_namespaces`) fallisce
    con `unshare user ns: No space left on device` e il tool non parte mai.
    Collaudiamo la sandbox COMPLETA (gli stessi flag del lancio reale, vedi
    _bwrap_argv) eseguendo /bin/true: cosi' il risultato del test e' davvero
    predittivo. Se non funziona, i tool girano senza sandbox (fallback).
    """
    global _BWRAP_OK
    if _BWRAP_OK is not None:
        return _BWRAP_OK
    if not have("bwrap"):
        _BWRAP_OK = False
        return False
    try:
        r = subprocess.run(
            _bwrap_argv(["true"]),
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            timeout=15,
        )
        _BWRAP_OK = (r.returncode == 0)
    except (OSError, subprocess.SubprocessError):
        _BWRAP_OK = False
    return _BWRAP_OK


def _bwrap(cmd: list[str]) -> list[str]:
    """Sandbox bwrap ATTIVA DI DEFAULT per i tool apk/pip non privilegiati.

    Tutela il core del sistema: l'intero filesystem e' montato in SOLA LETTURA
    (il tool non puo' modificare /usr, /etc, binari, config). Scrivibili solo:
    /tmp (tmpfs effimero), ~/NexusSec-loot (output), ~/.config e ~/.cache (stato
    del tool). La rete e' CONDIVISA (i tool di rete funzionano) e il socket X e'
    riesposto (tool GUI). Disattivabile con NXS_ISOLATE=0 (debug).

    Se bwrap NON e' utilizzabile su questo kernel (user namespace disabilitati)
    si degrada con grazia: il tool viene restituito SENZA sandbox (meglio un
    tool che gira che un terminale che non fa nulla). Il core resta comunque
    protetto dalla natura live/RAM.
    """
    if os.environ.get("NXS_ISOLATE") == "0" or not bwrap_works():
        return cmd
    return _bwrap_argv(cmd)


def _x11_flags() -> list[str]:
    """Passthrough X11: fa girare anche i tool GRAFICI dell'arsenale Kali dentro
    il container (montando il socket X e passando DISPLAY). Innocuo per i CLI."""
    disp = os.environ.get("DISPLAY")
    if disp and Path("/tmp/.X11-unix").exists():
        return ["-e", f"DISPLAY={disp}", "-v", "/tmp/.X11-unix:/tmp/.X11-unix"] \
            + _xauth_flags(disp)
    return []


def _xauth_flags(disp: str) -> list[str]:
    """Cookie di X per il container: il server X della live (startx) accetta
    solo chi ha il cookie, e il container (soprattutto quello di root dei tool
    di cattura) non ce l'ha. Ne facciamo una copia valida per QUALSIASI nome
    host (famiglia "ffff", ricetta standard) in ~/.cache/nxs, montata in sola
    lettura. Se xauth manca o fallisce: niente cookie (come prima)."""
    if not have("xauth"):
        return []
    try:
        dest = Path(os.path.expanduser("~")) / ".cache" / "nxs" / "xauth-container"
        dest.parent.mkdir(parents=True, exist_ok=True)
        voci = subprocess.run(["xauth", "nlist", disp], capture_output=True,
                              text=True, timeout=5).stdout
        if not voci.strip():
            return []
        voci = "".join("ffff" + r[4:] + "\n" for r in voci.splitlines() if len(r) > 4)
        dest.unlink(missing_ok=True)
        subprocess.run(["xauth", "-f", str(dest), "nmerge", "-"], input=voci,
                       capture_output=True, text=True, timeout=5)
        if not dest.exists():
            return []
        dest.chmod(0o600)       # basta al proprietario: root la legge comunque, e il
                                # container dell'utente gira come l'utente
        return ["-e", "XAUTHORITY=/tmp/.nxs-xauth", "-v", f"{dest}:/tmp/.nxs-xauth:ro"]
    except Exception:                                   # noqa: BLE001
        return []


def _podman_flags(interactive: bool) -> list[str]:
    # -it solo in modo interattivo: per i wizard (output catturato) niente tty.
    return ["podman", "run", "--rm"] + (["-it"] if interactive else []) \
        + ["-v", f"{_loot()}:/loot"]


def _podman_run(tool: str, args: list[str], interactive: bool = True) -> list[str]:
    data = model.tool_data(tool)
    img = _image(tool)
    _loot().mkdir(parents=True, exist_ok=True)
    cmd = _podman_flags(interactive)
    if data.get("privileged"):           # tool che richiedono accesso completo
        cmd += ["--privileged"]
    if data.get("net") == "host":
        cmd += ["--net", "host"]
    # Pubblicazione porte: mappa "ports":["127.0.0.1:5000:5000",...] su -p.
    # AUTOPROTEZIONE: i server web dei tool OSINT (es. PhoneInfoga) vanno esposti
    # SOLO su loopback, mai su 0.0.0.0 (che con --net host sarebbe raggiungibile
    # dalla LAN quando il firewall e' spento durante un pentest).
    for _p in (data.get("ports") or []):
        cmd += ["-p", _p]
    if data.get("workdir"):              # es. zeek: scrive i log nella cartella corrente,
        cmd += ["-w", data["workdir"]]   # che senza -w e' dentro il container (persi)
    if data.get("user"):                 # es. plaso: l'immagine gira come 'ubuntu' e con
        cmd += ["--user", data["user"]]  # podman rootless non scrive in /loot; "root" del
                                         # container = l'utente della live, niente privilegi in piu'
    if data.get("entrypoint"):           # override (es. theHarvester: l'EP e' il server REST)
        cmd += ["--entrypoint", data["entrypoint"]]
    cmd.append(img)
    run_in = data.get("run")
    if run_in:
        cmd += shlex.split(run_in)
    if data.get("root"):
        return priv(cmd + args)
    return cmd + args


def _kali_run(tool: str, args: list[str], interactive: bool = True) -> list[str]:
    data = model.tool_data(tool)
    _loot().mkdir(parents=True, exist_ok=True)
    cmd = _podman_flags(interactive) + _x11_flags()
    if data.get("privileged"):
        cmd += ["--privileged"]
    if data.get("net") == "host":
        cmd += ["--net", "host"]
    if data.get("pid") == "host":         # es. unhide: deve vedere i processi VERI
        cmd += ["--pid", "host"]
    cmd.append(KALI_ENV)                  # ambiente Kali condiviso (accumula i tool)
    cmd += [_bin(tool)] + args
    # cattura/wireless: ambiente di root (doas podman), vedi KALI_STATE_ROOT
    return priv(cmd) if _kali_root(tool) else cmd


def build_cmd(tool: str, args: list[str], interactive: bool = True,
              log=print) -> list[str] | None:
    """Costruisce (senza eseguire) la riga di comando per lanciare un tool.
    Condivisa da run() e dai wizard. interactive=False per output catturato."""
    m = _method(tool)
    if m in ("container", "kali"):
        if not have("podman"):
            log("[!] podman non disponibile (apk add podman).")
            return None
        return _kali_run(tool, args, interactive) if m == "kali" \
            else _podman_run(tool, args, interactive)
    # _which_real IGNORA gli shim di /run/nxs-shims: altrimenti 'exe' sarebbe lo
    # shim stesso, che richiama nxs-tool launch -> ricorsione infinita.
    exe = _which_real(_bin(tool)) or _which_real(tool) or _which_real(_apk_name(tool) or "")
    lanc = LOCAL_BIN / _bin(tool)
    if model.tool_data(tool).get("lanciatore") and lanc.exists():
        exe = str(lanc)                 # lo script del lanciatore, non il binario nudo
    if not exe:
        log(f"[!] {tool}: non installato. Usa 'nxs-tool install {tool}'.")
        return None
    if model.tool_data(tool).get("privileged"):
        # raw socket / monitor mode / sniffing: serve accesso reale -> con
        # privilegi e SENZA bwrap (lo romperebbe). Il core resta protetto dalla
        # natura live/RAM in sola lettura.
        return priv([exe] + args)
    cmd = _bwrap([exe] + args)
    if cmd and cmd[0] != "bwrap" and os.environ.get("NXS_ISOLATE") != "0" \
            and have("bwrap"):
        # bwrap c'e' ma non e' utilizzabile (user namespace off): eseguo senza
        # sandbox invece di lasciare il tool bloccato. Avviso una volta sola.
        log("[!] sandbox bwrap non disponibile su questo kernel "
            "(user namespace disattivati): eseguo il tool SENZA sandbox.")
    return cmd


def run(tool: str, args_string: str = "", log=print, foreground: bool = False) -> bool:
    args = shlex.split(args_string) if args_string else []
    cmd = build_cmd(tool, args, interactive=True, log=log)
    if not cmd:
        return False
    if cmd[0] == "podman":
        log(f"[*] container: {' '.join(cmd)}")
    elif cmd[0] == "bwrap":
        log("[*] sandbox bwrap attiva: filesystem di sistema in sola lettura.")
    elif cmd[0] in ("doas", "sudo"):
        log("[*] tool privilegiato: eseguo con privilegi (no sandbox FS).")
    try:
        (subprocess.run if foreground else subprocess.Popen)(cmd)
        return True
    except (FileNotFoundError, OSError) as e:
        log(f"[!] avvio fallito: {e}")
        return False


def launch(tool: str, args_string: str = "", log=print) -> bool:
    """Installa-se-serve e poi esegue. Pensato per girare in un terminale
    (voce di menu del pannello)."""
    # Perimetro autorizzato: con il limite acceso un bersaglio fuori dal
    # perimetro blocca il lancio (e resta nel registro). Mai bloccare per un
    # errore del controllo stesso.
    try:
        from nxs_profiles import perimetro
        if not perimetro.controlla(tool, args_string, log=log):
            return False
    except Exception:                                   # noqa: BLE001
        pass
    if not is_installed(tool):
        log(f"[*] {tool} non presente: lo ottengo ({_method(tool)})...")
        if not install(tool, log):
            return False
    # Registro degli incarichi (punto 6): orario, comando, esito, file prodotti
    # con impronte. Se il registro non e' disponibile si lancia comunque.
    try:
        from nxs_profiles import registro
    except Exception:                                   # noqa: BLE001
        return run(tool, args_string, log, foreground=True)
    with registro.Lancio(tool, args_string, _method(tool)) as reg:
        ok = run(tool, args_string, log, foreground=True)
        reg.rc = "ok" if ok else "fallito"
    return ok
