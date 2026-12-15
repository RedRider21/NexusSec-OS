#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Genera le guide offline degli strumenti (Presidio NIS2, Casi forensi).

Sorgente: build/guide/<app>.py (TITOLO, SUB, SEZIONI per lingua, stesse
ancore in tutte le lingue). Uscita: overlay/usr/local/share/nexussec/guide/
<app>/<lingua>/index.html + guida.css comune (stesso stile della guida di
HORUS). Le apre il pulsante «?» delle finestre (nxs_cc.guida.apri).

Uso:  python3 build/make-guide-strumenti.py      (rigenera tutto)
"""
import html
import importlib.util
import os
import sys

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SORG = os.path.join(RADICE, "build", "guide")
DEST = os.path.join(RADICE, "overlay", "usr", "local", "share", "nexussec", "guide")
CSS_HORUS = os.path.join(RADICE, "overlay", "usr", "local", "lib", "nxs_horus", "web", "guida", "guida.css")
LINGUE = ("it", "en", "fr", "es", "de")
APPS = ("presidio", "casi", "perimetro", "relazione", "percorsi", "purple")


def carica(nome):
    spec = importlib.util.spec_from_file_location("guida_" + nome, os.path.join(SORG, nome + ".py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def pagina(m, lingua):
    sez = m.SEZIONI[lingua]
    ancore = [s[0] for s in sez]
    for l in LINGUE:                       # stesse ancore ovunque
        if [s[0] for s in m.SEZIONI[l]] != ancore:
            sys.exit("ancore diverse fra it e %s" % l)
    flow = ""
    if hasattr(m, "FLOW"):
        flow = '<div class="flow">' + '<i>→</i>'.join("<span>%s</span>" % html.escape(x)
                                                       for x in m.FLOW[lingua]) + "</div>"
    out = ["<!DOCTYPE html>",
           "<!-- SPDX-License-Identifier: AGPL-3.0-or-later",
           "     Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.",
           "     GENERATO da build/make-guide-strumenti.py: modificare build/guide/*.py -->",
           '<html lang="%s"><head><meta charset="utf-8">' % lingua,
           '<meta name="viewport" content="width=device-width, initial-scale=1">',
           "<title>%s</title>" % html.escape(m.TITOLO[lingua]),
           '<link rel="stylesheet" href="../../guida.css"></head>',
           "<body>", "<nav><b>%s</b>" % m.NAV]
    for a, titolo, _ in sez:
        out.append('  <a href="#%s">%s</a>' % (a, html.escape(titolo)))
    out.append('  <p class="lingue">' + " ".join(
        ('<a href="../%s/index.html">%s</a>' % (l, l.upper())) if l != lingua else "<span>%s</span>" % l.upper()
        for l in LINGUE) + "</p>")
    out.append("</nav>")
    out.append("<main>")
    out.append("<h1>%s</h1>" % html.escape(m.TITOLO[lingua]))
    out.append('<p class="sub">%s</p>' % html.escape(m.SUB[lingua]))
    for a, titolo, corpo in sez:
        out.append('<h2 id="%s">%s</h2>' % (a, html.escape(titolo)))
        out.append(corpo.strip().replace("{flow}", flow))
    out.append("</main></body></html>")
    return "\n".join(out) + "\n"


def main():
    os.makedirs(DEST, exist_ok=True)
    css = open(CSS_HORUS, encoding="utf-8").read()
    css = css.replace("Guida di HORUS (pagine aperte dal pulsante «?»)",
                      "Guide offline degli strumenti NexusSec (copia dello stile della guida di HORUS)")
    css += ("nav .lingue { margin: 14px 6px 0; font-size: 12px; }\n"
            "nav .lingue a, nav .lingue span { display: inline; padding: 2px 4px; }\n"
            "nav .lingue span { color: #00e5ff; }\n"
            "main a { color: #7fd6ff; }\n"
            "main a:hover { color: #c8f5ff; }\n")
    open(os.path.join(DEST, "guida.css"), "w", encoding="utf-8").write(css)
    for app in APPS:
        m = carica(app)
        for l in LINGUE:
            d = os.path.join(DEST, app, l)
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
                f.write(pagina(m, l))
        print("%s: %d lingue, %d sezioni" % (app, len(LINGUE), len(m.SEZIONI["it"])))


if __name__ == "__main__":
    main()
