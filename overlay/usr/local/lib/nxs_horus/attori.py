# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""HORUS - Attori delle minacce (2026-12).

Unisce due fonti pubbliche in un'unica istantanea compatta e OFFLINE:
  - MISP Galaxy (threat-actor + ransomware), CC0 1.0 / BSD-2
    https://github.com/MISP/misp-galaxy
  - MITRE ATT&CK Enterprise (gruppi, tecniche, malware/strumenti)
    https://github.com/mitre-attack/attack-stix-data
    (c) The MITRE Corporation. This work is reproduced and distributed with
    the permission of The MITRE Corporation.
  - Centri e nomi dei Paesi da Wikidata (CC0).

L'istantanea di serie sta in data/attori.json.gz (generata da
build/make-horus-actors.py con le stesse funzioni di questo modulo); il
pulsante "Aggiorna i dati" la rigenera in ~/.config/nxs/horus-attori.json.gz.
Le attribuzioni sono quelle dichiarate dalle fonti, non di HORUS.
"""
from __future__ import annotations

import gzip
import json
import re
import threading
import time
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent / "data"
SNAP_NAME = "horus-attori.json.gz"

URL_MISP_TA = "https://raw.githubusercontent.com/MISP/misp-galaxy/main/clusters/threat-actor.json"
URL_MISP_RW = "https://raw.githubusercontent.com/MISP/misp-galaxy/main/clusters/ransomware.json"
URL_ATTACK = ("https://raw.githubusercontent.com/mitre-attack/attack-stix-data/"
              "master/enterprise-attack/enterprise-attack.json")
WD_SPARQL = "https://qlever.dev/api/wikidata"
WD_QUERY = ('SELECT ?iso ?coord ?l ?lang WHERE { ?c <http://www.wikidata.org/prop/direct/P297> ?iso ; '
            '<http://www.wikidata.org/prop/direct/P625> ?coord . '
            '?c <http://www.w3.org/2000/01/rdf-schema#label> ?l . BIND(lang(?l) AS ?lang) '
            'FILTER(?lang IN ("it","en","fr","es","de")) }')
DOWNLOAD_MB = 59          # dimensione indicativa dell'aggiornamento (mostrata nella UI)

# ---------------------------------------------------------------------------
# Vocabolari normalizzati (chiavi stabili; le etichette nelle 5 lingue sono
# nei dizionari della UI, web/i18n/*.json).
# ---------------------------------------------------------------------------
SECTORS = {
    "government": ("government", "administration", "ministr", "public sector", "embass",
                   "intergovernmental", "justice", "security service", "intelligence"),
    "military": ("military", "defense", "defence", "armed forces", "army", "navy"),
    "diplomacy": ("diplomat", "foreign affairs", "think tank", "think-tank"),
    "politics": ("political", "election", "opposition", "parliament", "campaign staff"),
    "civil": ("civil society", "ngo", "non-profit", "activist", "dissident", "human rights",
              "journalist", "uighur", "uyghur", "tibetan", "separatist"),
    "energy": ("energy", "oil", "gas", "petroleum", "electric", "nuclear", "utilit", "power grid"),
    "finance": ("financ", "bank", "payment", "investment", "insurance", "atm", "swift"),
    "crypto": ("crypto", "blockchain", "bitcoin"),
    "health": ("health", "hospital", "medical", "pharma", "biomedical", "covid"),
    "education": ("education", "universit", "academ", "school", "research"),
    "telecom": ("telecom", "telco", "mobile operator", "isp", "internet service"),
    "technology": ("technology", "high-tech", "high tech", "software", "it service",
                   "information technology", "semiconductor", "electronic", "cloud", "managed service"),
    "media": ("media", "news", "entertainment", "broadcast"),
    "manufacturing": ("manufactur", "industrial", "industry", "chemical", "automotive",
                      "engineering", "construction", "mining"),
    "transport": ("transport", "aviation", "airline", "maritime", "shipping", "rail",
                  "logistic", "travel", "hospitality", "hotel"),
    "aerospace": ("aerospace", "space", "satellite"),
    "retail": ("retail", "e-commerce", "point-of-sale", "point of sale", "restaurant"),
    "gaming": ("gaming", "gambling", "video game", "casino"),
    "legal": ("legal", "law firm"),
    "religion": ("religio",),
    "agri": ("agricultur", "food"),
}
TYPES = ("espionage", "crime", "ransomware", "hacktivism", "sabotage", "unknown")

# Nomi non ISO che compaiono nelle fonti -> codice (o regione, ignorata sulla mappa)
_ALIASES = {
    "united states": "US", "usa": "US", "u.s.": "US", "america": "US",
    "united kingdom": "GB", "uk": "GB", "britain": "GB", "great britain": "GB", "england": "GB",
    "south korea": "KR", "republic of korea": "KR", "north korea": "KP", "dprk": "KP",
    "russia": "RU", "russian federation": "RU", "iran": "IR", "syria": "SY",
    "taiwan": "TW", "vietnam": "VN", "viet nam": "VN", "laos": "LA", "czech republic": "CZ",
    "czechia": "CZ", "ivory coast": "CI", "the philippines": "PH", "philippines": "PH",
    "palestine": "PS", "gaza": "PS", "lebonon": "LB", "macao": "MO", "hong kong": "HK",
    "moldova": "MD", "bolivia": "BO", "venezuela": "VE", "tanzania": "TZ", "turkey": "TR",
    "türkiye": "TR", "uae": "AE", "united arab emirates": "AE", "south sudan": "SS",
    "brunei": "BN", "myanmar": "MM", "burma": "MM", "kosovo": "XK",
}
_REGION_HINT = re.compile(r"\b(Europe|Asia|Africa|America|Middle East|NATO|EU|Union|Global|"
                          r"Association|Commission|OSCE|Agency|Federation)\b")


_TARGET_HINT = re.compile(r"target|victim|against|compromis|attack|intrusion|campaign|focus|"
                          r"operat|breach|organi[sz]ations? in", re.I)
_ORIGIN_HINT = re.compile(r"(attributed to|linked to|based in|sponsored by|ties to|tied to|"
                          r"associated with|on behalf of|government of|operating (out )?of|"
                          r"originat\w* (in|from)|from)\s+(the\s+)?$")


def _lista(x):
    if x is None:
        return []
    return [x] if isinstance(x, str) else list(x)


# ---------------------------------------------------------------------------
# Costruzione dell'istantanea
# ---------------------------------------------------------------------------
def _countries(wd):
    out = {}
    for b in wd.get("results", {}).get("bindings", []):
        iso = b["iso"]["value"].upper()
        if not re.fullmatch(r"[A-Z]{2}", iso):
            continue
        w = b["coord"]["value"]
        try:
            lon, lat = (round(float(v), 2) for v in w[w.index("(") + 1:w.index(")")].split())
        except ValueError:
            continue
        c = out.setdefault(iso, [lon, lat, {}])
        lang = b.get("lang", {}).get("value") or b["l"].get("xml:lang")
        if lang and lang not in c[2]:
            c[2][lang] = b["l"]["value"]
    return {k: v for k, v in out.items() if v[2].get("en")}


def _name_index(countries):
    idx = dict(_ALIASES)
    for iso, (_lo, _la, names) in countries.items():
        for n in names.values():
            idx.setdefault(n.lower(), iso)
    return idx


def _country_re(idx):
    # nomi lunghi prima ("South Korea" prima di "Korea"); solo nomi >= 4 lettere
    nomi = sorted((n for n in idx if len(n) >= 4), key=len, reverse=True)
    return re.compile(r"\b(" + "|".join(re.escape(n) for n in nomi) + r")\b", re.I)


def _sectors_of(texts):
    t = " ".join(texts).lower()
    return sorted(k for k, kws in SECTORS.items() if any(kw in t for kw in kws))


def _type_of(meta, desc, ransom=False):
    if ransom:
        return "ransomware"
    t = " ".join(_lista(meta.get("cfr-type-of-incident")) + _lista(meta.get("motive"))
                 + [desc or ""]).lower()
    if "ransomware" in t:
        return "ransomware"
    if "hacktivis" in t or "denial of service" in t or "defacement" in t:
        return "hacktivism"
    if "espionage" in t or "intelligence" in t or "state-sponsored" in t:
        return "espionage"
    if "financ" in t or "theft" in t or "cybercrim" in t or "fraud" in t:
        return "crime"
    if "sabotage" in t or "destructive" in t or "wiper" in t:
        return "sabotage"
    return "unknown"


def _clean(desc, cap=700):
    d = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", desc or "")       # link markdown ATT&CK
    d = re.sub(r"\(Citation:[^)]*\)", "", d)
    d = re.sub(r"\s+", " ", d).strip()
    return d if len(d) <= cap else d[:cap].rsplit(" ", 1)[0] + "…"


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:48] or "x"


def _attack_index(attack):
    objs = [o for o in attack.get("objects", [])
            if not o.get("revoked") and not o.get("x_mitre_deprecated")]
    byid = {o["id"]: o for o in objs}

    def ext(o):
        for r in o.get("external_references", []):
            if r.get("source_name") == "mitre-attack":
                return r.get("external_id")
        return None

    tactics = []
    for o in objs:
        if o["type"] == "x-mitre-tactic":
            tactics.append((o.get("x_mitre_shortname"), ext(o), o["name"]))
    order = ["reconnaissance", "resource-development", "initial-access", "execution",
             "persistence", "privilege-escalation", "defense-evasion", "credential-access",
             "discovery", "lateral-movement", "collection", "command-and-control",
             "exfiltration", "impact"]
    tactics.sort(key=lambda t: order.index(t[0]) if t[0] in order else 99)
    techniques = {}
    for o in objs:
        if o["type"] == "attack-pattern":
            tid = ext(o)
            if not tid:
                continue
            ph = [p["phase_name"] for p in o.get("kill_chain_phases", [])
                  if p.get("kill_chain_name") == "mitre-attack"]
            techniques[tid] = {"n": o["name"], "t": ph}
    groups = {}
    for o in objs:
        if o["type"] == "intrusion-set":
            groups[o["id"]] = {"g": ext(o), "name": o["name"], "aka": o.get("aliases", []),
                               "desc": o.get("description", ""), "mod": o.get("modified", "")[:10],
                               "tech": set(), "sw": set()}
    for o in objs:
        if o["type"] != "relationship" or o.get("relationship_type") != "uses":
            continue
        g = groups.get(o.get("source_ref"))
        tgt = byid.get(o.get("target_ref"))
        if not g or not tgt:
            continue
        if tgt["type"] == "attack-pattern":
            tid = ext(tgt)
            if tid:
                g["tech"].add(tid)
        elif tgt["type"] in ("malware", "tool"):
            g["sw"].add(tgt["name"])
    return tactics, techniques, groups


def build(misp_ta, misp_rw, attack, wikidata, date=None):
    """Ritorna il dizionario dell'istantanea (vedi docstring del modulo)."""
    countries = _countries(wikidata)
    idx = _name_index(countries)
    cre = _country_re(idx)
    tactics, techniques, groups = _attack_index(attack)
    by_g = {g["g"]: g for g in groups.values() if g["g"]}
    by_name = {}
    for g in groups.values():
        for n in [g["name"]] + g["aka"]:
            by_name.setdefault(n.lower(), g)

    actors, used_groups, seen = [], set(), set()

    def victims_from(texts, origin):
        """Paesi citati come BERSAGLI: solo nelle frasi che parlano di vittime,
        mai quando il Paese e' citato come origine ("attributed to Russia")."""
        found = set()
        for t in texts:
            for frase in re.split(r"(?<=[.;])\s+", t or ""):
                if not _TARGET_HINT.search(frase):
                    continue
                for m in cre.finditer(frase):
                    prima = frase[max(0, m.start() - 40):m.start()].lower()
                    if _ORIGIN_HINT.search(prima):
                        continue
                    iso = idx.get(m.group(1).lower())
                    if iso and iso != origin:
                        found.add(iso)
        return found

    def add(entry, meta, ransom=False):
        name = entry["value"].strip()
        syn = [s for s in _lista(meta.get("synonyms")) if s and s != name]
        g = None
        for r in _lista(meta.get("refs")):
            m = re.search(r"attack\.mitre\.org/groups/(G\d{4})", r)
            if m and m.group(1) in by_g:
                g = by_g[m.group(1)]
                break
        if not g:
            for n in [name] + syn:
                g = by_name.get(n.lower())
                if g:
                    break
        if g:
            used_groups.add(g["g"])
        origin = (meta.get("country") or "").upper() or None
        if not origin and meta.get("cfr-suspected-state-sponsor"):
            origin = idx.get(str(meta["cfr-suspected-state-sponsor"]).lower())
        desc_src = entry.get("description") or (g["desc"] if g else "")
        named = []
        vic = set()
        for v in _lista(meta.get("cfr-suspected-victims")) + _lista(meta.get("suspected-victims")):
            iso = idx.get(v.strip().lower())
            if iso and iso != origin:
                vic.add(iso)
            elif v.strip():
                named.append(v.strip())
        vic |= victims_from([desc_src, g["desc"] if g else ""], origin)
        sect = set(_sectors_of(_lista(meta.get("cfr-target-category"))
                               + _lista(meta.get("targeted-sector"))))
        sect |= set(_sectors_of([_clean(desc_src, 5000), _clean(g["desc"], 5000) if g else ""]))
        aka = []
        for n in syn + (g["aka"] if g else []):
            if n and n != name and n not in aka:
                aka.append(n)
        since = str(meta.get("since") or "")
        aid = _slug(name)
        while aid in seen:
            aid += "-x"
        seen.add(aid)
        a = {"id": aid, "name": name, "aka": aka[:14], "origin": origin,
             "sponsor": meta.get("cfr-suspected-state-sponsor") or "",
             "type": _type_of(meta, desc_src + " " + (g["desc"] if g else ""), ransom),
             "desc": _clean(desc_src), "victims": sorted(vic), "victims_other": named[:12],
             "sectors": sorted(sect), "since": since[:10],
             "refs": [r for r in _lista(meta.get("refs")) if r.startswith("http")][:8]}
        if g:
            a["g"] = g["g"]
            a["tech"] = sorted(g["tech"])
            a["sw"] = sorted(g["sw"])[:30]
            a["mod"] = g["mod"]
        if meta.get("attribution-confidence"):
            a["conf"] = str(meta["attribution-confidence"])
        actors.append(a)

    for e in misp_ta.get("values", []):
        add(e, e.get("meta", {}) or {})
    # ATT&CK: gruppi che MISP non ha (rari) entrano lo stesso
    for g in groups.values():
        if g["g"] and g["g"] not in used_groups:
            add({"value": g["name"], "description": g["desc"]}, {"synonyms": g["aka"]})
    # Ransomware: solo le famiglie con una descrizione vera (le altre sono
    # solo nomi di estensioni e note di riscatto)
    nomi = {a["name"].lower() for a in actors} | {x.lower() for a in actors for x in a["aka"]}
    for e in misp_rw.get("values", []):
        d = e.get("description") or ""
        if len(d) >= 60 and e["value"].strip().lower() not in nomi:
            add(e, e.get("meta", {}) or {}, ransom=True)

    used_tech = sorted({t for a in actors for t in a.get("tech", [])})
    return {
        "v": 1,
        "date": date or time.strftime("%Y-%m-%d"),
        "src": {"misp": misp_ta.get("version"), "attack": _attack_version(attack)},
        "countries": countries,
        "tactics": [[s, tid, n] for s, tid, n in tactics],
        "techniques": {t: techniques[t] for t in used_tech if t in techniques},
        "actors": actors,
    }


def _attack_version(attack):
    for o in attack.get("objects", []):
        if o.get("type") == "x-mitre-collection":
            return o.get("x_mitre_version")
    return None


def save(snap, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with gzip.open(tmp, "wt", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, separators=(",", ":"))
    tmp.replace(path)


# ---------------------------------------------------------------------------
# Lettura e ricerca (runtime)
# ---------------------------------------------------------------------------
_LOCK = threading.Lock()
_SNAP = {"data": None, "path": None, "mtime": 0}
_UPD = {"running": False, "step": "", "error": "", "done": 0}


def _paths(conf_dir):
    return [Path(conf_dir) / SNAP_NAME, DATA_DIR / "attori.json.gz"]


def load(conf_dir):
    """Istantanea piu' recente: quella aggiornata dall'utente o quella di serie."""
    for p in _paths(conf_dir):
        try:
            mt = p.stat().st_mtime
        except OSError:
            continue
        with _LOCK:
            if _SNAP["path"] == p and _SNAP["mtime"] == mt and _SNAP["data"]:
                return _SNAP["data"]
            try:
                with gzip.open(p, "rt", encoding="utf-8") as f:
                    data = json.load(f)
            except (OSError, ValueError):
                continue
            _SNAP.update(data=data, path=p, mtime=mt)
            return data
    return None


def _norm(s):
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def summary(a):
    return {k: a.get(k) for k in ("id", "name", "aka", "origin", "type", "sectors",
                                  "victims", "mod", "g")}


def search(conf_dir, q="", country="", sector="", typ="", origin="", recent=False, limit=400):
    d = load(conf_dir)
    if not d:
        return {"error": "nodata"}
    qn = _norm(q)
    out = []
    for a in d["actors"]:
        if country and country not in a["victims"]:
            continue
        if sector and sector not in a["sectors"]:
            continue
        if typ and a["type"] != typ:
            continue
        if origin and a.get("origin") != origin:
            continue
        score = 0
        if qn:
            names = [a["name"]] + a["aka"]
            if any(_norm(n) == qn for n in names):
                score = 100
            elif any(_norm(n).startswith(qn) for n in names):
                score = 60
            elif any(qn in _norm(n) for n in names):
                score = 40
            elif any(qn == _norm(s) or qn in _norm(s) for s in a.get("sw", [])):
                score = 30
            elif a.get("origin") and qn in (_norm(x) for x in d["countries"].get(a["origin"], [0, 0, {}])[2].values()):
                score = 20
            elif len(qn) >= 4 and qn in _norm(a["desc"]):
                score = 10
            else:
                continue
        # "attivita' recente": ATT&CK aggiornato di recente, poi ricchezza della scheda
        rich = len(a.get("tech", [])) + 3 * len(a["victims"]) + (20 if a.get("g") else 0)
        out.append((score, a.get("mod", ""), rich, a))
    out.sort(key=lambda t: -t[2])                       # schede piu' ricche prima
    if recent:
        out.sort(key=lambda t: t[1], reverse=True)      # aggiornate di recente
    out.sort(key=lambda t: -t[0])                       # pertinenza della ricerca
    return {"date": d["date"], "total": len(out),
            "items": [summary(t[3]) for t in out[:limit]]}


def actor(conf_dir, aid):
    d = load(conf_dir)
    if not d:
        return {"error": "nodata"}
    for a in d["actors"]:
        if a["id"] == aid:
            res = dict(a)
            tech = {}
            for t in a.get("tech", []):
                info = d["techniques"].get(t)
                if not info:
                    continue
                for ph in info["t"] or ["other"]:
                    tech.setdefault(ph, []).append([t, info["n"]])
            res["tech_by_tactic"] = [[s, tid, n, tech.get(s, [])] for s, tid, n in d["tactics"]]
            return res
    return {"error": "notfound"}


def meta(conf_dir):
    d = load(conf_dir)
    if not d:
        return {"error": "nodata"}
    return {"date": d["date"], "src": d["src"], "count": len(d["actors"]),
            "countries": d["countries"], "download_mb": DOWNLOAD_MB,
            "update": dict(_UPD), "user_copy": _SNAP["path"] == _paths(conf_dir)[0]}


def find_by_name(conf_dir, name):
    """Scheda per nome/alias esatto (per collegare vittime ransomware, notizie...)."""
    d = load(conf_dir)
    if not d or not name:
        return None
    n = _norm(name)
    for a in d["actors"]:
        if _norm(a["name"]) == n or any(_norm(x) == n for x in a["aka"]):
            return summary(a)
    return None


def update_async(conf_dir, fetch_bytes):
    """Riscarica le fonti e rigenera l'istantanea utente (in un thread)."""
    if _UPD["running"]:
        return dict(_UPD)

    def run():
        _UPD.update(running=True, error="", step="misp", done=0)
        try:
            ta = json.loads(fetch_bytes(URL_MISP_TA))
            _UPD.update(step="ransomware", done=10)
            rw = json.loads(fetch_bytes(URL_MISP_RW))
            _UPD.update(step="attack", done=20)
            at = json.loads(fetch_bytes(URL_ATTACK))
            _UPD.update(step="countries", done=80)
            import urllib.parse
            wd = json.loads(fetch_bytes(WD_SPARQL + "?query=" + urllib.parse.quote(WD_QUERY),
                                        {"Accept": "application/sparql-results+json"}))
            _UPD.update(step="build", done=90)
            snap = build(ta, rw, at, wd)
            if len(snap["actors"]) < 100:
                raise ValueError("dati incompleti")
            save(snap, _paths(conf_dir)[0])
            _UPD.update(step="ok", done=100)
        except Exception as e:          # noqa: BLE001 - mostrato nella UI
            _UPD.update(error=str(e)[:200], step="error")
        finally:
            _UPD["running"] = False

    threading.Thread(target=run, daemon=True).start()
    return dict(_UPD, running=True)
