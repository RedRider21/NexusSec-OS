# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Mappa dell'incarico: grafo di host, servizi, reperti e credenziali.

Stessi dati della relazione (model.raccogli + revisione: i «falsi positivi»
non compaiono), disegnati come grafo in una pagina HTML AUTONOMA (SVG + JS
nel file, nessuna risorsa esterna: si apre offline e si allega alla pratica).

    incarico -> host -> servizio (porta/protocollo) -> reperto
                     \\-> reperto senza porta          \\-> credenziale

Colore dell'host = reperto piu' grave che lo riguarda; bordo tratteggiato
rosso = host fuori dal perimetro. Le password restano mascherate (come nella
relazione: arrivano gia' mascherate da model).
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import html
import json
import os

from nxs_relazione import model as M
from nxs_relazione.report import _Testi, titolo, rimedio

COLORI = {"critica": "#d0103a", "alta": "#ff5a5a", "media": "#f0a020",
          "bassa": "#4a9be8", "info": "#7d8b99", "": "#4f7f8f"}
MAX_REPERTI = 600          # oltre, la mappa diventa illeggibile: restano i piu' gravi


def dati(cartella=None, includi_info=True, lingua="it"):
    """{"nodi": [...], "archi": [[da, a], ...], "conteggi": {...}} per la pagina."""
    T = _Testi(lingua)
    rac = M.raccogli(cartella)
    rev = M.revisione()
    try:
        from nxs_profiles import perimetro as P
        per = P.carica()
    except Exception:                                   # noqa: BLE001
        per = {}
    reperti = [r for r in M.ordina(rac.reperti.values())
               if rev.get(r["id"], {}).get("stato") != "falso"
               and (includi_info or r["gravita"] != "info")][:MAX_REPERTI]

    nodi, archi, visti = [], [], set()

    def nodo(nid, tipo, etichetta, **extra):
        if nid not in visti:
            visti.add(nid)
            nodi.append(dict(id=nid, tipo=tipo, label=etichetta, **extra))
        return nid

    radice = nodo("inc", "incarico", per.get("committente") or per.get("incarico") or T("rl.map.engagement"),
                  info=[(T("pe.f.job"), per.get("incarico", "")), (T("pe.f.client"), per.get("committente", "")),
                        (T("pe.f.ref"), per.get("riferimento", ""))])

    peggiore = {}
    for r in reperti:
        if r["host"]:
            g = peggiore.get(r["host"])
            if g is None or M._ORDINE[r["gravita"]] < M._ORDINE[g]:
                peggiore[r["host"]] = r["gravita"]

    def host(ip):
        h = rac.host.get(ip, {"nomi": set(), "os": "", "porte": {}})
        nid = "h|" + ip
        if nid not in visti:
            nomi = sorted(h["nomi"])
            nodo(nid, "host", ip, grav=peggiore.get(ip, ""), fuori=M.fuori_perimetro(ip),
                 info=[(T("rl.map.names"), ", ".join(nomi)), ("OS", h.get("os", "")),
                       (T("rl.map.services"), str(len(h["porte"])))])
            archi.append([radice, nid])
        return nid

    def servizio(ip, chiave):
        p = rac.host.get(ip, {}).get("porte", {}).get(chiave, {})
        nid = "s|%s|%s" % (ip, chiave)
        if nid not in visti:
            descr = " ".join(x for x in (p.get("prodotto", ""), p.get("versione", "")) if x)
            nodo(nid, "servizio", "%s %s" % (chiave, p.get("servizio", "")),
                 info=[(T("rl.map.service"), p.get("servizio", "")), (T("rl.map.product"), descr),
                       (T("rl.map.sources"), ", ".join(sorted(p.get("fonti", ()))))])
            archi.append([host(ip), nid])
        return nid

    for ip in sorted(rac.host):
        host(ip)
        for k in sorted(rac.host[ip]["porte"], key=lambda x: (len(x), x)):
            servizio(ip, k)

    for r in reperti:
        padre = radice
        if r["host"]:
            padre = host(r["host"])
            if r["porta"]:
                porte = rac.host.get(r["host"], {}).get("porte", {})
                k = next((k for k in porte if k.split("/")[0] == r["porta"]), None)
                padre = servizio(r["host"], k) if k else padre
        nid = nodo("r|" + r["id"], "reperto", titolo(r, T)[:70], grav=r["gravita"],
                   host=r["host"],
                   info=[(T("rl.map.severity"), T("rl.sev." + r["gravita"])
                          + (" · CVSS %.1f" % r["cvss"] if r["cvss"] else "")),
                         (T("rl.map.where"), r["host"] + (":" + r["porta"] if r["porta"] else "")),
                         (T("rl.map.tools"), ", ".join(sorted(x for x in r["strumenti"] if x))),
                         (T("rl.map.evidence"), r["evidenza"][:600]),
                         (T("rl.map.fix"), rimedio(r, T)[:600]),
                         (T("rl.map.review"), T("rl.st." + rev[r["id"]]["stato"])
                          if rev.get(r["id"], {}).get("stato") else "—")])
        archi.append([padre, nid])

    for i, c in enumerate(rac.credenziali):
        k = "%s/tcp" % c["porta"]
        padre = servizio(c["host"], k) if k in rac.host.get(c["host"], {}).get("porte", {}) else host(c["host"])
        nid = nodo("c|%d" % i, "credenziale", "%s / %s" % (c["utente"], c["password"]),
                   info=[(T("rl.map.service"), c.get("servizio", "")), (T("rl.map.user"), c["utente"]),
                         (T("rl.map.password"), c["password"]), (T("rl.map.sources"), c.get("fonte", ""))])
        archi.append([padre, nid])

    cnt = {"host": sum(1 for n in nodi if n["tipo"] == "host"),
           "servizi": sum(1 for n in nodi if n["tipo"] == "servizio"),
           "reperti": len(reperti), "credenziali": len(rac.credenziali),
           "fuori": sum(1 for n in nodi if n.get("fuori"))}
    return {"nodi": nodi, "archi": archi, "conteggi": cnt}


def genera(lingua="it", cartella=None, includi_info=True):
    """Ritorna (html, dati)."""
    T = _Testi(lingua)
    d = dati(cartella, includi_info, lingua)
    testi = {k: T("rl.map." + k) for k in (
        "engagement", "host", "service", "finding", "cred", "out", "show", "services", "creds",
        "details", "click", "findings_of", "reset", "empty", "none")}
    testi.update({"sev." + g: T("rl.sev." + g) for g in M.GRAVITA})
    c = d["conteggi"]
    sotto = T("rl.map.generated", d=_dt.datetime.now().strftime("%d/%m/%Y %H:%M"), h=c["host"],
              s=c["servizi"], r=c["reperti"], c=c["credenziali"])
    pagina = _MODELLO.replace("@LANG@", html.escape(lingua)) \
        .replace("@TITOLO@", html.escape(T("rl.ui.map"))) \
        .replace("@SOTTO@", html.escape(sotto)) \
        .replace("@AIUTO@", html.escape(T("rl.ui.map_sub"))) \
        .replace("@DATI@", json.dumps(d, ensure_ascii=False).replace("</", "<\\/")) \
        .replace("@TESTI@", json.dumps(testi, ensure_ascii=False).replace("</", "<\\/")) \
        .replace("@COLORI@", json.dumps(COLORI))
    return pagina, d


def salva(lingua="it", cartella=None, includi_info=True, dest=None):
    doc, d = genera(lingua, cartella, includi_info)
    M.cartella_rel().mkdir(parents=True, exist_ok=True)
    dest = dest or str(M.cartella_rel() / ("mappa-incarico-%s.html" % _dt.datetime.now().strftime("%Y%m%d-%H%M%S")))
    with open(dest, "w", encoding="utf-8") as f:
        f.write(doc)
    impronta = hashlib.sha256(doc.encode("utf-8")).hexdigest()
    try:
        from nxs_profiles import registro
        registro.annota("mappa-incarico", file=os.path.abspath(dest), sha256=impronta,
                        **{k: v for k, v in d["conteggi"].items()})
    except Exception:                                   # noqa: BLE001
        pass
    return dest, impronta, d


_MODELLO = r"""<!DOCTYPE html>
<html lang="@LANG@"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>@TITOLO@</title>
<style>
:root{--bg:#050a14;--pan:#0a1a26;--txt:#c8f5ff;--ten:#5a8a9a;--bor:#1a3a52;--acc:#00e5ff}
*{box-sizing:border-box}html,body{margin:0;height:100%;background:var(--bg);color:var(--txt);
font:13px "DejaVu Sans",sans-serif;overflow:hidden}
header{position:absolute;left:0;right:0;top:0;padding:10px 16px;background:var(--pan);
border-bottom:1px solid var(--bor);display:flex;gap:16px;align-items:center;flex-wrap:wrap;z-index:2}
h1{margin:0;font-size:16px;color:var(--acc)}.sub{color:var(--ten);font-size:12px}
.sp{flex:1}label{color:var(--txt);font-size:12px;margin-right:8px;cursor:pointer;white-space:nowrap}
.dot{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:4px;vertical-align:-1px}
button{background:#0d1622;color:var(--txt);border:1px solid #17293a;border-radius:8px;padding:5px 12px;cursor:pointer}
button:hover{border-color:var(--acc)}
svg{position:absolute;left:0;top:0;width:100%;height:100%;cursor:grab}svg.pan{cursor:grabbing}
.lk{stroke:#1f4058;stroke-width:1.2}.lk.hl{stroke:var(--acc);stroke-width:2}
.nd text{fill:var(--txt);font-size:var(--fs,11px);paint-order:stroke;stroke:#050a14;stroke-width:3px;pointer-events:none}
.nd circle,.nd rect{cursor:pointer;stroke:#050a14;stroke-width:1.5}.nd.sel circle,.nd.sel rect{stroke:#fff;stroke-width:3}
.nd.fuori circle{stroke:#ff5a8a;stroke-width:3;stroke-dasharray:4 3}.nd.dim{opacity:.18}
aside{position:absolute;right:12px;top:70px;width:340px;max-height:calc(100% - 90px);overflow:auto;
background:#0a1422ee;border:1px solid var(--bor);border-radius:10px;padding:12px 14px;z-index:2}
aside h2{margin:0 0 8px;font-size:14px;color:var(--acc);word-break:break-word}
aside dl{margin:0;display:grid;grid-template-columns:96px 1fr;gap:5px 8px}aside dt{color:var(--ten)}
aside dd{margin:0;white-space:pre-wrap;word-break:break-word}.hint{color:var(--ten);font-size:12px}
aside ul{padding-left:18px;margin:6px 0}aside li{margin:3px 0;cursor:pointer}aside li:hover{color:var(--acc)}
.vuoto{position:absolute;top:45%;width:100%;text-align:center;color:var(--ten);font-size:15px}
@media print{header button,aside{display:none}}
</style></head><body>
<header><div><h1>@TITOLO@</h1><div class="sub">@SOTTO@</div></div><div class="sp"></div>
<div id="filtri"></div><button id="reset"></button></header>
<svg id="svg"><g id="vista"><g id="archi"></g><g id="nodi"></g></g></svg>
<aside id="pan"><p class="hint">@AIUTO@</p></aside>
<script>
"use strict";
const D=@DATI@, T=@TESTI@, C=@COLORI@;
const NS="http://www.w3.org/2000/svg", svg=document.getElementById("svg"), vista=document.getElementById("vista");
const gA=document.getElementById("archi"), gN=document.getElementById("nodi"), pan=document.getElementById("pan");
const R={incarico:22,host:15,servizio:8,reperto:7,credenziale:7};
const mostra={servizio:true,credenziale:true};["critica","alta","media","bassa","info"].forEach(g=>mostra["g:"+g]=true);
const byId={};D.nodi.forEach(n=>{byId[n.id]=n;n.vic=[];});
D.archi.forEach(([a,b])=>{if(byId[a]&&byId[b]){byId[a].vic.push(b);byId[b].vic.push(a);byId[b].padre=a;}});
function el(t,a){const e=document.createElementNS(NS,t);for(const k in a)e.setAttribute(k,a[k]);return e;}
function colore(n){if(n.tipo==="incarico")return "#00e5ff";if(n.tipo==="servizio")return "#2c6e8a";
 if(n.tipo==="credenziale")return "#c050ff";return C[n.grav||""]||C[""];}
// posizioni iniziali: a raggiera attorno al padre
const W=()=>svg.clientWidth,H=()=>svg.clientHeight;
const radice=byId["inc"];radice.x=W()/2-150;radice.y=H()/2+20;radice.fisso=true;
function piazza(n,ang,dist){n.vic.forEach((id,i)=>{const f=byId[id];if(f.x!==undefined)return;
 const a=ang+(i-(n.vic.length-1)/2)*(Math.PI*2/Math.max(6,n.vic.length));
 f.x=n.x+Math.cos(a)*dist;f.y=n.y+Math.sin(a)*dist;piazza(f,a,dist*0.62);});}
piazza(radice,0,230);D.nodi.forEach(n=>{if(n.x===undefined){n.x=W()/2+Math.random()*80;n.y=H()/2+Math.random()*80;}n.vx=0;n.vy=0;});
// disegno
const linee=D.archi.map(([a,b])=>{const l=el("line",{class:"lk"});gA.appendChild(l);return {a:byId[a],b:byId[b],l};});
D.nodi.forEach(n=>{const g=el("g",{class:"nd"+(n.fuori?" fuori":"")});
 const f=n.tipo==="servizio"?el("rect",{x:-R.servizio,y:-R.servizio,width:2*R.servizio,height:2*R.servizio,rx:3})
  :el("circle",{r:R[n.tipo]||7});
 f.setAttribute("fill",colore(n));g.appendChild(f);
 const t=el("text",{x:(R[n.tipo]||7)+4,y:4});t.textContent=n.label.length>42?n.label.slice(0,41)+"…":n.label;g.appendChild(t);
 gN.appendChild(g);n.g=g;
 g.addEventListener("pointerdown",ev=>{ev.stopPropagation();trascina(ev,n);});
 g.addEventListener("click",ev=>{ev.stopPropagation();scheda(n);});
 g.addEventListener("dblclick",ev=>{ev.stopPropagation();if(n.tipo==="host")elencoHost(n);});});
// simulazione a forze (semplice, O(n^2): fino a qualche centinaio di nodi)
let caldo=1;
function passo(){const vis=D.nodi.filter(visibile);
 for(let i=0;i<vis.length;i++)for(let j=i+1;j<vis.length;j++){const a=vis[i],b=vis[j];
  let dx=b.x-a.x,dy=b.y-a.y,d2=dx*dx+dy*dy+0.01;if(d2>90000)continue;const f=900/d2;
  a.vx-=dx*f;a.vy-=dy*f;b.vx+=dx*f;b.vy+=dy*f;}
 linee.forEach(({a,b})=>{if(!visibile(a)||!visibile(b))return;const lun=b.tipo==="servizio"?70:b.tipo==="host"?150:55;
  let dx=b.x-a.x,dy=b.y-a.y,d=Math.sqrt(dx*dx+dy*dy)||1,f=(d-lun)*0.02;dx*=f/d;dy*=f/d;a.vx+=dx;a.vy+=dy;b.vx-=dx;b.vy-=dy;});
 vis.forEach(n=>{if(n.fisso||n===presa)return;n.x+=Math.max(-20,Math.min(20,n.vx*caldo));n.y+=Math.max(-20,Math.min(20,n.vy*caldo));n.vx*=0.55;n.vy*=0.55;});
 caldo=Math.max(0.02,caldo*0.985);}
function visibile(n){if(n.tipo==="servizio")return mostra.servizio;if(n.tipo==="credenziale")return mostra.credenziale;
 if(n.tipo==="reperto")return mostra["g:"+n.grav];return true;}
function disegna(){linee.forEach(({a,b,l})=>{const v=visibile(a)&&visibile(b);l.style.display=v?"":"none";
  if(v){l.setAttribute("x1",a.x);l.setAttribute("y1",a.y);l.setAttribute("x2",b.x);l.setAttribute("y2",b.y);}});
 D.nodi.forEach(n=>{n.g.style.display=visibile(n)?"":"none";n.g.setAttribute("transform","translate("+n.x+","+n.y+")");});}
let adattata=false;
function ciclo(){if(caldo>0.03)passo();else if(!adattata){adattata=true;adatta();}disegna();requestAnimationFrame(ciclo);}
// adatta la vista: tutto il grafo dentro la finestra (sotto l'intestazione, a sinistra della scheda)
function adatta(){const vis=D.nodi.filter(visibile);if(!vis.length)return;
 let x0=Infinity,y0=Infinity,x1=-Infinity,y1=-Infinity;vis.forEach(n=>{x0=Math.min(x0,n.x);y0=Math.min(y0,n.y);x1=Math.max(x1,n.x+170);y1=Math.max(y1,n.y);});
 const top=document.querySelector("header").offsetHeight+20,lw=W()-370,lh=H()-top-30;
 zs=Math.max(0.2,Math.min(1.5,lw/Math.max(1,x1-x0+40),lh/Math.max(1,y1-y0+40)));
 zx=20+(lw-(x1-x0)*zs)/2-x0*zs;zy=top+(lh-(y1-y0)*zs)/2-y0*zs;applica();}
// zoom e spostamento
let zx=0,zy=0,zs=1,presa=null;
function applica(){vista.setAttribute("transform","translate("+zx+","+zy+") scale("+zs+")");
 svg.style.setProperty("--fs",(Math.max(10,Math.min(14,11*zs))/zs).toFixed(2)+"px");}
svg.addEventListener("wheel",ev=>{ev.preventDefault();const k=ev.deltaY<0?1.12:1/1.12;const ns=Math.max(0.2,Math.min(4,zs*k));
 zx=ev.offsetX-(ev.offsetX-zx)*ns/zs;zy=ev.offsetY-(ev.offsetY-zy)*ns/zs;zs=ns;applica();},{passive:false});
svg.addEventListener("pointerdown",ev=>{const x0=ev.clientX-zx,y0=ev.clientY-zy;svg.classList.add("pan");
 const mv=e=>{zx=e.clientX-x0;zy=e.clientY-y0;applica();};
 const up=()=>{svg.classList.remove("pan");removeEventListener("pointermove",mv);removeEventListener("pointerup",up);};
 addEventListener("pointermove",mv);addEventListener("pointerup",up);});
svg.addEventListener("click",()=>evidenzia(null));
function trascina(ev,n){presa=n;const mv=e=>{n.x=(e.clientX-zx)/zs;n.y=(e.clientY-zy)/zs;n.fisso=true;caldo=Math.max(caldo,0.3);};
 const up=()=>{presa=null;removeEventListener("pointermove",mv);removeEventListener("pointerup",up);};
 addEventListener("pointermove",mv);addEventListener("pointerup",up);}
// scheda dei dettagli
function esc(s){return String(s==null?"":s).replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"})[c]);}
function evidenzia(n){const vic=new Set(n?[n.id].concat(n.vic):[]);
 D.nodi.forEach(m=>{m.g.classList.toggle("sel",!!n&&m===n);m.g.classList.toggle("dim",!!n&&!vic.has(m.id));});
 linee.forEach(({a,b,l})=>l.classList.toggle("hl",!!n&&(a===n||b===n)));}
function scheda(n){evidenzia(n);const tipo={incarico:T.engagement,host:T.host,servizio:T.service,reperto:T.finding,credenziale:T.cred}[n.tipo];
 let h="<h2>"+esc(n.label)+"</h2><p class='hint'>"+esc(tipo)+(n.fuori?" · <b style='color:#ff5a8a'>"+esc(T.out)+"</b>":"")+"</p><dl>";
 (n.info||[]).forEach(([k,v])=>{if(v)h+="<dt>"+esc(k)+"</dt><dd>"+esc(v)+"</dd>";});
 pan.innerHTML=h+"</dl>"+(n.tipo==="host"?"<p class='hint'>"+esc(T.click)+"</p>":"");}
function elencoHost(n){evidenzia(n);const rep=D.nodi.filter(m=>m.tipo==="reperto"&&m.host===n.label);
 const ord={critica:0,alta:1,media:2,bassa:3,info:4};rep.sort((a,b)=>ord[a.grav]-ord[b.grav]);
 let h="<h2>"+esc(T.findings_of.replace("{h}",n.label))+"</h2>";
 h+=rep.length?"<ul>"+rep.map(m=>"<li data-id='"+esc(m.id)+"'><span class='dot' style='background:"+C[m.grav]+"'></span>"+esc(m.label)+"</li>").join("")+"</ul>":"<p class='hint'>"+esc(T.none)+"</p>";
 pan.innerHTML=h;pan.querySelectorAll("li").forEach(li=>li.addEventListener("click",()=>scheda(byId[li.dataset.id])));}
// filtri e legenda
const fil=document.getElementById("filtri");
function casella(chiave,testo,col){const l=document.createElement("label");const c=document.createElement("input");c.type="checkbox";c.checked=true;
 c.addEventListener("change",()=>{mostra[chiave]=c.checked;caldo=0.5;});l.appendChild(c);
 const d=document.createElement("span");d.className="dot";d.style.background=col;l.appendChild(d);l.appendChild(document.createTextNode(testo));fil.appendChild(l);}
["critica","alta","media","bassa","info"].forEach(g=>casella("g:"+g,T["sev."+g],C[g]));
casella("servizio",T.services,"#2c6e8a");casella("credenziale",T.creds,"#c050ff");
const rb=document.getElementById("reset");rb.textContent=T.reset;
rb.addEventListener("click",()=>{D.nodi.forEach(n=>{if(n!==radice)n.fisso=false;});caldo=1;adattata=false;evidenzia(null);});
if(D.nodi.length<=1){const v=document.createElement("div");v.className="vuoto";v.textContent=T.empty;document.body.appendChild(v);}
// assestamento iniziale prima del primo disegno (passi limitati sui grafi grandi)
{const nn=Math.max(1,D.nodi.length),k=Math.min(350,Math.floor(4e7/(nn*nn)));for(let i=0;i<k;i++)passo();}
adattata=true;adatta();disegna();ciclo();
</script></body></html>
"""
