# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS (portato da Vesper).
"""Avvio del file manager: `python3 -m nxs_files` (nxs-files).

    nxs-files [CARTELLA ...]          finestra di gestione file
    nxs-files --desktop               sfondo e icone del desktop
    nxs-files --arrange on|off|toggle allineamento automatico delle icone
    nxs-files --desktop-menu          sottomenu "Icone del desktop" (pipe menu Openbox)
"""
import sys
from xml.sax.saxutils import quoteattr


def _arrange(arg: str) -> int:
    from nxs_files.desktop import read_arrange, write_arrange
    cur = bool(read_arrange())
    if arg == "toggle":
        on = not cur
    elif arg in ("on", "1", "si", "yes"):
        on = True
    elif arg in ("off", "0", "no"):
        on = False
    else:
        print("uso: nxs-files --arrange on|off|toggle", file=sys.stderr)
        return 2
    write_arrange(on)          # il desktop sorveglia il file e si riordina
    return 0


def _desktop_menu() -> int:
    """XML del pipe menu di Openbox: le voci mostrano lo stato attuale."""
    from nxs_files.desktop import read_arrange, label
    on = bool(read_arrange())
    mark = "✓ " if on else "    "
    voce = mark + label("fm.auto_arrange", "Allinea automaticamente")
    print('<openbox_pipe_menu>')
    print('<item label=%s><action name="Execute"><command>nxs-files --arrange toggle'
          '</command></action></item>' % quoteattr(voce))
    print('</openbox_pipe_menu>')
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] == ["--arrange"]:
        return _arrange(argv[1] if len(argv) > 1 else "toggle")
    if argv[:1] == ["--desktop-menu"]:
        return _desktop_menu()
    if "--desktop" in argv:
        from .desktop import main as desktop_main
        argv.remove("--desktop")
        return desktop_main(argv)
    if argv and argv[0] in ("-h", "--help"):
        print(__doc__.strip())
        return 0
    from .window import main as window_main
    return window_main(argv)


raise SystemExit(main())
