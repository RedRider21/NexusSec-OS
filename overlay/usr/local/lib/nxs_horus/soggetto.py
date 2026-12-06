# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""SCHEDA PERSONA / GRUPPO (punto A8, 2026-12).

Si parte da QUELLO CHE SI SA (anche un solo dato): nome e cognome, nickname,
email, telefono, sito, foto (indirizzo web) per una persona; nome, Paese e
sito per un gruppo o un'azienda. HORUS lancia insieme tutte le ricerche
adatte e restituisce SEZIONI (una per fonte) con righe, nodi per il grafo e
collegamenti. Ogni risposta delle fonti e' una prova (A1).

Il MOTIVO (incarico, indagine difensiva, sicurezza dell'organizzazione...)
e' OBBLIGATORIO: raccogliere dati su una persona e' un trattamento di dati
personali (GDPR). Finisce nel registro degli incarichi e nel fascicolo.

Fonti senza chiave: Wikidata, GDELT (notizie), GLEIF (registro mondiale LEI
delle imprese), SOCMINT/email di HORUS, attori delle minacce (attori.py).
Con chiave (Centro di Controllo): OpenSanctions, OpenCorporates.
Ricerche sul web e ricerca inversa delle immagini: HORUS PREPARA i
collegamenti ai motori (si aprono nel browser), non li interroga di nascosto.
"""
import re
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

from nxs_horus import fonti, prove

# prefissi telefonici internazionali piu' comuni (il resto: PhoneInfoga)
_PREFISSI = {"39": "Italia", "33": "Francia", "34": "Spagna", "49": "Germania", "44": "Regno Unito",
             "41": "Svizzera", "43": "Austria", "32": "Belgio", "31": "Paesi Bassi", "351": "Portogallo",
             "30": "Grecia", "48": "Polonia", "40": "Romania", "7": "Russia / Kazakistan", "380": "Ucraina",
             "90": "Turchia", "1": "Stati Uniti / Canada", "52": "Messico", "55": "Brasile", "54": "Argentina",
             "86": "Cina", "81": "Giappone", "82": "Corea del Sud", "91": "India", "92": "Pakistan",
             "971": "Emirati Arabi Uniti", "966": "Arabia Saudita", "972": "Israele", "98": "Iran",
             "20": "Egitto", "212": "Marocco", "216": "Tunisia", "213": "Algeria", "218": "Libia",
             "234": "Nigeria", "27": "Sudafrica", "61": "Australia", "64": "Nuova Zelanda", "356": "Malta",
             "385": "Croazia", "386": "Slovenia", "381": "Serbia", "355": "Albania", "36": "Ungheria",
             "420": "Repubblica Ceca", "421": "Slovacchia", "45": "Danimarca", "46": "Svezia",
             "47": "Norvegia", "358": "Finlandia", "353": "Irlanda", "352": "Lussemburgo"}


def _t(x, n=200):
    return str(x or "").strip()[:n]


def _sez(id_, titolo, fonte):
    return {"id": id_, "titolo": titolo, "fonte": fonte, "righe": [], "nodi": [], "link": [], "errore": ""}


def _nodo(sez, kind, value, label=None, etichetta=""):
    v = _t(value, 300)
    if v and not any(n["kind"] == kind and n["value"] == v for n in sez["nodi"]):
        sez["nodi"].append({"kind": kind, "value": v, "label": label or v, "etichetta": etichetta})


def _senza_accenti(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def nickname_possibili(nome):
    """Varianti COMUNI di nickname da nome e cognome (solo suggerimenti)."""
    p = [re.sub(r"[^a-z]", "", _senza_accenti(x.lower())) for x in nome.split()]
    p = [x for x in p if x]
    if len(p) < 2:
        return []
    n, c = p[0], p[-1]
    v = [n + c, n + "." + c, n + "_" + c, n[0] + c, n + c[0], c + n, c + "." + n, n[0] + "." + c]
    return list(dict.fromkeys(x for x in v if 3 <= len(x) <= 30))


def ricerche_web(tipo, nome, extra=""):
    """Collegamenti pronti ai motori di ricerca (si aprono nel browser)."""
    if not nome:
        return []
    q = '"%s"' % nome
    ddg = "https://duckduckgo.com/?q="
    if tipo == "persona":
        voci = [("Il nome esatto", q), ("Profili LinkedIn", q + " site:linkedin.com/in"),
                ("Facebook e Instagram", q + " (site:facebook.com OR site:instagram.com)"),
                ("Documenti PDF", q + " filetype:pdf"), ("Con un'email", q + ' "@"'),
                ("Notizie", q + " " + (extra or "")), ("Albi e ordini professionali", q + " albo OR ordine OR iscritto")]
    else:
        voci = [("Il nome esatto", q), ("Sito ufficiale e contatti", q + " contatti OR contacts"),
                ("Bilanci e documenti", q + " bilancio OR filetype:pdf"),
                ("Persone che ci lavorano", q + " site:linkedin.com"),
                ("Notizie e inchieste", q + " inchiesta OR indagine OR sanzione"),
                ("Registro imprese (Italia)", q + " site:registroimprese.it OR site:ufficiocamerale.it")]
    return [[t, ddg + quote(x.strip())] for t, x in voci]


def ricerca_inversa(url):
    """Motori di ricerca inversa per una foto pubblicata su Internet."""
    if not re.match(r"^https?://", url or ""):
        return []
    u = quote(url, safe="")
    return [["Google Lens", "https://lens.google.com/uploadbyurl?url=" + u],
            ["Yandex Immagini", "https://yandex.com/images/search?rpt=imageview&url=" + u],
            ["Bing Visual Search", "https://www.bing.com/images/search?view=detailv2&iss=sbi&q=imgurl:" + u],
            ["TinEye", "https://tineye.com/search?url=" + u]]


# --------------------------------------------------------------------------
# singole ricerche (girano in parallelo, ognuna nella sua sezione)
# --------------------------------------------------------------------------
def _wikidata(S, nome, tipo):
    z = _sez("wikidata", "Persone e organizzazioni note (Wikidata)", "Wikidata")
    d = S._fetch("https://www.wikidata.org/w/api.php?action=wbsearchentities&format=json&limit=7&language=it&uselang=it&search="
                 + quote(nome), headers={"User-Agent": S._WD_UA}, timeout=20)
    for x in d.get("search") or []:
        lab = (x.get("display") or {}).get("label", {}).get("value") or x.get("label") or x.get("id")
        desc = (x.get("display") or {}).get("description", {}).get("value") or x.get("description") or ""
        z["righe"].append("%s — %s" % (lab, desc or "(nessuna descrizione)"))
        z["link"].append([lab, "https://www.wikidata.org/wiki/" + x.get("id", "")])
    if not z["righe"]:
        z["righe"].append("Nessuna voce: di solito vuol dire che non è un personaggio pubblico.")
    return z


def _notizie(S, nome):
    z = _sez("notizie", "Citazioni nelle notizie", "Google News, GDELT")
    q = nome if " " not in nome else '"%s"' % nome
    for a in ((S._news(q) or {}).get("articles") or [])[:25]:
        z["righe"].append("%s · %s · %s" % (a.get("title", ""), a.get("domain", ""), (a.get("date") or "")[:16]))
        if a.get("url"):
            z["link"].append([a.get("title", "")[:80], a["url"]])
    if not z["righe"]:
        z["righe"].append("Nessuna notizia recente con questo nome esatto.")
    return z


def _social(S, nick):
    z = _sez("social", "Profili con questo nickname", "SOCMINT di HORUS")
    d = S._socmint(nick)
    if d.get("error"):
        z["errore"] = d["error"]
        return z
    trovati = [r for r in d.get("results") or [] if r.get("found") is True]
    z["righe"].append("%d siti controllati, %d profili trovati (nomi uguali NON provano che sia la stessa persona)"
                      % (d.get("checked", 0), len(trovati)))
    for r in trovati:
        _nodo(z, "url", r["url"], "%s: %s" % (r["site"], nick), r["site"])
        z["link"].append([r["site"], r["url"]])
    return z


def _email(S, email):
    z = _sez("email", "Email: violazioni note e profili collegati", "XposedOrNot, Gravatar")
    d = S._email_intel(email)
    if d.get("error"):
        z["errore"] = d["error"]
        return z
    _nodo(z, "domain", email.split("@", 1)[1], etichetta="dominio dell'email")
    b = d.get("breaches") or []
    z["righe"].append("Compare in %d violazioni di dati note%s" % (len(b), (": " + ", ".join(b[:15])) if b else ""))
    g = d.get("gravatar") or {}
    if g:
        z["righe"].append("Profilo Gravatar: %s %s" % (g.get("name", ""), g.get("location", "")))
        if g.get("username"):
            _nodo(z, "username", g["username"], etichetta="Gravatar")
        for a in g.get("accounts") or []:
            if a.get("url"):
                _nodo(z, "url", a["url"], etichetta="account collegato")
                z["link"].append([a.get("name") or a["url"], a["url"]])
    return z


def _telefono(numero):
    z = _sez("telefono", "Numero di telefono", "prefissi internazionali")
    n = re.sub(r"[^\d+]", "", numero)
    if n.startswith("00"):
        n = "+" + n[2:]
    if not n.startswith("+"):
        z["righe"].append("Scrivilo con il prefisso internazionale (es. +39…) per sapere il Paese.")
    else:
        cifre = n[1:]
        paese = next((_PREFISSI[cifre[:k]] for k in (3, 2, 1) if cifre[:k] in _PREFISSI), "")
        z["righe"].append("Formato internazionale: %s · Paese del prefisso: %s" % (n, paese or "non riconosciuto"))
    z["righe"].append("Per operatore, tipo di linea e ricerche collegate usa la scheda Telefono (PhoneInfoga).")
    _nodo(z, "phone", n)
    return z


def _dominio(S, dom):
    z = _sez("dominio", "Sito / dominio", "RDAP, DNS")
    from nxs_horus import pivot
    for piv in ("rdap", "dns"):
        r = pivot.esegui("domain", dom, piv, S)
        if r.get("error"):
            z["righe"].append("%s: %s" % (piv.upper(), r["error"]))
            continue
        z["righe"] += r.get("righe") or []
        for nd, a in zip(r.get("nodi") or [], r.get("archi") or []):
            _nodo(z, nd["kind"], nd["value"], nd.get("label"), a.get("label", ""))
    return z


def _gleif(S, nome, paese=""):
    z = _sez("gleif", "Registro mondiale delle imprese (GLEIF / LEI)", "GLEIF")
    d = S._fetch("https://api.gleif.org/api/v1/fuzzycompletions?field=entity.legalName&q=" + quote(nome), timeout=25)
    ids = []
    for x in d.get("data") or []:
        rid = (((x.get("relationships") or {}).get("lei-records") or {}).get("data") or {}).get("id")
        if rid and rid not in ids:
            ids.append(rid)
    for lei in ids[:6]:
        try:
            r = (S._fetch("https://api.gleif.org/api/v1/lei-records/" + lei, timeout=20).get("data") or {}).get("attributes") or {}
        except Exception:                     # noqa: BLE001
            continue
        e = r.get("entity") or {}
        ind = e.get("legalAddress") or {}
        if paese and ind.get("country") and ind.get("country").upper() != paese.upper()[:2]:
            continue
        nome_l = (e.get("legalName") or {}).get("name", "")
        stato = {"ACTIVE": "attiva", "INACTIVE": "non attiva"}.get(e.get("status", ""), e.get("status", "") or "?")
        z["righe"].append("%s · %s %s · %s · n. di registro %s" % (
            nome_l, ind.get("city", ""), ind.get("country", ""), stato, e.get("registeredAs") or "-"))
        _nodo(z, "org", nome_l, etichetta="LEI " + lei)
        z["link"].append([nome_l, "https://search.gleif.org/#/record/" + lei])
        try:
            p = (S._fetch("https://api.gleif.org/api/v1/lei-records/%s/ultimate-parent" % lei, timeout=20)
                 .get("data") or {}).get("attributes") or {}
            pn = ((p.get("entity") or {}).get("legalName") or {}).get("name")
            if pn and pn != nome_l:
                z["righe"].append("  ↳ capogruppo: %s" % pn)
                _nodo(z, "org", pn, etichetta="capogruppo di " + nome_l)
        except Exception:                     # noqa: BLE001 - 404 = nessuna capogruppo
            pass
    if not z["righe"]:
        z["righe"].append("Nessuna impresa con codice LEI trovata con questo nome (le piccole imprese spesso non lo hanno).")
    return z


def _minacce(S, nome):
    z = _sez("minacce", "È un gruppo di minaccia conosciuto?", "MITRE ATT&CK, MISP Galaxy")
    from nxs_horus import attori
    r = attori.search(S._CONF_DIR, q=nome, limit=8)
    for a in ((r or {}).get("items") or [])[:8]:
        aka = ", ".join((a.get("aka") or [])[:5])
        z["righe"].append("%s%s · origine: %s · tipo: %s" % (a.get("name"), (" (anche: %s)" % aka) if aka else "",
                                                           a.get("origin") or "?", a.get("type") or "-"))
        _nodo(z, "org", a.get("name"), etichetta="attore delle minacce")
    if not z["righe"]:
        z["righe"].append("Non risulta tra i gruppi di minaccia conosciuti.")
    return z


def _opensanctions(S, nome, tipo):
    z = _sez("sanzioni", "Sanzioni e persone politicamente esposte (OpenSanctions)", "OpenSanctions")
    d = S._fetch("https://api.opensanctions.org/search/default?limit=10&q=" + quote(nome)
                 + ("&schema=Person" if tipo == "persona" else ""),
                 headers={"Authorization": "ApiKey " + fonti.chiave("opensanctions")}, timeout=25)
    for x in d.get("results") or []:
        top = ", ".join(x.get("properties", {}).get("topics", []) or [])
        z["righe"].append("%s · %s · %s · elenchi: %s" % (x.get("caption"), x.get("schema"), top or "-",
                                                         ", ".join((x.get("datasets") or [])[:4])))
        z["link"].append([x.get("caption"), "https://www.opensanctions.org/entities/%s/" % x.get("id")])
    if not z["righe"]:
        z["righe"].append("Nessuna corrispondenza negli elenchi di sanzioni e PEP.")
    return z


def _opencorporates(S, nome, paese, tipo):
    z = _sez("opencorporates", "Registri delle imprese (OpenCorporates)", "OpenCorporates")
    k = quote(fonti.chiave("opencorporates"))
    if tipo == "gruppo":
        d = S._fetch("https://api.opencorporates.com/v0.4/companies/search?per_page=10&api_token=%s&q=%s%s"
                     % (k, quote(nome), ("&country_code=" + paese.lower()[:2]) if paese else ""), timeout=30)
        for c in ((d.get("results") or {}).get("companies") or []):
            c = c.get("company") or {}
            z["righe"].append("%s · %s · %s · stato: %s" % (c.get("name"), c.get("jurisdiction_code"),
                                                           c.get("company_number"), c.get("current_status") or "-"))
            _nodo(z, "org", c.get("name"), etichetta="registro imprese")
            z["link"].append([c.get("name"), c.get("opencorporates_url")])
    else:
        d = S._fetch("https://api.opencorporates.com/v0.4/officers/search?per_page=10&api_token=%s&q=%s" % (k, quote(nome)),
                     timeout=30)
        for o in ((d.get("results") or {}).get("officers") or []):
            o = o.get("officer") or {}
            az = (o.get("company") or {}).get("name", "")
            z["righe"].append("%s · %s in %s" % (o.get("name"), o.get("position") or "carica", az))
            if az:
                _nodo(z, "org", az, etichetta=o.get("position") or "carica")
            z["link"].append([o.get("name"), o.get("opencorporates_url")])
    if not z["righe"]:
        z["righe"].append("Nessun risultato.")
    return z


# --------------------------------------------------------------------------
def scheda(S, body):
    tipo = "gruppo" if body.get("tipo") == "gruppo" else "persona"
    motivo = _t(body.get("motivo"), 300)
    nome = _t(body.get("nome"), 120)
    nick = _t(body.get("nick"), 64)
    email = _t(body.get("email"), 160).lower()
    tel = _t(body.get("telefono"), 40)
    dom = _t(body.get("dominio"), 200).lower()
    dom = re.sub(r"^https?://", "", dom).split("/")[0]
    img = _t(body.get("immagine"), 600)
    paese = _t(body.get("paese"), 40)
    if len(motivo) < 5:
        return {"error": "scrivi il motivo della ricerca (incarico, indagine, sicurezza della tua organizzazione…)"}
    if not any((nome, nick, email, tel, dom, img)):
        return {"error": "scrivi almeno un dato da cui partire"}

    lavori = []
    if nome:
        lavori.append(("Wikidata", lambda: _wikidata(S, nome, tipo)))
        lavori.append(("GDELT", lambda: _notizie(S, nome)))
        if fonti.attivo("opensanctions"):
            lavori.append(("OpenSanctions", lambda: _opensanctions(S, nome, tipo)))
        if fonti.attivo("opencorporates"):
            lavori.append(("OpenCorporates", lambda: _opencorporates(S, nome, paese, tipo)))
        if tipo == "gruppo":
            lavori.append(("GLEIF", lambda: _gleif(S, nome, paese)))
            lavori.append(("Gruppi di minaccia", lambda: _minacce(S, nome)))
    if nick and re.match(r"^[A-Za-z0-9._-]{2,64}$", nick):
        lavori.append(("Social", lambda: _social(S, nick)))
    if email and re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        lavori.append(("Email", lambda: _email(S, email)))
    if tel:
        lavori.append(("Telefono", lambda: _telefono(tel)))
    if dom and re.match(r"^(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$", dom):
        lavori.append(("Dominio", lambda: _dominio(S, dom)))

    rac = prove.corrente()

    def esegui(coppia):
        nome_f, f = coppia
        with prove.usa(rac):
            try:
                return f()
            except Exception as e:            # noqa: BLE001 - una fonte giu' non ferma le altre
                z = _sez("errore", nome_f + ": nessuna risposta", nome_f)
                m = str(e)
                z["errore"] = ("chiave rifiutata: controllala nel Centro di Controllo" if ("401" in m or "403" in m)
                               else "la fonte non ha risposto: " + m[:160])
                return z
    with ThreadPoolExecutor(max_workers=6) as ex:
        sezioni = list(ex.map(esegui, lavori))

    # aiuti preparati da HORUS (nessuna richiesta di rete)
    aiuti = _sez("aiuti", "Altre ricerche pronte (si aprono nel browser)", "HORUS")
    aiuti["link"] = ricerche_web(tipo, nome, paese)
    if tipo == "persona" and nome and not nick:
        varianti = nickname_possibili(nome)
        if varianti:
            aiuti["righe"].append("Nickname possibili da controllare: " + ", ".join(varianti))
            aiuti["varianti"] = varianti
    inv = ricerca_inversa(img)
    if inv:
        aiuti["righe"].append("Ricerca inversa della foto: dove altro compare la stessa immagine.")
        aiuti["link"] += inv
    elif not img and tipo == "persona":
        aiuti["righe"].append("Hai una foto? Scrivi il suo indirizzo web per la ricerca inversa; "
                              "per una foto sul computer usa «Metadati foto» e caricala tu nei motori.")
    # solo il nome del servizio (la descrizione tra parentesi non si tradurrebbe)
    mancanti = [c["nome"].split(" (")[0] for c in fonti.CANALI if c["id"] in ("opensanctions", "opencorporates")
                and not fonti.attivo(c["id"])]
    if mancanti and nome:
        aiuti["righe"].append("Fonti in più con chiave gratuita (Centro di Controllo → Canali dati di HORUS): "
                              + ", ".join(mancanti))
    sezioni.append(aiuti)

    radice = nome or nick or email or dom or tel or "soggetto"
    try:
        from nxs_profiles import registro
        registro.annota("horus-scheda-soggetto", tipo=tipo, motivo=motivo,
                        dati={k: v for k, v in (("nome", nome), ("nickname", nick), ("email", email),
                                                ("telefono", tel), ("dominio", dom), ("immagine", img),
                                                ("paese", paese)) if v})
    except Exception:                         # noqa: BLE001 - il registro non blocca mai
        pass
    return {"tipo": tipo, "motivo": motivo, "radice": radice, "sezioni": sezioni,
            "quando": time.strftime("%Y-%m-%d %H:%M")}
