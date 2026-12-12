# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
""""Aggiungi al desktop": mette sul desktop il lanciatore di una voce di menu.

Due casi:
- la voce viene da un file .desktop installato (applicazioni): se ne COPIA
  il file, cosi' restano traduzioni, icona e opzioni originali;
- la voce e' un comando di NexusSec (Terminale, HORUS, uno strumento del
  catalogo...): si SCRIVE un .desktop nuovo con nome, icona e comando.

Il desktop (nxs-files --desktop) sorveglia la cartella: l'icona compare da
sola, nel primo posto libero. Niente GTK qui: si collauda anche da riga di
comando."""
from __future__ import annotations

import re
import shlex
import shutil
from pathlib import Path

from nxs_files import paths


def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "voce"


def _gia_presente(cartella: Path, exec_line: str, src: Path | None) -> Path | None:
    """Stessa voce gia' sul desktop? (stesso file d'origine o stesso Exec)"""
    for f in cartella.glob("*.desktop"):
        if src is not None and f.name == src.name:
            return f
        try:
            for riga in f.read_text(errors="replace").splitlines():
                if riga.startswith("Exec=") and riga[5:].strip() == exec_line:
                    return f
        except OSError:
            continue
    return None


def add_to_desktop(name: str, icon: str | None = None, argv=None,
                   src: str | None = None, cartella: Path | None = None):
    """Crea il lanciatore. Ritorna (percorso, nuovo): nuovo=False se la voce
    era gia' sul desktop (non si duplica). Solleva OSError se non si puo'
    scrivere."""
    cartella = Path(cartella or paths.desktop_dir())
    cartella.mkdir(parents=True, exist_ok=True)
    srcp = Path(src) if src else None
    exec_line = shlex.join(argv) if argv else ""
    if srcp is not None:
        try:
            for riga in srcp.read_text(errors="replace").splitlines():
                if riga.startswith("Exec="):
                    exec_line = riga[5:].strip()
                    break
        except OSError:
            pass
    esiste = _gia_presente(cartella, exec_line, srcp)
    if esiste is not None:
        return esiste, False

    if srcp is not None and srcp.is_file():
        dest = cartella / srcp.name
        shutil.copyfile(srcp, dest)
    else:
        if not argv:
            raise ValueError("serve un comando o un file .desktop")
        # le icone "-symbolic" del menu sono glifi monocromi (neri sullo
        # sfondo scuro del desktop): sul desktop si usa la variante a colori
        if icon and icon.endswith("-symbolic"):
            icon = icon[:-len("-symbolic")]
        base = "nxs-menu-" + _slug(name)
        dest = cartella / (base + ".desktop")
        n = 2
        while dest.exists():
            dest = cartella / ("%s-%d.desktop" % (base, n))
            n += 1
        testo = ("[Desktop Entry]\nType=Application\nVersion=1.0\n"
                 "Name=%s\nExec=%s\nIcon=%s\nTerminal=false\n"
                 % (name.replace("\n", " "), exec_line,
                    icon or "application-x-executable"))
        dest.write_text(testo)
    try:
        dest.chmod(0o755)      # lanciatore "fidato" (come fanno gli altri DE)
    except OSError:
        pass
    return dest, True
