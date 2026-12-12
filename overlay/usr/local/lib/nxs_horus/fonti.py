# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""CANALI DATI di HORUS (punto A4, 2026-12): l'elenco UNICO delle fonti, letto
sia da HORUS sia dal Centro di Controllo (tessera "Canali dati di HORUS").

Quattro gruppi, ben separati:

    libero        gratuite e senza chiave: sempre attive
    chiave        gratuite con chiave PERSONALE (basta registrarsi)
    pagamento     a pagamento: FACOLTATIVE, SPENTE DI SERIE. Si accendono solo
                  se l'utente mette la sua chiave E sposta l'interruttore.
                  L'accordo e il pagamento sono tra l'utente e il fornitore:
                  NexusSec non vende nulla e non riceve nulla.
    organizzazione piattaforme della propria organizzazione (MISP, OpenCTI,
                  TAXII): indirizzo + credenziali, usate dallo scambio CTI (A5)

Le chiavi stanno in ~/.config/nxs/<nome>.key (permessi 600), le scelte in
horus-canali.json, le piattaforme in horus-org.json (600). Nulla entra nella
distro, nulla torna al browser (HORUS sa solo SE una chiave c'e').
"""
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from urllib.parse import quote

CONF = Path.home() / ".config" / "nxs"
SCELTE = CONF / "horus-canali.json"
ORG = CONF / "horus-org.json"

# Ogni canale: id, gruppo, nome, cosa fa, come averlo (passi), link, limite,
# file della chiave, pivot che aggiunge al grafo/ricognizione {tipo: [(id, etichetta)]}
CANALI = [
    # ---------------- gratuiti, senza chiave
    {"id": "dns", "gruppo": "libero", "nome": "DNS (DNS-over-HTTPS)",
     "cosa": "Indirizzi, server di posta, server dei nomi e testi di un dominio; nome di un IP."},
    {"id": "rdap", "gruppo": "libero", "nome": "RDAP / WHOIS",
     "cosa": "Registro ufficiale di domini e reti: proprietario, date, nameserver."},
    {"id": "crtsh", "gruppo": "libero", "nome": "crt.sh (certificati)",
     "cosa": "Tutti i certificati pubblici emessi per un dominio: rivela i sottodomini."},
    {"id": "internetdb", "gruppo": "libero", "nome": "Shodan InternetDB",
     "cosa": "Porte aperte, vulnerabilità note e nomi di un IP (versione gratuita di Shodan)."},
    {"id": "urlscan", "gruppo": "libero", "nome": "URLScan (ricerca pubblica)",
     "cosa": "Scansioni pubbliche di siti: IP, ASN e pagine viste."},
    {"id": "ripestat", "gruppo": "libero", "nome": "RIPEstat",
     "cosa": "Reti (prefissi) annunciate da un sistema autonomo (ASN)."},
    {"id": "gdelt", "gruppo": "libero", "nome": "GDELT",
     "cosa": "Notizie e eventi geolocalizzati da migliaia di testate nel mondo."},

    # ---------------- gratuiti con chiave personale
    {"id": "firms", "gruppo": "chiave", "nome": "NASA FIRMS",
     "cosa": "Incendi visti dai satelliti nelle ultime 24 ore (migliaia di punti caldi).",
     "come": ["Apri la pagina della chiave NASA FIRMS.", "Scrivi la tua email e premi «Get MAP_KEY».",
              "Copia qui la sigla di 32 caratteri arrivata per email."],
     "link": "https://firms.modaps.eosdis.nasa.gov/api/map_key/",
     "limite": "Gratuita · basta l'email · 5000 richieste ogni 10 minuti.", "file": "firms"},
    {"id": "youtube", "gruppo": "chiave", "nome": "YouTube Data API",
     "cosa": "Video recenti girati vicino al centro della mappa.",
     "come": ["Crea un progetto su Google Cloud.", "Attiva «YouTube Data API v3».",
              "Credenziali → Crea credenziali → Chiave API: copiala qui."],
     "link": "https://console.cloud.google.com/apis/library/youtube.googleapis.com",
     "limite": "Gratuita, senza carta · 100 ricerche al giorno.", "file": "youtube"},
    {"id": "opensanctions", "gruppo": "chiave", "nome": "OpenSanctions (sanzioni e persone politicamente esposte)",
     "cosa": "Nella scheda persona/gruppo: controlla se un nome compare negli elenchi di sanzioni, ricercati e PEP di tutto il mondo.",
     "come": ["Registrati su opensanctions.org (gratis per uso non commerciale).", "Apri «API keys» e crea una chiave.",
              "Copiala qui."],
     "link": "https://www.opensanctions.org/api/",
     "limite": "Gratuita per uso non commerciale (giornalismo, ricerca); a pagamento per le aziende.", "file": "opensanctions"},
    {"id": "opencorporates", "gruppo": "chiave", "nome": "OpenCorporates (registri delle imprese)",
     "cosa": "Nella scheda persona/gruppo: aziende con quel nome in oltre 140 registri, e le cariche di una persona (amministratore, socio…).",
     "come": ["Chiedi una chiave gratuita su opencorporates.com (per giornalisti, ricercatori, ONG).",
              "Quando arriva, copiala qui."],
     "link": "https://opencorporates.com/api_accounts/new",
     "limite": "Gratuita per uso pubblico e non commerciale, su richiesta.", "file": "opencorporates"},
    {"id": "aisstream", "gruppo": "chiave", "nome": "aisstream.io (navi di tutto il mondo)",
     "cosa": "Il livello Navi passa dal solo Nord Europa alle navi di tutto il mondo viste dai ricevitori a terra.",
     "come": ["Accedi ad aisstream.io con un account GitHub (gratis).", "Apri «API Keys» e crea una chiave.",
              "Copiala qui."],
     "link": "https://aisstream.io/apikeys",
     "limite": "Gratuita.", "file": "aisstream"},
    {"id": "abuseipdb", "gruppo": "chiave", "nome": "AbuseIPDB",
     "cosa": "Reputazione di un IP: quante segnalazioni di abuso, da quando, che tipo di rete.",
     "come": ["Registrati su AbuseIPDB (gratis).", "Account → API → «Create Key».", "Copia qui la chiave."],
     "link": "https://www.abuseipdb.com/account/api",
     "limite": "Piano gratuito: 1000 controlli al giorno.", "file": "abuseipdb",
     "pivot": {"ip": [("abuseipdb", "Reputazione (AbuseIPDB)")]}},
    {"id": "otx", "gruppo": "chiave", "nome": "AlienVault OTX",
     "cosa": "In quali campagne di minaccia («pulse») compare un IP o un dominio; DNS storico.",
     "come": ["Registrati su OTX (gratis).", "Apri le impostazioni del profilo.", "Copia la «OTX Key»."],
     "link": "https://otx.alienvault.com/api",
     "limite": "Gratuita · limiti generosi.", "file": "otx",
     "pivot": {"ip": [("otx", "Campagne di minaccia (OTX)")],
               "domain": [("otx", "Campagne di minaccia (OTX)"), ("otx-dns", "DNS storico (OTX)")]}},
    {"id": "virustotal", "gruppo": "chiave", "nome": "VirusTotal",
     "cosa": "Quanti antivirus e servizi segnalano un dominio o un IP; IP visti nel tempo.",
     "come": ["Registrati su VirusTotal (gratis).", "Apri il menu del profilo → «API key».", "Copia qui la chiave."],
     "link": "https://www.virustotal.com/gui/my-apikey",
     "limite": "Piano pubblico: 4 richieste al minuto, 500 al giorno, uso non commerciale.", "file": "virustotal",
     "pivot": {"ip": [("virustotal", "Segnalazioni (VirusTotal)")],
               "domain": [("virustotal", "Segnalazioni (VirusTotal)"), ("vt-ip", "IP nel tempo (VirusTotal)")]}},
    {"id": "greynoise", "gruppo": "chiave", "nome": "GreyNoise",
     "cosa": "Dice se un IP fa scansioni di massa su Internet (rumore) o è un servizio noto e innocuo.",
     "come": ["Registrati su GreyNoise (gratis, piano Community).", "Account → API Key.", "Copia qui la chiave."],
     "link": "https://viz.greynoise.io/account/api-key",
     "limite": "Community: funziona anche senza chiave, con limite giornaliero più basso.", "file": "greynoise",
     "senza_chiave": True, "pivot": {"ip": [("greynoise", "Rumore di Internet (GreyNoise)")]}},
    {"id": "securitytrails", "gruppo": "chiave", "nome": "SecurityTrails",
     "cosa": "DNS storico: a quali IP puntava un dominio negli anni.",
     "come": ["Registrati su SecurityTrails (piano gratuito).", "Apri «API Keys».", "Copia qui la chiave."],
     "link": "https://securitytrails.com/app/account/credentials",
     "limite": "Piano gratuito: 50 richieste al mese.", "file": "securitytrails",
     "pivot": {"domain": [("securitytrails", "DNS storico (SecurityTrails)")]}},
    {"id": "wigle", "gruppo": "chiave", "nome": "WiGLE (reti Wi-Fi nel mondo)",
     "cosa": "GEOINT → Reti Wi-Fi e celle: dove è stata vista una rete Wi-Fi (nome o indirizzo), in tutto il mondo.",
     "come": ["Registrati su wigle.net (gratis).", "Apri «Account» e premi «Show my token».",
              "Copia qui il valore «Encoded for use» (oppure «nome API:token»)."],
     "link": "https://wigle.net/account",
     "limite": "Gratuita per uso non commerciale · poche ricerche al giorno.", "file": "wigle"},
    {"id": "opencellid", "gruppo": "chiave", "nome": "OpenCelliD (celle telefoniche)",
     "cosa": "GEOINT → Reti Wi-Fi e celle: posizione delle antenne 2G-5G; si scarica un Paese alla volta e poi funziona senza rete.",
     "come": ["Registrati su opencellid.org (gratis).", "Apri «Tokens» nella tua pagina.", "Copia qui il token."],
     "link": "https://opencellid.org/register.php",
     "limite": "Gratuita · dati CC BY-SA 4.0 · pochi download completi al giorno.", "file": "opencellid"},
    {"id": "acled", "gruppo": "chiave", "nome": "ACLED",
     "cosa": "Conflitti e proteste verificati da ricercatori, con attori e vittime (livello della mappa).",
     "come": ["Registrati su ACLED con un account gratuito (myACLED).",
              "Scrivi qui email e password e premi «Accedi».",
              "HORUS le usa una volta sola: salva solo il permesso di accesso, mai la password."],
     "link": "https://acleddata.com/register/", "accesso": True,
     "limite": "Gratuito per uso non commerciale (licenza ACLED). Il permesso dura 14 giorni dall'ultimo uso.",
     "file": "acled"},

    # ---------------- a pagamento (facoltativi, spenti di serie)
    {"id": "aisprem", "gruppo": "pagamento", "nome": "AIS satellitare (Datalastic)",
     "cosa": "Navi anche in mare aperto, dove non arrivano i ricevitori a terra: si aggiungono al livello Navi.",
     "come": ["Crea un account Datalastic e scegli un piano.", "Copia qui la chiave API.",
              "Accendi l'interruttore: il livello Navi userà anche il satellite attorno al centro della mappa."],
     "link": "https://datalastic.com/pricing/",
     "limite": "A pagamento, a crediti: ogni aggiornamento della zona ne consuma (HORUS lo ripete al massimo ogni 10 minuti).",
     "file": "ais-premium"},
    {"id": "shodan", "gruppo": "pagamento", "nome": "Shodan (API completa)",
     "cosa": "Scheda completa di un IP: servizi, versioni, certificati, storico delle porte.",
     "come": ["Acquista un piano Shodan (anche la «membership» a vita).", "Account → API Key.", "Copia qui la chiave."],
     "link": "https://account.shodan.io/",
     "limite": "A pagamento: prezzi sul sito di Shodan.", "file": "shodan",
     "pivot": {"ip": [("shodan", "Scheda completa (Shodan)")]}},
    {"id": "censys", "gruppo": "pagamento", "nome": "Censys",
     "cosa": "Scansioni complete di Internet: host, servizi e certificati.",
     "come": ["Crea un account Censys e scegli un piano.", "Crea un «Personal Access Token».", "Copia qui il token."],
     "link": "https://platform.censys.io/",
     "limite": "Piani a pagamento (una quota gratuita può esistere): condizioni sul sito di Censys.",
     "file": "censys", "pivot": {"ip": [("censys", "Host e servizi (Censys)")]}},
    {"id": "whoisxml", "gruppo": "pagamento", "nome": "WHOIS storico (WhoisXML API)",
     "cosa": "Tutti i proprietari passati di un dominio, anche prima della privacy.",
     "come": ["Crea un account WhoisXML API e acquista crediti.", "Copia qui la chiave API."],
     "link": "https://whois-history.whoisxmlapi.com/",
     "limite": "A crediti: prezzi sul sito del fornitore.", "file": "whoisxml",
     "pivot": {"domain": [("whoisxml", "WHOIS storico (WhoisXML)")]}},

    # ---------------- piattaforme della propria organizzazione (A5)
    {"id": "misp", "gruppo": "organizzazione", "nome": "MISP",
     "cosa": "Importa eventi e indicatori dal MISP della tua organizzazione; invia il fascicolo come evento.",
     "campi": ["url", "key"], "link": "https://www.misp-project.org/"},
    {"id": "opencti", "gruppo": "organizzazione", "nome": "OpenCTI",
     "cosa": "Importa indicatori e rapporti dalla piattaforma OpenCTI della tua organizzazione.",
     "campi": ["url", "token"], "link": "https://filigran.io/solutions/open-cti/"},
    {"id": "taxii", "gruppo": "organizzazione", "nome": "Feed TAXII 2.1",
     "cosa": "Feed standard di threat intelligence (STIX 2.1): indirizzo della raccolta e, se serve, utente.",
     "campi": ["url", "user", "password"], "link": "https://oasis-open.github.io/cti-documentation/"},
]
PER_ID = {c["id"]: c for c in CANALI}


# --------------------------------------------------------------------------
# archivio delle chiavi e delle scelte
# --------------------------------------------------------------------------
def _scrivi600(p, testo):
    CONF.mkdir(parents=True, exist_ok=True)
    fd = os.open(str(p), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(testo)


def chiave(cid):
    if cid == "acled":
        t = _acled_letto()
        return "accesso" if t.get("refresh") and t.get("rexp", 0) > time.time() else ""
    c = PER_ID.get(cid) or {}
    nome = c.get("file") or cid
    env = os.environ.get("NXS_%s_KEY" % re.sub(r"\W", "_", nome).upper(), "").strip()
    if env:
        return env
    try:
        return (CONF / ("%s.key" % nome)).read_text().strip()
    except OSError:
        return ""


# --------------------------------------------------------------------------
# ACLED: accesso OAuth (dal 2025 niente piu' chiavi). Email e password si usano
# UNA volta per avere il permesso; si salvano solo access/refresh token (600).
# --------------------------------------------------------------------------
_ACLED_FILE = CONF / "acled-token.json"
_ACLED_URL = "https://acleddata.com/oauth/token"


def _acled_letto():
    try:
        return json.loads(_ACLED_FILE.read_text())
    except (OSError, ValueError):
        return {}


def _acled_post(campi):
    req = urllib.request.Request(_ACLED_URL, data=urllib.parse.urlencode(campi).encode(),
                                 headers={"Content-Type": "application/x-www-form-urlencoded",
                                          "User-Agent": "NexusSec-HORUS/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            d = json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403):
            raise RuntimeError("ACLED ha rifiutato l'accesso: controlla email e password")
        raise RuntimeError("ACLED non risponde (errore %d)" % e.code)
    except urllib.error.URLError as e:
        raise RuntimeError("ACLED non raggiungibile: %s" % e.reason)
    if not d.get("access_token"):
        raise RuntimeError("risposta inattesa da ACLED")
    now = time.time()
    t = {"access": d["access_token"], "refresh": d.get("refresh_token", ""),
         "exp": now + int(d.get("expires_in") or 86400) - 120, "rexp": now + 14 * 86400 - 600}
    _scrivi600(_ACLED_FILE, json.dumps(t))
    return t


def acled_accedi(email, password):
    """Chiamata dal Centro di Controllo. La password NON viene salvata."""
    email, password = (email or "").strip(), password or ""
    if not email or not password:
        return {"ok": False, "msg": "scrivi email e password del tuo account myACLED"}
    try:
        _acled_post({"username": email, "password": password, "grant_type": "password",
                     "client_id": "acled", "scope": "authenticated"})
    except RuntimeError as e:
        return {"ok": False, "msg": str(e)}
    return {"ok": True, "msg": "accesso riuscito: la password non è stata salvata"}


def acled_token(_S=None):
    """Permesso valido (rinnovato da solo); "" se serve accedere di nuovo."""
    t = _acled_letto()
    if not t.get("access"):
        return ""
    if t.get("exp", 0) > time.time():
        return t["access"]
    if t.get("refresh") and t.get("rexp", 0) > time.time():
        try:
            return _acled_post({"refresh_token": t["refresh"], "grant_type": "refresh_token",
                                "client_id": "acled"})["access"]
        except RuntimeError:
            return ""
    return ""


def salva_chiave(cid, valore):
    c = PER_ID.get(cid)
    if not c or c["gruppo"] not in ("chiave", "pagamento"):
        return False
    p = CONF / ("%s.key" % c.get("file", cid))
    if cid == "acled":
        if (valore or "").strip():
            return False              # ACLED: solo «Accedi» (acled_accedi), mai una chiave
        p = _ACLED_FILE
    valore = (valore or "").strip()
    if not valore:
        try:
            p.unlink()
        except OSError:
            pass
    else:
        _scrivi600(p, valore + "\n")
    return True


def _scelte():
    try:
        d = json.loads(SCELTE.read_text())
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def imposta_attivo(cid, on):
    d = _scelte()
    d.setdefault("attivi", {})[cid] = bool(on)
    CONF.mkdir(parents=True, exist_ok=True)
    SCELTE.write_text(json.dumps(d, indent=1))


def attivo(cid):
    """Un canale e' usato da HORUS solo se attivo:
       libero = sempre; chiave = chiave presente (o senza_chiave) e non spento;
       pagamento = chiave presente E acceso esplicitamente dall'utente."""
    c = PER_ID.get(cid)
    if not c:
        return False
    scelte = _scelte().get("attivi", {})
    g = c["gruppo"]
    if g == "libero":
        return scelte.get(cid, True)
    if g == "chiave":
        return (bool(chiave(cid)) or c.get("senza_chiave", False)) and scelte.get(cid, True)
    if g == "pagamento":
        return bool(chiave(cid)) and scelte.get(cid, False) is True
    if g == "organizzazione":
        return bool(org(cid).get("url")) and scelte.get(cid, True)
    return False


def org(cid):
    try:
        d = json.loads(ORG.read_text())
        return d.get(cid) or {}
    except (OSError, ValueError):
        return {}


def salva_org(cid, valori):
    c = PER_ID.get(cid)
    if not c or c["gruppo"] != "organizzazione":
        return False
    try:
        d = json.loads(ORG.read_text())
    except (OSError, ValueError):
        d = {}
    pulito = {k: str(valori.get(k) or "").strip() for k in c.get("campi", [])}
    if "verify_tls" in valori:
        pulito["verify_tls"] = bool(valori["verify_tls"])
    if not pulito.get("url"):
        d.pop(cid, None)
    else:
        if not re.match(r"^https?://", pulito["url"]):
            return False
        d[cid] = pulito
    _scrivi600(ORG, json.dumps(d, indent=1))
    return True


_LINGUE = {}


def _tradotto(testo, lingua):
    """Testi del catalogo nella lingua scelta (data/fonti-lingue.json); l'italiano e' la sorgente."""
    if not lingua or lingua == "it" or not testo:
        return testo
    if not _LINGUE:
        try:
            _LINGUE.update(json.loads((Path(__file__).parent / "data" / "fonti-lingue.json").read_text("utf-8")))
        except (OSError, ValueError):
            _LINGUE["-"] = {}
    return (_LINGUE.get(testo) or {}).get(lingua) or testo


def elenco(lingua=None):
    """Per HORUS e il Centro di Controllo: mai il valore delle chiavi.
    `lingua`: it/en/fr/es/de per i testi del catalogo (None = italiano)."""
    out = []
    sc = _scelte().get("attivi", {})
    for c in CANALI:
        x = {k: v for k, v in c.items() if k != "pivot"}
        for campo in ("nome", "cosa", "limite"):
            if x.get(campo):
                x[campo] = _tradotto(x[campo], lingua)
        if x.get("come"):
            x["come"] = [_tradotto(p, lingua) for p in x["come"]]
        x["impostata"] = bool(chiave(c["id"])) if c["gruppo"] in ("chiave", "pagamento") else \
            (bool(org(c["id"]).get("url")) if c["gruppo"] == "organizzazione" else True)
        x["attivo"] = attivo(c["id"])
        x["interruttore"] = sc.get(c["id"], c["gruppo"] != "pagamento")
        if c["gruppo"] == "organizzazione":
            o = org(c["id"])
            x["url"] = o.get("url", "")
        x["pivot"] = {k: [p[1] for p in v] for k, v in (c.get("pivot") or {}).items()}
        out.append(x)
    return out


# --------------------------------------------------------------------------
# verifica di una chiave (una richiesta leggera al servizio)
# --------------------------------------------------------------------------
def verifica(cid, fetch):
    c = PER_ID.get(cid)
    k = chiave(cid)
    if not c:
        return {"ok": False, "msg": "canale sconosciuto"}
    if c["gruppo"] in ("chiave", "pagamento") and not k and not c.get("senza_chiave"):
        return {"ok": False, "msg": "chiave non impostata"}
    try:
        if cid == "abuseipdb":
            d = fetch("https://api.abuseipdb.com/api/v2/check?ipAddress=8.8.8.8",
                      headers={"Key": k, "Accept": "application/json"})
            ok = "data" in d
        elif cid == "otx":
            d = fetch("https://otx.alienvault.com/api/v1/user/me", headers={"X-OTX-API-KEY": k})
            ok = bool(d.get("username") or d.get("user_id") or d)
        elif cid == "virustotal":
            d = fetch("https://www.virustotal.com/api/v3/ip_addresses/8.8.8.8", headers={"x-apikey": k})
            ok = "data" in d
        elif cid == "greynoise":
            d = fetch("https://api.greynoise.io/v3/community/8.8.8.8", headers=({"key": k} if k else {}))
            ok = "ip" in d
        elif cid == "securitytrails":
            d = fetch("https://api.securitytrails.com/v1/ping", headers={"APIKEY": k})
            ok = d.get("success") is True
        elif cid == "shodan":
            d = fetch("https://api.shodan.io/api-info?key=" + quote(k))
            ok = "plan" in d
        elif cid == "censys":
            d = fetch("https://api.platform.censys.io/v3/global/asset/host/8.8.8.8",
                      headers={"Authorization": "Bearer " + k, "Accept": "application/vnd.censys.api.v3.host.v1+json"})
            ok = bool(d)
        elif cid == "whoisxml":
            d = fetch("https://user.whoisxmlapi.com/user-service/account-balance?apiKey=" + quote(k))
            ok = "data" in d
        elif cid == "acled":
            tok = acled_token()
            if not tok:
                return {"ok": False, "msg": "accesso scaduto o mancante: premi «Accedi»"}
            d = fetch("https://acleddata.com/api/acled/read?limit=1&fields=event_id_cnty",
                      headers={"Authorization": "Bearer " + tok})
            ok = d.get("success") is not False
        elif cid == "wigle":
            from nxs_horus import reti
            d = fetch("https://api.wigle.net/api/v2/profile/user", headers=reti._wigle_auth(k))
            ok = bool(d.get("success") or d.get("userid") or d.get("user"))
        elif cid == "opencellid":
            d = fetch("https://opencellid.org/cell/get?key=" + quote(k) +
                      "&mcc=222&mnc=1&lac=1&cellid=1&format=json")
            ok = "invalid" not in json.dumps(d).lower() and "token" not in json.dumps(d).lower()
        elif cid == "aisprem":
            d = fetch("https://api.datalastic.com/api/v0/stat?api-key=" + quote(k))
            ok = bool(d.get("data"))
        elif cid in ("firms", "youtube"):
            return {"ok": None, "msg": "verifica dalle Impostazioni di HORUS"}
        else:
            return {"ok": None, "msg": "niente da verificare"}
    except Exception as e:                   # noqa: BLE001
        msg = str(e)
        if "401" in msg or "403" in msg:
            msg = "chiave rifiutata dal servizio (%s)" % msg[:80]
        return {"ok": False, "msg": msg[:200]}
    return {"ok": bool(ok), "msg": "chiave valida" if ok else "risposta inattesa dal servizio"}


# --------------------------------------------------------------------------
# pivot e ricognizione con le fonti a chiave (agganciati al server)
# --------------------------------------------------------------------------
def menu_extra():
    out = []
    for c in CANALI:
        if not c.get("pivot") or not attivo(c["id"]):
            continue
        for kind, lista in c["pivot"].items():
            for pid, lab in lista:
                out.append({"kind": kind, "id": pid, "label": lab, "desc": c["cosa"],
                            "fonte": "pagamento" if c["gruppo"] == "pagamento" else "chiave",
                            "canale": c["id"]})
    return out


_PIV_CANALE = {p: c["id"] for c in CANALI for v in (c.get("pivot") or {}).values() for p, _l in v}


def pivot_extra(kind, value, piv, E, S):
    """Esegue un pivot con chiave. Scrive in E (nodi/archi/righe). Ritorna
    None se tutto bene, {"error":...} altrimenti."""
    cid = _PIV_CANALE.get(piv)
    if not cid:
        return {"error": "ricerca non disponibile per questo nodo"}
    if not attivo(cid):
        return {"error": "fonte non attiva: impostala nel Centro di Controllo → Canali dati di HORUS"}
    k = chiave(cid)
    f = S._fetch
    if piv == "abuseipdb":
        d = (f("https://api.abuseipdb.com/api/v2/check?maxAgeInDays=90&verbose&ipAddress=" + quote(value),
               headers={"Key": k, "Accept": "application/json"}) or {}).get("data") or {}
        E.righe.append("punteggio di abuso %s%% · %s segnalazioni · ultima %s" % (
            d.get("abuseConfidenceScore"), d.get("totalReports"), (d.get("lastReportedAt") or "-")[:10]))
        if d.get("usageType"):
            E.righe.append("uso: " + d["usageType"])
        if d.get("isp"):
            E.nodo("org", d["isp"], etichetta="ISP (AbuseIPDB)")
        if d.get("domain"):
            E.nodo("domain", d["domain"], etichetta="dominio della rete")
    elif piv == "otx":
        tipo = "IPv4" if kind == "ip" else "domain"
        d = f("https://otx.alienvault.com/api/v1/indicators/%s/%s/general" % (tipo, quote(value)),
              headers={"X-OTX-API-KEY": k})
        pi = d.get("pulse_info") or {}
        E.righe.append("citato in %s campagne (pulse)" % pi.get("count", 0))
        for p in (pi.get("pulses") or [])[:15]:
            E.righe.append("pulse: %s" % p.get("name", ""))
            for a in (p.get("adversary") and [p["adversary"]]) or []:
                E.nodo("org", a, etichetta="attore (OTX)")
    elif piv == "otx-dns":
        d = f("https://otx.alienvault.com/api/v1/indicators/domain/%s/passive_dns" % quote(value),
              headers={"X-OTX-API-KEY": k})
        for r in (d.get("passive_dns") or [])[:50]:
            a = r.get("address") or ""
            if re.match(r"^\d+\.\d+\.\d+\.\d+$", a):
                E.nodo("ip", a, etichetta="DNS storico %s" % (r.get("first") or "")[:10])
    elif piv == "virustotal":
        tipo = "ip_addresses" if kind == "ip" else "domains"
        d = (f("https://www.virustotal.com/api/v3/%s/%s" % (tipo, quote(value)), headers={"x-apikey": k})
             .get("data") or {}).get("attributes") or {}
        st = d.get("last_analysis_stats") or {}
        E.righe.append("segnalato da %s motori come malevolo, %s come sospetto (su %s)" % (
            st.get("malicious", 0), st.get("suspicious", 0), sum(v for v in st.values() if isinstance(v, int))))
        if d.get("as_owner"):
            E.nodo("org", d["as_owner"], etichetta="rete (VirusTotal)")
        if d.get("registrar"):
            E.nodo("org", d["registrar"], etichetta="registrar (VirusTotal)")
    elif piv == "vt-ip":
        d = f("https://www.virustotal.com/api/v3/domains/%s/resolutions?limit=40" % quote(value), headers={"x-apikey": k})
        for r in d.get("data") or []:
            a = (r.get("attributes") or {})
            if a.get("ip_address"):
                import time as _t
                quando = _t.strftime("%Y-%m-%d", _t.gmtime(a.get("date") or 0))
                E.nodo("ip", a["ip_address"], etichetta="risolto il %s" % quando)
    elif piv == "greynoise":
        try:
            d = f("https://api.greynoise.io/v3/community/" + quote(value), headers=({"key": k} if k else {}))
        except Exception as e:                # noqa: BLE001
            if "404" not in str(e):
                raise
            E.righe.append("GreyNoise non ha mai visto questo IP fare scansioni su Internet")
            return None
        E.righe.append("rumore di Internet: %s · servizio noto: %s · classificazione: %s" % (
            "sì" if d.get("noise") else "no", "sì" if d.get("riot") else "no", d.get("classification", "-")))
        if d.get("name") and d["name"] != "unknown":
            E.nodo("org", d["name"], etichetta="GreyNoise")
    elif piv == "securitytrails":
        d = f("https://api.securitytrails.com/v1/history/%s/dns/a" % quote(value), headers={"APIKEY": k})
        for r in (d.get("records") or [])[:40]:
            for v in r.get("values") or []:
                if v.get("ip"):
                    E.nodo("ip", v["ip"], etichetta="DNS storico %s→%s" % (r.get("first_seen", ""), r.get("last_seen", "")))
    elif piv == "shodan":
        d = f("https://api.shodan.io/shodan/host/%s?key=%s" % (quote(value), quote(k)))
        if d.get("org"):
            E.nodo("org", d["org"], etichetta="organizzazione (Shodan)")
        for h in (d.get("hostnames") or []) + (d.get("domains") or []):
            E.nodo("domain", h, etichetta="Shodan")
        if d.get("ports"):
            E.nodo("port", ", ".join(str(p) for p in d["ports"][:30]), etichetta="porte (Shodan)")
        for s in (d.get("data") or [])[:20]:
            E.righe.append("%s/%s %s %s" % (s.get("port"), s.get("transport", ""), s.get("product", ""), s.get("version", "")))
        if d.get("vulns"):
            E.righe.append("CVE: " + ", ".join(list(d["vulns"])[:30]))
    elif piv == "censys":
        d = f("https://api.platform.censys.io/v3/global/asset/host/" + quote(value),
              headers={"Authorization": "Bearer " + k, "Accept": "application/vnd.censys.api.v3.host.v1+json"})
        res = (d.get("result") or {}).get("resource") or d.get("resource") or {}
        for s in (res.get("services") or [])[:30]:
            E.righe.append("%s/%s %s" % (s.get("port"), s.get("transport_protocol", ""), s.get("protocol", "")))
        a = (res.get("autonomous_system") or {})
        if a.get("asn"):
            E.nodo("asn", "AS%s" % a["asn"], etichetta="ASN (Censys)")
        for n in (res.get("dns") or {}).get("names") or []:
            E.nodo("domain", n, etichetta="Censys")
    elif piv == "whoisxml":
        d = f("https://whois-history.whoisxmlapi.com/api/v1?apiKey=%s&domainName=%s&mode=purchase&outputFormat=JSON"
              % (quote(k), quote(value)), timeout=40)
        for r in (d.get("records") or [])[:30]:
            reg = (r.get("registrantContact") or {})
            chi = reg.get("organization") or reg.get("name") or ""
            if chi:
                E.nodo("person" if reg.get("name") and not reg.get("organization") else "org", chi,
                       etichetta="proprietario %s" % (r.get("createdDateISO8601") or "")[:10])
            for em in [reg.get("email")] if reg.get("email") else []:
                E.nodo("email", em, etichetta="email del proprietario")
    else:
        return {"error": "ricerca non disponibile"}
    return None


_AIS_CACHE = {}


def ais_satellite(fetch, bbox):
    """Navi dal satellite (Datalastic, a pagamento) attorno al centro del
    riquadro. Solo se l'utente l'ha ACCESO. Ritorna feature come il livello Navi."""
    if not attivo("aisprem") or not bbox:
        return []
    import math
    lamin, lomin, lamax, lomax = bbox
    lat, lon = (lamin + lamax) / 2, (lomin + lomax) / 2
    meta_diag_km = math.hypot((lamax - lamin) * 111, (lomax - lomin) * 111 * math.cos(math.radians(lat))) / 2
    nm = int(max(5, min(50, meta_diag_km / 1.852)))       # Datalastic: raggio massimo 50 miglia
    chiave_zona = (round(lat * 2) / 2, round(lon * 2) / 2, nm // 10)
    hit = _AIS_CACHE.get(chiave_zona)
    if hit and time.time() - hit[0] < 600:
        return hit[1]
    d = fetch("https://api.datalastic.com/api/v0/vessel_inradius?api-key=%s&lat=%.4f&lon=%.4f&radius=%d"
              % (quote(chiave("aisprem")), lat, lon, nm), timeout=40)
    feats = []
    for v in ((d.get("data") or {}).get("vessels") or [])[:2000]:
        try:
            la, lo = float(v["lat"]), float(v["lon"])
        except (KeyError, TypeError, ValueError):
            continue
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [lo, la]},
                      "properties": {"mmsi": v.get("mmsi"), "name": v.get("name") or "", "imo": v.get("imo"),
                                     "sog": v.get("speed"), "cog": v.get("course"), "heading": v.get("heading"),
                                     "destination": v.get("destination") or "", "fonte": "satellite (Datalastic)"}})
    if len(_AIS_CACHE) > 200:
        _AIS_CACHE.clear()
    _AIS_CACHE[chiave_zona] = (time.time(), feats)
    return feats


def aggancia(S):
    """Collega pivot e menu al server (chiamato una volta all'import)."""
    S.PIVOT_EXTRA = lambda kind, value, piv, E: pivot_extra(kind, value, piv, E, S)
    S.PIVOT_MENU_EXTRA = menu_extra
