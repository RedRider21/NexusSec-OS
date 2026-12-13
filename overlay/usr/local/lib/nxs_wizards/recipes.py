# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Caricamento e gestione delle ricette dei wizard.

Due sorgenti, fuse in un unico elenco:
  - STANDARD  : /usr/local/share/nexussec/wizards.json (parte della distro,
                sola lettura; accanto a profiles.json/repo.json).
  - PERSONALI : ~/.config/nxs/wizards/<id>.json (uno per file, creati
                dall'utente col costruttore; scrivibili e persistenti nella home).

I wizard personali possono aggiungersi agli standard e, se hanno lo stesso id,
sovrascriverli. Ogni ricetta caricata riceve i campi calcolati `id` e `custom`.

Schema di una ricetta (v2, retro-compatibile con la v1 senza modes/options):
  name, icon, description, profile(opz.)
  fields:  [{key,label,placeholder,required,type}]         input testuali/file
  modes:   [{id,label,desc,default,vars:{...}}]            intensita' (scelta 1)
  options: [{id,label,desc,default}]                       spunte indipendenti
  steps:   [{tool,desc,args,modes:[...],needs:[...]}]       catena di tool
           - `modes` (opz.): lo step gira solo con una di quelle intensita';
           - `needs` (opz.): lo step gira solo se TUTTE quelle opzioni sono attive;
           - senza gate lo step gira sempre. Negli args: {campo}, {var-di-modalita'},
             {outdir} (cartella step), {loot} (cartella run).

Niente GTK qui: importabile headless (CLI/runner).
"""
from __future__ import annotations

import json

from nxs_profiles import model  # per riusare PREFIX e CONF_DIR

WIZARDS_JSON = model.PREFIX / "wizards.json"
USER_DIR = model.CONF_DIR / "wizards"


# --------------------------------------------------------------- caricamento
def _load_standard() -> dict:
    try:
        return dict(json.loads(WIZARDS_JSON.read_text()).get("wizards", {}))
    except (OSError, ValueError):
        return {}


def _load_user() -> dict:
    """Legge ~/.config/nxs/wizards/*.json (un wizard per file, id = nome file)."""
    out: dict = {}
    try:
        files = sorted(USER_DIR.glob("*.json"))
    except OSError:
        return out
    for fp in files:
        try:
            obj = json.loads(fp.read_text())
        except (OSError, ValueError):
            continue
        if isinstance(obj, dict) and obj.get("steps") is not None:
            out[fp.stem] = obj
    return out


def _merged() -> dict:
    """{id: ricetta} standard + personali (i personali vincono su pari id)."""
    std = _load_standard()
    usr = _load_user()
    merged: dict = {}
    for wid, w in std.items():
        w = dict(w)
        w["id"] = wid
        w["custom"] = False
        merged[wid] = w
    for wid, w in usr.items():
        w = dict(w)
        w["id"] = wid
        w["custom"] = True
        merged[wid] = w
    return merged


# ---------------------------------------------------------------- traduzione
def wtr(w: dict, suffix: str, default: str = "") -> str:
    """Traduce un campo testuale di una ricetta STANDARD nella lingua attiva
    (chiave `wiz.<id>.<suffix>` in nxs_i18n). Le ricette PERSONALI restano
    com'e' scritte dall'utente. Ricaduta sul testo `default` (l'italiano del
    JSON) se manca la chiave o l'i18n non e' disponibile: la UI non si rompe."""
    if not w or w.get("custom"):
        return default
    try:
        from nxs_i18n import t
        key = "wiz.%s.%s" % (w.get("id", ""), suffix)
        val = t(key)
        return val if val != key else default
    except Exception:                       # noqa: BLE001
        return default


def wtr_step(wiz: dict, st: dict, default: str = "") -> str:
    """Descrizione tradotta di uno step, individuato per posizione nella ricetta
    originale (il runner filtra gli step ma ne conserva gli oggetti)."""
    i = next((k for k, x in enumerate(wiz.get("steps", [])) if x is st), None)
    if i is None:
        return default
    return wtr(wiz, "s.%d.desc" % i, default)


# ------------------------------------------------------------------- query
def all_wizards() -> dict:
    """{id: ricetta} di tutti i wizard (standard + personali)."""
    return _merged()


def get(wid: str) -> dict | None:
    return _merged().get(wid)


def for_profile(profile: str) -> list[tuple[str, dict]]:
    """Wizard pertinenti a un profilo (piu' quelli senza profilo = generici)."""
    out = []
    for wid, w in _merged().items():
        p = w.get("profile")
        if p is None or p == profile:
            out.append((wid, w))
    return out


def is_custom(wid: str) -> bool:
    w = get(wid)
    return bool(w and w.get("custom"))


def is_standard(wid: str) -> bool:
    """True se la procedura esiste nella distro (wizards.json)."""
    return wid in _load_standard()


def is_override(wid: str) -> bool:
    """True se e' una procedura della distro che l'utente ha modificato: la sua
    copia personale (stesso id) sostituisce l'originale, che resta intatto e si
    puo' ripristinare cancellando la copia."""
    return is_custom(wid) and is_standard(wid)


def for_edit(wid: str) -> dict | None:
    """Copia della ricetta pronta per il costruttore. Per una procedura della
    distro non ancora modificata i testi arrivano TRADOTTI nella lingua attiva
    (cosi' chi la modifica la vede come la usa); salvandola diventa una copia
    personale con lo stesso id."""
    w = get(wid)
    if not w:
        return None
    w = json.loads(json.dumps(w))           # copia profonda
    if w.get("custom"):
        return w
    w["name"] = wtr(w, "name", w.get("name", wid))
    w["description"] = wtr(w, "desc", w.get("description", ""))
    for f in w.get("fields", []) or []:
        k = f.get("key", "")
        f["label"] = wtr(w, "f.%s.label" % k, f.get("label", ""))
        f["placeholder"] = wtr(w, "f.%s.ph" % k, f.get("placeholder", ""))
    for m in w.get("modes", []) or []:
        m["label"] = wtr(w, "m.%s.label" % m.get("id", ""), m.get("label", ""))
        m["desc"] = wtr(w, "m.%s.desc" % m.get("id", ""), m.get("desc", ""))
    for o in w.get("options", []) or []:
        o["label"] = wtr(w, "o.%s.label" % o.get("id", ""), o.get("label", ""))
        o["desc"] = wtr(w, "o.%s.desc" % o.get("id", ""), o.get("desc", ""))
    for i, s in enumerate(w.get("steps", []) or []):
        s["desc"] = wtr(w, "s.%d.desc" % i, s.get("desc", ""))
    return w


# ------------------------------------------------------- modalita' / opzioni
def default_mode(wiz: dict) -> str | None:
    """Id della modalita' preselezionata (la prima con default=true, altrimenti
    la prima in elenco). None se il wizard non ha modalita'."""
    modes = wiz.get("modes") or []
    if not modes:
        return None
    for m in modes:
        if m.get("default"):
            return m.get("id")
    return modes[0].get("id")


def mode_vars(wiz: dict, mode_id: str | None) -> dict:
    """Variabili di sostituzione della modalita' scelta (per gli args)."""
    for m in wiz.get("modes") or []:
        if m.get("id") == mode_id:
            return dict(m.get("vars") or {})
    return {}


def default_options(wiz: dict) -> list[str]:
    """Id delle opzioni spuntate di default."""
    return [o["id"] for o in (wiz.get("options") or []) if o.get("default")]


def stealth_default(wiz: dict) -> bool:
    """Se l'interruttore Stealth parte ON per questo wizard."""
    return bool(wiz.get("stealth_default"))


def stealth_applicable(wiz: dict) -> bool:
    """True se lo stealth ha senso: almeno uno step e' instradabile via Tor
    (anon='tor', il default). Falso per wizard tutti locali (es. forensics),
    dove l'interruttore Stealth non va mostrato."""
    for s in wiz.get("steps", []):
        if (s.get("stealth") or {}).get("anon", "tor") == "tor":
            return True
    return False


def step_active(step: dict, mode_id: str | None, options: set[str],
                stealth: bool | None = None) -> bool:
    """True se lo step va eseguito con questa combinazione. Se `stealth` e'
    specificato, considera anche i gate stealth dello step: `only` ('on'/'off')
    e `skip` (saltato quando stealth e' ON)."""
    smodes = step.get("modes")
    if smodes and mode_id not in smodes:
        return False
    needs = step.get("needs")
    if needs and not set(needs).issubset(options):
        return False
    if stealth is not None:
        st = step.get("stealth") or {}
        only = st.get("only")
        if only == "on" and not stealth:
            return False
        if only == "off" and stealth:
            return False
        if stealth and st.get("skip"):
            return False
    return True


def count_active_steps(wiz: dict, mode_id: str | None, options,
                       stealth: bool | None = None) -> int:
    opts = set(options or [])
    return sum(1 for s in wiz.get("steps", [])
               if step_active(s, mode_id, opts, stealth))


# ------------------------------------------------- salvataggio personalizzati
def save_custom(wid: str, wiz: dict) -> bool:
    """Salva/aggiorna un wizard personale in ~/.config/nxs/wizards/<wid>.json.
    `wid` deve essere uno slug semplice (validato dal chiamante)."""
    try:
        USER_DIR.mkdir(parents=True, exist_ok=True)
        data = {k: v for k, v in wiz.items() if k not in ("id", "custom")}
        (USER_DIR / f"{wid}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2))
        return True
    except OSError:
        return False


def delete_custom(wid: str) -> bool:
    """Elimina un wizard personale. Ritorna False se non e' personale/non esiste."""
    fp = USER_DIR / f"{wid}.json"
    try:
        if fp.exists():
            fp.unlink()
            return True
    except OSError:
        pass
    return False
