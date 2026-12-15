#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Versione ONLINE (sito su GitHub Pages) dei «Percorsi di lavoro».

Stessi testi della guida offline (build/guide/percorsi.py) ma con l'aspetto
del manuale del sito: contenuto centrato, indice laterale fisso, lingua e
tema in alto a destra, pulsante «torna in cima». Una pagina per lingua.

Uso:  python3 build/make-percorsi-web.py DOCS
      (DOCS = cartella docs/ del ramo main, es. il worktree di main)
Scrive DOCS/guide/percorsi/<lingua>/index.html + DOCS/guide/percorsi/index.html
(sceglie la lingua: quella salvata, poi quella del browser).
"""
import html
import importlib.util
import os
import sys

RADICE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LINGUE = ("it", "en", "fr", "es", "de")

TESTI = {
    "occhiello": {"it": "NexusSec OS · Percorsi di lavoro", "en": "NexusSec OS · Work paths",
                  "fr": "NexusSec OS · Parcours de travail", "es": "NexusSec OS · Recorridos de trabajo",
                  "de": "NexusSec OS · Arbeitswege"},
    "sito": {"it": "Sito", "en": "Site", "fr": "Site", "es": "Sitio", "de": "Website"},
    "manuale": {"it": "Manuale", "en": "Manual", "fr": "Manuel", "es": "Manual", "de": "Handbuch"},
    "tema": {"it": "Tema chiaro/scuro", "en": "Light/dark theme", "fr": "Thème clair/sombre",
             "es": "Tema claro/oscuro", "de": "Helles/dunkles Design"},
    "cima": {"it": "Torna in cima", "en": "Back to top", "fr": "Retour en haut",
             "es": "Volver arriba", "de": "Nach oben"},
    "offline": {"it": "Nella distro: menu → «Percorsi di lavoro» o <code>nxs-percorsi</code>, anche senza rete.",
                "en": "In the distro: menu → “Work paths” or <code>nxs-percorsi</code>, offline too.",
                "fr": "Dans la distribution : menu → « Parcours de travail » ou <code>nxs-percorsi</code>, même hors ligne.",
                "es": "En la distro: menú → «Recorridos de trabajo» o <code>nxs-percorsi</code>, también sin red.",
                "de": "In der Distribution: Menü → „Arbeitswege“ oder <code>nxs-percorsi</code>, auch offline."},
}

CSS = """
:root{
  --bg:#f5f8fb; --panel:#ffffff; --ink:#0b1a24; --muted:#5a7382; --line:#d5e2ea;
  --accent:#0088a8; --accent-ink:#006b82; --chip:#eef4f7; --sec:#eaf3f7; --warn:#9a7a1a;
  --mono:ui-monospace,"Cascadia Mono","Roboto Mono",Menlo,Consolas,monospace;
  --sans:"Inter",-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,system-ui,sans-serif;
}
@media (prefers-color-scheme:dark){:root:not([data-theme="light"]){
  --bg:#050a14; --panel:#0a1a26; --ink:#c8f5ff; --muted:#5a8a9a; --line:#1a3a52;
  --accent:#00e5ff; --accent-ink:#8fe9ff; --chip:#0e2230; --sec:#0d2432; --warn:#e0b83a;
}}
:root[data-theme="dark"]{
  --bg:#050a14; --panel:#0a1a26; --ink:#c8f5ff; --muted:#5a8a9a; --line:#1a3a52;
  --accent:#00e5ff; --accent-ink:#8fe9ff; --chip:#0e2230; --sec:#0d2432; --warn:#e0b83a;
}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:var(--sans);line-height:1.62;
  -webkit-font-smoothing:antialiased}
.wrap{max-width:1080px;margin:0 auto;padding:0 24px}
header.hero{border-bottom:2px solid var(--accent);padding:56px 0 28px;margin-bottom:8px}
.eyebrow{font-family:var(--mono);font-size:12px;letter-spacing:.24em;text-transform:uppercase;
  color:var(--accent-ink);margin:0 0 14px}
h1{font-size:clamp(30px,5vw,50px);line-height:1.05;margin:0 0 14px;letter-spacing:-.015em;font-weight:800}
.hero p{color:var(--muted);max-width:64ch;margin:8px 0 0;font-size:16px}
.layout{display:grid;grid-template-columns:220px 1fr;gap:40px;align-items:start;margin:40px 0 80px}
nav.toc{position:sticky;top:24px;font-size:14px}
nav.toc ol{list-style:none;margin:0;padding:0}
nav.toc a{display:block;padding:6px 0 6px 12px;color:var(--muted);text-decoration:none;
  border-left:2px solid transparent;transition:.15s}
nav.toc a:hover{color:var(--ink);border-left-color:var(--accent)}
main{min-width:0}
section{margin:0 0 44px;scroll-margin-top:24px}
h2{font-size:24px;margin:0 0 6px;letter-spacing:-.01em;font-weight:700}
p{margin:10px 0}
a{color:var(--accent-ink)}
code{font-family:var(--mono);font-size:.88em;background:var(--chip);border:1px solid var(--line);
  border-radius:5px;padding:1px 6px;overflow-wrap:anywhere}
ul{margin:10px 0;padding-left:22px}
li{margin:6px 0}
ol.passi{list-style:none;counter-reset:passo;margin:14px 0;padding:0}
ol.passi>li{counter-increment:passo;position:relative;padding:12px 16px 12px 54px;margin:10px 0;
  background:var(--panel);border:1px solid var(--line);border-radius:10px}
ol.passi>li::before{content:counter(passo);position:absolute;left:14px;top:11px;width:28px;height:28px;
  border-radius:50%;background:var(--accent);color:var(--bg);font-family:var(--mono);font-weight:700;
  font-size:14px;line-height:28px;text-align:center}
.tip{border-left:3px solid var(--accent);background:var(--sec);border-radius:0 10px 10px 0;
  padding:12px 16px;margin:16px 0;font-size:14.5px}
table{width:100%;border-collapse:collapse;font-size:14px;margin:14px 0}
th,td{text-align:left;padding:9px 12px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
footer{border-top:1px solid var(--line);padding:24px 0 60px;color:var(--muted);font-size:13px}
@media(max-width:820px){.layout{grid-template-columns:1fr}nav.toc{position:static}}
.i18nbar{position:fixed;top:14px;right:16px;z-index:50;display:flex;gap:6px;flex-wrap:wrap;justify-content:flex-end}
.i18nbar a,.i18nbar button,.i18nbar span{font-family:var(--mono);font-size:12px;letter-spacing:.08em;
  color:var(--accent-ink);background:var(--panel);border:1px solid var(--line);border-radius:6px;
  padding:6px 10px;cursor:pointer;text-decoration:none;line-height:1.2}
.i18nbar a:hover,.i18nbar button:hover{border-color:var(--accent)}
.i18nbar .lng{display:flex;gap:0}
.i18nbar .lng a,.i18nbar .lng span{border-radius:0;margin-left:-1px}
.i18nbar .lng :first-child{border-radius:6px 0 0 6px;margin-left:0}
.i18nbar .lng :last-child{border-radius:0 6px 6px 0}
.i18nbar .lng span{background:var(--accent);color:var(--bg);border-color:var(--accent);cursor:default}
.i18nbar .themebtn{font-size:15px;padding:4px 9px}
#nxs-totop{position:fixed;right:18px;bottom:18px;width:44px;height:44px;border:none;border-radius:50%;
  background:var(--accent);color:var(--bg);font-size:22px;line-height:44px;padding:0;cursor:pointer;
  box-shadow:0 4px 14px rgba(0,0,0,.35);opacity:0;visibility:hidden;transform:translateY(8px);
  transition:opacity .2s,transform .2s,visibility .2s;z-index:9999}
#nxs-totop.show{opacity:.92;visibility:visible;transform:none}
#nxs-totop:hover{opacity:1}
@media print{#nxs-totop,.i18nbar{display:none}}
@media(max-width:820px){header.hero{padding-top:84px}}
"""

TESTA = """<script>
(function(){ try{
  var th=localStorage.getItem("nx_site_theme"); if(th){ document.documentElement.setAttribute("data-theme", th); }
}catch(e){} })();
</script>"""

CODA = """<script>
(function(){
  var el=document.documentElement;
  function eff(){ var t=el.getAttribute("data-theme"); if(t) return t;
    return (window.matchMedia && matchMedia("(prefers-color-scheme: dark)").matches)?"dark":"light"; }
  var tb=document.getElementById("themeBtn");
  if(tb) tb.addEventListener("click",function(){ var t=eff()==="light"?"dark":"light";
    el.setAttribute("data-theme",t); try{localStorage.setItem("nx_site_theme",t);}catch(e){} });
  // cambio lingua: ricorda la scelta e tiene la sezione in cui si e'
  var ls=document.querySelectorAll(".lng a");
  for(var i=0;i<ls.length;i++) ls[i].addEventListener("click",function(ev){
    var l=this.getAttribute("data-l");
    try{ localStorage.setItem("nx_percorsi_lang",l); if(l==="it"||l==="en") localStorage.setItem("nx_site_lang",l); }catch(e){}
    if(location.hash){ ev.preventDefault(); location.href=this.getAttribute("href")+location.hash; }
  });
  var b=document.getElementById("nxs-totop");
  function t(){ (window.scrollY>400)?b.classList.add("show"):b.classList.remove("show"); }
  window.addEventListener("scroll",t,{passive:true}); t();
  b.addEventListener("click",function(){ window.scrollTo({top:0,behavior:"smooth"}); });
})();
</script>"""


def carica():
    p = os.path.join(RADICE, "build", "guide", "percorsi.py")
    spec = importlib.util.spec_from_file_location("percorsi", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def pagina(m, l):
    sez = m.SEZIONI[l]
    e = html.escape
    lng = "".join(('<span>%s</span>' % x.upper()) if x == l else
                  ('<a href="../%s/index.html" data-l="%s" hreflang="%s">%s</a>' % (x, x, x, x.upper()))
                  for x in LINGUE)
    out = ["<!DOCTYPE html>",
           "<!-- SPDX-License-Identifier: AGPL-3.0-or-later",
           "     Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.",
           "     GENERATO da build/make-percorsi-web.py (ramo master): modificare build/guide/percorsi.py -->",
           '<html lang="%s"><head><meta charset="utf-8">' % l,
           '<meta name="viewport" content="width=device-width, initial-scale=1">',
           "<title>NexusSec OS — %s</title>" % e(m.TITOLO[l]),
           '<link rel="icon" href="../../../favicon.ico" sizes="any">',
           '<link rel="icon" type="image/png" href="../../../favicon-32.png">',
           TESTA, "<style>" + CSS + "</style></head>", "<body>",
           '<div class="i18nbar">',
           '  <a href="../../../index.html">&#8962; %s</a>' % e(TESTI["sito"][l]),
           '  <a href="../../../manuale.html">%s</a>' % e(TESTI["manuale"][l]),
           '  <div class="lng">%s</div>' % lng,
           '  <button class="themebtn" id="themeBtn" type="button" title="%s" aria-label="%s">&#127765;</button>'
           % (e(TESTI["tema"][l]), e(TESTI["tema"][l])),
           "</div>",
           '<div class="wrap">',
           '<header class="hero">',
           '  <p class="eyebrow">%s</p>' % e(TESTI["occhiello"][l]),
           "  <h1>%s</h1>" % e(m.TITOLO[l]),
           "  <p>%s</p>" % e(m.SUB[l]),
           "  <p>%s</p>" % TESTI["offline"][l],
           "</header>",
           '<div class="layout">', '<nav class="toc"><ol>']
    for a, titolo, _ in sez:
        out.append('  <li><a href="#%s">%s</a></li>' % (a, e(titolo)))
    out += ["</ol></nav>", "<main>"]
    for a, titolo, corpo in sez:
        out += ['<section id="%s">' % a, "  <h2>%s</h2>" % e(titolo), corpo.strip(), "</section>"]
    out += ["</main>", "</div>",
            "<footer>NexusSec OS — %s · <code>github.com/RedRider21/NexusSec-OS</code></footer>" % e(m.TITOLO[l]),
            "</div>",
            '<button id="nxs-totop" aria-label="%s" title="%s">↑</button>' % (e(TESTI["cima"][l]), e(TESTI["cima"][l])),
            CODA, "</body></html>"]
    return "\n".join(out) + "\n"


SCEGLI = """<!DOCTYPE html>
<!-- SPDX-License-Identifier: AGPL-3.0-or-later
     Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
     GENERATO da build/make-percorsi-web.py: porta alla lingua salvata o del browser. -->
<html><head><meta charset="utf-8"><title>NexusSec OS — Percorsi di lavoro</title>
<script>
(function(){ var ok=["it","en","fr","es","de"], l=null;
  try{ l=localStorage.getItem("nx_percorsi_lang")||localStorage.getItem("nx_site_lang"); }catch(e){}
  if(ok.indexOf(l)<0){ l=(navigator.language||"it").slice(0,2); }
  if(ok.indexOf(l)<0){ l="en"; }
  location.replace(l+"/index.html"+location.hash); })();
</script></head>
<body><p><a href="it/index.html">Italiano</a> · <a href="en/index.html">English</a> ·
<a href="fr/index.html">Français</a> · <a href="es/index.html">Español</a> · <a href="de/index.html">Deutsch</a></p></body></html>
"""


def main():
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        sys.exit("uso: make-percorsi-web.py CARTELLA_DOCS")
    m = carica()
    base = os.path.join(sys.argv[1], "guide", "percorsi")
    for l in LINGUE:
        d = os.path.join(base, l)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
            f.write(pagina(m, l))
    with open(os.path.join(base, "index.html"), "w", encoding="utf-8") as f:
        f.write(SCEGLI)
    print("percorsi online: %d lingue in %s" % (len(LINGUE), base))


if __name__ == "__main__":
    main()
