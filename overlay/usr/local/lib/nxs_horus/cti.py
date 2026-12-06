# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""SCAMBIO CTI (punto A5, 2026-12): HORUS parla la lingua dei SOC.

Entrata (import):
    file        bundle STIX 2.x (.json), evento MISP esportato (.json),
                oppure un semplice elenco di indicatori (uno per riga / CSV)
    TAXII 2.1   raccolta di un server TAXII (indirizzo + utente facoltativo)
    MISP        attributi recenti dal MISP della propria organizzazione
    OpenCTI     indicatori recenti dalla piattaforma OpenCTI

Uscita:
    STIX        il fascicolo come bundle STIX 2.1 (file, nessuna rete)
    MISP        il fascicolo come NUOVO evento MISP: SOLO su clic esplicito,
                con distribuzione "solo la mia organizzazione" di serie

Tutto quello che viene importato diventa un elenco di indicatori uniformi
{kind, value, label, fonte, contesto, tlp, lat, lon} che la pagina porta
sulla mappa, nel grafo e nelle sorveglianze. Le piattaforme della propria
organizzazione si contattano DIRETTAMENTE (sono spesso interne: niente Tor).
Indirizzi e credenziali in ~/.config/nxs/horus-org.json (fonti.py).
"""
import base64
import json
import re
import ssl
import time
import urllib.error
import urllib.request
import uuid

from nxs_horus import fonti, prove

UA = "NexusSec-HORUS/1.0"
MAX_IND = 5000

# marcature TLP 1.0 di STIX 2.1 (id fissi della specifica)
_TLP_ID = {
    "marking-definition--613f2e26-407d-48c7-9eca-b8e91df99dc9": "TLP:CLEAR",
    "marking-definition--34098fce-860f-48ae-8e50-ebd3cc5e41da": "TLP:GREEN",
    "marking-definition--f88d31f6-486f-44da-b317-01333bde0b82": "TLP:AMBER",
    "marking-definition--5e57c739-391a-4eb3-b6be-7d15ca92d5ed": "TLP:RED",
}
_TLP_ORDINE = ["TLP:CLEAR", "TLP:GREEN", "TLP:AMBER", "TLP:AMBER+STRICT", "TLP:RED"]

_IP4 = re.compile(r"^(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)$")
_DOM = re.compile(r"^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$", re.I)
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_HASH = re.compile(r"^(?:[a-f0-9]{32}|[a-f0-9]{40}|[a-f0-9]{64})$", re.I)
_CVE = re.compile(r"^CVE-\d{4}-\d{4,7}$", re.I)
_ASN = re.compile(r"^AS\d{1,10}$", re.I)

# "[ipv4-addr:value = '1.2.3.4']", "[file:hashes.'SHA-256' = '...']"
_PATTERN = re.compile(r"([a-z0-9-]+):([a-z0-9_.'\-]+)\s*(?:=|LIKE|MATCHES)\s*'((?:[^'\\]|\\.)*)'", re.I)
_STIX_KIND = {"ipv4-addr": "ip", "ipv6-addr": "ip", "domain-name": "domain", "url": "url",
              "email-addr": "email", "file": "hash", "autonomous-system": "asn",
              "network-traffic": None, "x509-certificate": "hash"}


def indovina(v):
    v = (v or "").strip()
    if _IP4.match(v) or (":" in v and re.match(r"^[0-9a-f:]+$", v, re.I) and v.count(":") >= 2):
        return "ip"
    if re.match(r"^https?://", v, re.I):
        return "url"
    if _EMAIL.match(v):
        return "email"
    if _HASH.match(v):
        return "hash"
    if _CVE.match(v):
        return "cve"
    if _ASN.match(v):
        return "asn"
    if _DOM.match(v):
        return "domain"
    return ""


class _Raccolta:
    """Elenco senza doppioni (kind, value)."""

    def __init__(self, fonte):
        self.fonte = fonte
        self.voci = {}
        self.extra = {"attori": set(), "malware": set(), "rapporti": set(), "campagne": set()}

    def add(self, kind, value, contesto="", tlp="", lat=None, lon=None, label=None):
        value = str(value or "").strip().strip("[]")
        if not kind or not value or len(self.voci) >= MAX_IND:
            return
        if kind in ("domain", "email", "hash"):
            value = value.lower()
        k = (kind, value)
        if k in self.voci:
            v = self.voci[k]
            if contesto and contesto not in v["contesto"]:
                v["contesto"] = (v["contesto"] + " · " + contesto)[:400]
            return
        self.voci[k] = {"kind": kind, "value": value, "label": label or value, "fonte": self.fonte,
                        "contesto": (contesto or "")[:400], "tlp": tlp or ""}
        if lat is not None and lon is not None:
            self.voci[k]["lat"], self.voci[k]["lon"] = lat, lon

    def risultato(self):
        ind = list(self.voci.values())
        conta = {}
        for i in ind:
            conta[i["kind"]] = conta.get(i["kind"], 0) + 1
        tlp = max((i["tlp"] for i in ind if i["tlp"] in _TLP_ORDINE), key=_TLP_ORDINE.index, default="")
        return {"indicatori": ind, "conta": conta, "tlp_max": tlp, "fonte": self.fonte,
                "attori": sorted(self.extra["attori"])[:200], "malware": sorted(self.extra["malware"])[:200],
                "rapporti": sorted(self.extra["rapporti"])[:100], "campagne": sorted(self.extra["campagne"])[:100],
                "troncato": len(ind) >= MAX_IND}


# --------------------------------------------------------------------------
# STIX 2.x
# --------------------------------------------------------------------------
def _da_pattern(R, pattern, contesto, tlp):
    for tipo, percorso, val in _PATTERN.findall(pattern or ""):
        tipo = tipo.lower()
        kind = _STIX_KIND.get(tipo)
        val = val.replace("\\'", "'")
        if tipo == "file" or "hashes" in percorso.lower():
            kind = "hash"
        if tipo == "autonomous-system":
            val = "AS" + re.sub(r"\D", "", val)
        if kind:
            R.add(kind, val, contesto, tlp)


def stix(bundle, fonte="STIX"):
    R = _Raccolta(fonte)
    objs = bundle.get("objects") if isinstance(bundle, dict) else bundle
    if not isinstance(objs, list):
        raise ValueError("non è un bundle STIX (manca l'elenco «objects»)")
    tlp_def = dict(_TLP_ID)
    for o in objs:
        if isinstance(o, dict) and o.get("type") == "marking-definition":
            nome = o.get("name") or ""
            if not nome and (o.get("definition") or {}).get("tlp"):
                nome = "TLP:" + str(o["definition"]["tlp"]).upper()
            if nome.upper().startswith("TLP:"):
                tlp_def[o.get("id")] = nome.upper().replace("WHITE", "CLEAR")
    for o in objs:
        if not isinstance(o, dict):
            continue
        t = o.get("type", "")
        tlp = next((tlp_def[m] for m in (o.get("object_marking_refs") or []) if m in tlp_def), "")
        nome = o.get("name") or ""
        if t == "indicator":
            ctx = nome or (o.get("description") or "")[:120]
            if o.get("pattern_type", "stix") == "stix":
                _da_pattern(R, o.get("pattern"), ctx, tlp)
        elif t in ("ipv4-addr", "ipv6-addr", "domain-name", "url", "email-addr"):
            R.add(_STIX_KIND[t], o.get("value"), "", tlp)
        elif t == "autonomous-system" and o.get("number"):
            R.add("asn", "AS%s" % o["number"], o.get("name") or "", tlp)
        elif t == "file":
            for h in (o.get("hashes") or {}).values():
                R.add("hash", h, nome, tlp)
        elif t == "vulnerability" and _CVE.match(nome):
            R.add("cve", nome.upper(), "", tlp)
        elif t in ("threat-actor", "intrusion-set") and nome:
            R.extra["attori"].add(nome)
            R.add("attore", nome, ", ".join(o.get("aliases") or [])[:200], tlp)
        elif t in ("malware", "tool") and nome:
            R.extra["malware"].add(nome)
        elif t == "campaign" and nome:
            R.extra["campagne"].add(nome)
        elif t == "report" and nome:
            R.extra["rapporti"].add(nome)
        elif t == "location":
            lat, lon = o.get("latitude"), o.get("longitude")
            if isinstance(lat, (int, float)) and isinstance(lon, (int, float)):
                etich = nome or ", ".join(x for x in (o.get("city"), o.get("country")) if x) or "%.3f,%.3f" % (lat, lon)
                R.add("place", "%.4f,%.4f" % (lat, lon), "", tlp, lat, lon, label=etich)
    return R.risultato()


# --------------------------------------------------------------------------
# MISP (evento esportato o risposta restSearch)
# --------------------------------------------------------------------------
_MISP_KIND = {"ip-dst": "ip", "ip-src": "ip", "domain": "domain", "hostname": "domain", "url": "url",
              "link": "url", "uri": "url", "email": "email", "email-src": "email", "email-dst": "email",
              "md5": "hash", "sha1": "hash", "sha256": "hash", "sha512": "hash", "AS": "asn",
              "vulnerability": "cve", "threat-actor": "attore"}


def _misp_attr(R, a, contesto, tlp=""):
    t = a.get("type", "")
    v = str(a.get("value", ""))
    if "|" in t:                                   # ip-dst|port, domain|ip, filename|sha256 ...
        parti_t, parti_v = t.split("|"), v.split("|")
        for tt, vv in zip(parti_t, parti_v):
            if tt in _MISP_KIND:
                R.add(_MISP_KIND[tt], vv, contesto, tlp)
        return
    k = _MISP_KIND.get(t)
    if k == "asn":
        v = "AS" + re.sub(r"\D", "", v)
    if k:
        R.add(k, v, (contesto + (" · " + a["comment"] if a.get("comment") else ""))[:400], tlp)


def _misp_tlp(tags):
    for tg in tags or []:
        n = str((tg or {}).get("name", "")).lower()
        if n.startswith("tlp:"):
            return n.upper().replace("WHITE", "CLEAR")
    return ""


def misp_json(d, fonte="MISP"):
    R = _Raccolta(fonte)
    eventi = []
    if isinstance(d, dict) and "Event" in d:
        eventi = [d["Event"]]
    elif isinstance(d, dict) and isinstance(d.get("response"), list):
        eventi = [x.get("Event", x) for x in d["response"]]
    elif isinstance(d, dict) and isinstance(d.get("response"), dict) and "Attribute" in d["response"]:
        for a in d["response"]["Attribute"]:
            ev = a.get("Event") or {}
            _misp_attr(R, a, ev.get("info", ""), _misp_tlp(a.get("Tag")))
        return R.risultato()
    elif isinstance(d, list):
        eventi = [x.get("Event", x) for x in d if isinstance(x, dict)]
    for ev in eventi:
        info = ev.get("info", "")
        tlp = _misp_tlp(ev.get("Tag"))
        if info:
            R.extra["rapporti"].add(info)
        for a in ev.get("Attribute") or []:
            _misp_attr(R, a, info, _misp_tlp(a.get("Tag")) or tlp)
        for ob in ev.get("Object") or []:
            for a in ob.get("Attribute") or []:
                _misp_attr(R, a, info + " · " + ob.get("name", ""), tlp)
        for g in ev.get("Galaxy") or []:
            for c in g.get("GalaxyCluster") or []:
                if g.get("type") in ("threat-actor", "mitre-intrusion-set"):
                    R.extra["attori"].add(c.get("value", ""))
                elif "malware" in str(g.get("type")) or "tool" in str(g.get("type")):
                    R.extra["malware"].add(c.get("value", ""))
    return R.risultato()


def testo_semplice(testo, fonte="elenco"):
    R = _Raccolta(fonte)
    for riga in testo.splitlines():
        riga = riga.strip()
        if not riga or riga.startswith("#"):
            continue
        for campo in re.split(r"[,;\t ]+", riga):
            campo = campo.strip().strip('"').replace("[.]", ".").replace("hxxp", "http")
            k = indovina(campo)
            if k:
                R.add(k, campo.upper() if k in ("cve", "asn") else campo)
    return R.risultato()


def importa_file(nome, contenuto):
    """Riconosce da solo: bundle STIX, evento MISP o elenco semplice."""
    nome = (nome or "file").strip()[:120]
    t = (contenuto or "").lstrip()
    if t.startswith("{") or t.startswith("["):
        try:
            d = json.loads(t)
        except ValueError as e:
            raise ValueError("JSON non valido: %s" % e)
        if isinstance(d, dict) and (d.get("type") == "bundle" or "objects" in d):
            return stix(d, "STIX · " + nome)
        if isinstance(d, dict) and ("Event" in d or "response" in d) or isinstance(d, list):
            return misp_json(d, "MISP · " + nome)
        raise ValueError("JSON non riconosciuto: né STIX né MISP")
    return testo_semplice(t, "elenco · " + nome)


# --------------------------------------------------------------------------
# rete verso le piattaforme dell'organizzazione (diretta, niente Tor)
# --------------------------------------------------------------------------
def _req(url, data=None, headers=None, verify=True, timeout=40, metodo=None):
    h = {"User-Agent": UA}
    h.update(headers or {})
    body = None
    if data is not None:
        body = data if isinstance(data, bytes) else json.dumps(data).encode()
    req = urllib.request.Request(url, data=body, headers=h, method=metodo)
    ctx = ssl.create_default_context()
    if not verify:
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
            raw = r.read()
            prove.http(url, getattr(r, "status", 200), r.headers, raw)
    except urllib.error.HTTPError as e:
        msg = e.read()[:300].decode("utf-8", "replace")
        if e.code in (401, 403):
            raise RuntimeError("accesso negato (%d): controlla chiave/utente nel Centro di Controllo" % e.code)
        raise RuntimeError("errore %d dal server: %s" % (e.code, msg))
    except urllib.error.URLError as e:
        if "CERTIFICATE_VERIFY_FAILED" in str(e):
            raise RuntimeError("certificato HTTPS non valido: se è un server interno con certificato "
                               "proprio, togli la verifica nel Centro di Controllo")
        raise RuntimeError("server non raggiungibile: %s" % e.reason)
    return json.loads(raw.decode("utf-8", "replace") or "null")


def _conf(cid):
    c = fonti.org(cid)
    if not c.get("url"):
        raise RuntimeError("piattaforma non configurata: Centro di Controllo → Canali dati di HORUS")
    return c


def taxii(collezione=None):
    """Senza `collezione`: elenca le raccolte disponibili. Con: scarica gli oggetti."""
    c = _conf("taxii")
    h = {"Accept": "application/taxii+json;version=2.1"}
    if c.get("user"):
        h["Authorization"] = "Basic " + base64.b64encode(
            ("%s:%s" % (c["user"], c.get("password", ""))).encode()).decode()
    base = c["url"].rstrip("/") + "/"
    if collezione:
        if not collezione.startswith(base) and not re.match(r"^https?://", collezione):
            collezione = base + "collections/" + collezione.strip("/") + "/"
        url = collezione.rstrip("/") + "/objects/?limit=1000"
        oggetti = []
        for _giro in range(10):                     # paginazione TAXII 2.1 (next)
            d = _req(url, headers=h) or {}
            oggetti += d.get("objects") or []
            if not d.get("more") or not d.get("next") or len(oggetti) > 20000:
                break
            url = collezione.rstrip("/") + "/objects/?limit=1000&next=" + urllib.request.quote(str(d["next"]))
        return stix({"objects": oggetti}, "TAXII")
    d = _req(base, headers=h) or {}
    if "objects" in d:                              # l'utente ha dato gia' la raccolta
        return stix(d, "TAXII")
    radici = []
    if d.get("api_roots"):                          # discovery
        radici = d["api_roots"]
    else:
        radici = [base]
    raccolte = []
    for r in radici[:5]:
        rr = r if re.match(r"^https?://", r) else re.sub(r"(https?://[^/]+).*", r"\1", base) + r
        try:
            cc = _req(rr.rstrip("/") + "/collections/", headers=h) or {}
        except RuntimeError:
            continue
        for x in cc.get("collections") or []:
            raccolte.append({"id": x.get("id"), "titolo": x.get("title") or x.get("id"),
                             "descrizione": (x.get("description") or "")[:200],
                             "url": rr.rstrip("/") + "/collections/" + str(x.get("id")) + "/",
                             "leggibile": x.get("can_read", True)})
    return {"raccolte": raccolte}


def _misp_h(c):
    return {"Authorization": c.get("key", ""), "Accept": "application/json", "Content-Type": "application/json"}


def misp_importa(giorni=7, tag="", solo_ids=True):
    c = _conf("misp")
    corpo = {"returnFormat": "json", "last": "%dd" % max(1, min(int(giorni or 7), 365)), "limit": 2000,
             "includeEventTags": True}
    if solo_ids:
        corpo["to_ids"] = True
    if tag:
        corpo["tags"] = [tag]
    d = _req(c["url"].rstrip("/") + "/attributes/restSearch", data=corpo, headers=_misp_h(c),
             verify=c.get("verify_tls", True), timeout=90)
    return misp_json(d or {}, "MISP")


_MISP_TIPO = {"ip": "ip-dst", "domain": "domain", "url": "url", "email": "email-src", "cve": "vulnerability"}


def misp_invia(titolo, indicatori, tlp="tlp:amber", distribuzione=0):
    """Crea un NUOVO evento nel MISP dell'organizzazione. Chiamato SOLO dal
    pulsante esplicito (con conferma nella pagina). distribuzione 0 = solo la
    mia organizzazione (predefinita), 1 = questa comunità."""
    c = _conf("misp")
    attr = []
    for i in indicatori[:2000]:
        k, v = i.get("kind"), str(i.get("value") or "").strip()
        if not v:
            continue
        if k == "hash":
            t = {32: "md5", 40: "sha1", 64: "sha256"}.get(len(v))
        else:
            t = _MISP_TIPO.get(k)
        if not t:
            continue
        attr.append({"type": t, "value": v, "category": "External analysis" if t == "vulnerability" else "Network activity"
                     if t in ("ip-dst", "domain", "url") else "Payload delivery",
                     "to_ids": t != "vulnerability", "comment": str(i.get("contesto") or "")[:250]})
    if not attr:
        raise RuntimeError("nessun indicatore inviabile (servono IP, domini, URL, email, hash o CVE)")
    ev = {"Event": {"info": (titolo or "Fascicolo HORUS")[:250], "distribution": 1 if distribuzione == 1 else 0,
                    "threat_level_id": 4, "analysis": 1, "date": time.strftime("%Y-%m-%d"),
                    "Tag": [{"name": tlp if tlp.startswith("tlp:") else "tlp:amber"}], "Attribute": attr}}
    d = _req(c["url"].rstrip("/") + "/events/add", data=ev, headers=_misp_h(c),
             verify=c.get("verify_tls", True), timeout=90) or {}
    e = d.get("Event") or {}
    return {"ok": True, "id": e.get("id"), "uuid": e.get("uuid"), "attributi": len(attr),
            "url": c["url"].rstrip("/") + "/events/view/" + str(e.get("id") or "")}


def opencti(giorni=30):
    c = _conf("opencti")
    q = {"query": "query($f: Int!){ indicators(first: $f, orderBy: created_at, orderMode: desc)"
                  "{ edges { node { name pattern pattern_type created "
                  "objectMarking { definition } } } } }", "variables": {"f": 500}}
    d = _req(c["url"].rstrip("/") + "/graphql", data=q,
             headers={"Authorization": "Bearer " + c.get("token", ""), "Content-Type": "application/json"},
             timeout=90) or {}
    if d.get("errors"):
        raise RuntimeError("OpenCTI: %s" % (d["errors"][0].get("message") or "errore")[:200])
    limite = time.time() - max(1, int(giorni or 30)) * 86400
    R = _Raccolta("OpenCTI")
    for e in ((d.get("data") or {}).get("indicators") or {}).get("edges") or []:
        n = e.get("node") or {}
        try:
            quando = time.mktime(time.strptime((n.get("created") or "")[:19], "%Y-%m-%dT%H:%M:%S"))
        except ValueError:
            quando = time.time()
        if quando < limite:
            continue
        tlp = next((m.get("definition", "").upper() for m in n.get("objectMarking") or []
                    if str(m.get("definition", "")).upper().startswith("TLP:")), "")
        if n.get("pattern_type", "stix") == "stix":
            _da_pattern(R, n.get("pattern"), n.get("name", ""), tlp)
    return R.risultato()


# --------------------------------------------------------------------------
# esportazione STIX 2.1 del fascicolo (nessuna rete)
# --------------------------------------------------------------------------
_PAT = {"ip": "[ipv4-addr:value = '%s']", "domain": "[domain-name:value = '%s']", "url": "[url:value = '%s']",
        "email": "[email-addr:value = '%s']"}


def esporta_stix(titolo, indicatori, tlp="TLP:AMBER"):
    ora = time.strftime("%Y-%m-%dT%H:%M:%S.000Z", time.gmtime())
    marca = {"TLP:CLEAR": "marking-definition--613f2e26-407d-48c7-9eca-b8e91df99dc9",
             "TLP:GREEN": "marking-definition--34098fce-860f-48ae-8e50-ebd3cc5e41da",
             "TLP:AMBER": "marking-definition--f88d31f6-486f-44da-b317-01333bde0b82",
             "TLP:RED": "marking-definition--5e57c739-391a-4eb3-b6be-7d15ca92d5ed"}.get(tlp.upper())
    ident = {"type": "identity", "spec_version": "2.1", "id": "identity--" + str(uuid.uuid4()),
             "created": ora, "modified": ora, "name": "HORUS (NexusSec OS)", "identity_class": "system"}
    oggetti, rif = [ident], []
    for i in indicatori[:5000]:
        k, v = i.get("kind"), str(i.get("value") or "").replace("\\", "\\\\").replace("'", "\\'")
        if k == "hash":
            alg = {32: "MD5", 40: "SHA-1", 64: "SHA-256"}.get(len(v))
            pat = "[file:hashes.'%s' = '%s']" % (alg, v) if alg else None
        else:
            pat = _PAT.get(k, "") % v if k in _PAT else None
        if not pat:
            continue
        o = {"type": "indicator", "spec_version": "2.1", "id": "indicator--" + str(uuid.uuid4()),
             "created": ora, "modified": ora, "created_by_ref": ident["id"], "name": i.get("value"),
             "description": str(i.get("contesto") or "")[:500], "pattern": pat, "pattern_type": "stix",
             "valid_from": ora, "indicator_types": ["unknown"]}
        if marca:
            o["object_marking_refs"] = [marca]
        oggetti.append(o)
        rif.append(o["id"])
    if not rif:
        raise RuntimeError("nel fascicolo non ci sono indicatori esportabili")
    rap = {"type": "report", "spec_version": "2.1", "id": "report--" + str(uuid.uuid4()), "created": ora,
           "modified": ora, "created_by_ref": ident["id"], "name": titolo or "Fascicolo HORUS",
           "published": ora, "report_types": ["threat-report"], "object_refs": rif}
    if marca:
        rap["object_marking_refs"] = [marca]
    oggetti.append(rap)
    return {"type": "bundle", "id": "bundle--" + str(uuid.uuid4()), "objects": oggetti}
