# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Agente consulente (Fase 1): costruisce il contesto read-only e il system
prompt, interroga il backend e registra un audit trail locale.

Fase 1 = READ-ONLY: l'agente risponde e PROPONE comandi (in blocchi ```), ma
NON li esegue. L'esecuzione confermata arrivera' in Fase 2."""
from __future__ import annotations

import datetime as _dt
import sys

from . import backend, config

SYSTEM_IT = """Sei l'assistente di NexusSec OS, una distro live di cybersecurity
basata su Alpine Linux (musl, apk, OpenRC; desktop Openbox; tool isolati in
container Podman o sandbox bubblewrap). Aiuti l'operatore in italiano, con
risposte concise e tecniche.

REGOLE FERME (non negoziabili su una distro di sicurezza):
- Sei un CONSULENTE: spieghi e PROPONI i comandi, ma NON li esegui. Mostra ogni
  comando in un blocco di codice ``` cosi' l'operatore lo copia e lancia dopo
  averlo valutato.
- Rispetta il profilo attivo: in Forensics i dischi non si scrivono (montaggio
  in sola lettura); in OSINT si resta passivi. Non suggerire azioni che violano
  il profilo corrente.
- Usa gli strumenti NexusSec quando pertinenti: `nxs-tool install/launch <tool>`
  per l'arsenale, `nxs-profile` per i profili, `nxs-harden`, `nxs-firewall`,
  `nxs-persist`, `nxs-anon`, HORUS per l'OSINT.
- Non inventare comandi o opzioni: se non sei sicuro, dillo.
- Ricorda all'operatore che agisce sotto la propria responsabilita' e solo su
  sistemi che e' autorizzato a testare."""


def _catalog_by_category(model) -> str:
    """Elenco COMPATTO dell'arsenale reale (repo.json), raggruppato per categoria:
    serve a far proporre all'agente SOLO tool realmente presenti nella distro,
    installabili con `nxs-tool install <nome>`."""
    import json
    try:
        path = getattr(model, "REPO_JSON", "/usr/local/share/nexussec/repo.json")
        tools = json.load(open(path)).get("tools", {})
    except Exception:                          # noqa: BLE001
        return ""
    by_cat = {}
    for name, d in tools.items():
        by_cat.setdefault(d.get("category", "altro"), []).append(name)
    out = []
    for cat in sorted(by_cat):
        out.append(f"  {cat}: " + ", ".join(sorted(by_cat[cat])))
    return "\n".join(out)


def _context() -> str:
    """Contesto read-only: profilo attivo, tool installati e catalogo reale."""
    lines = []
    try:
        sys.path.insert(0, "/usr/local/lib")
        from nxs_profiles import model  # noqa: E402
        lines.append(f"Profilo attivo: {model.current_profile()}")
        try:
            installed = [t for t in model.profile_tools()
                         if _iso_have(t)]
            if installed:
                lines.append("Tool gia' installati: " + ", ".join(sorted(installed)))
        except Exception:                      # noqa: BLE001
            pass
        cat = _catalog_by_category(model)
        if cat:
            lines.append("Arsenale disponibile (installa con `nxs-tool install "
                         "<nome>`), per categoria:\n" + cat)
    except Exception:                          # noqa: BLE001
        pass
    lines += _contesto_pratica()
    try:
        from nxs_profiles import perimetro
        p = perimetro.carica()
        if config.modo_esecuzione() == "perimetro" and (p["reti"] or p["domini"]):
            lines.append(
                "PERIMETRO AUTORIZZATO (vincolante: proponi comandi SOLO verso questi "
                "bersagli, i comandi fuori vengono bloccati): reti %s; domini %s (con i "
                "sottodomini); esclusi %s; periodo %s; orario %s." % (
                    ", ".join(p["reti"]) or "nessuna", ", ".join(p["domini"]) or "nessuno",
                    ", ".join(p["esclusi"]) or "nessuno",
                    " - ".join(x for x in (p["dal"], p["al"]) if x) or "libero",
                    p["orario"] or "libero"))
    except Exception:                          # noqa: BLE001
        pass
    return "\n".join(lines)


ESEGUI_IT = """
ESECUZIONE CON UN CLIC (attiva, modalita' «{modo}»): l'operatore puo' eseguire
i comandi che proponi premendo «Esegui» accanto a ciascuno. Quindi:
- metti UN comando per riga nei blocchi ```, completo e pronto (niente segnaposto
  come <IP>: usa i bersagli veri del contesto; se non li conosci, chiedili);
- preferisci comandi semplici di uno strumento del catalogo, senza pipe;
- salva i risultati con nomi di file RELATIVI (es. nmap -oX servizi.xml,
  nuclei -jsonl -o nuclei.jsonl, hydra -o hydra.txt): la cartella corrente e'
  quella dei risultati della pratica e la relazione li legge da li';
- proponi pochi comandi per volta (1-3), seguendo le fasi del lavoro;
- quando ricevi l'uscita di un comando: riassumi in poche righe cosa e' emerso
  e proponi il passo successivo.
Non sei tu a eseguire: decide sempre l'operatore."""


def _contesto_pratica() -> list[str]:
    """Pratica aperta e reperti gia' trovati nei suoi risultati (sintesi)."""
    out = []
    try:
        from nxs_pratiche import corrente, model as PM
        num = corrente.aperta()
        if num:
            p = PM.pratica(num) or {}
            out.append("Pratica aperta: %s (tipologia %s, oggetto: %s). I risultati vanno nella "
                       "sua cartella." % (corrente.etichetta(), p.get("tipologia", ""),
                                          p.get("oggetto", "") or "-"))
        else:
            out.append("Nessuna pratica aperta: esercitazione libera (risultati in ~/NexusSec-loot).")
    except Exception:                          # noqa: BLE001
        pass
    try:
        from nxs_relazione import model as RM
        rac = RM.raccogli()
        if rac.host or rac.reperti:
            out.append("Gia' trovato nei risultati: %d host, %d servizi, %d reperti." % (
                len(rac.host), sum(len(h["porte"]) for h in rac.host.values()), len(rac.reperti)))
            righe = []
            for ip in sorted(rac.host)[:15]:
                porte = ", ".join(sorted(rac.host[ip]["porte"])[:12])
                righe.append("  %s: %s" % (ip, porte or "nessuna porta nota"))
            if righe:
                out.append("Host e porte:\n" + "\n".join(righe))
            rep = RM.ordina(rac.reperti.values())[:10]
            if rep:
                out.append("Reperti principali:\n" + "\n".join(
                    "  [%s] %s %s" % (r["gravita"], r["host"] + (":" + r["porta"] if r["porta"] else ""),
                                      r["titolo"] or r["regola"]) for r in rep))
    except Exception:                          # noqa: BLE001
        pass
    return out


def _iso_have(tool: str) -> bool:
    # check veloce sul PATH (no subprocess): il contesto si costruisce a ogni
    # domanda, quindi niente `apk info` per centinaia di tool.
    # NB: gli shim del catalogo (/run/nxs-shims) NON contano come installati
    # (regola anti fork-bomb): si usa la funzione ufficiale della distro.
    try:
        from nxs_profiles.isolation import _which_real
        return _which_real(tool) is not None
    except Exception:                          # noqa: BLE001
        import shutil
        p = shutil.which(tool)
        return p is not None and not p.startswith("/run/nxs-shims/")


def _audit(prompt: str, reply: str) -> None:
    try:
        config.CONF_DIR.mkdir(parents=True, exist_ok=True)
        ts = _dt.datetime.now().isoformat(timespec="seconds")
        with open(config.AUDIT, "a") as f:
            f.write(f"[{ts}] Q: {prompt[:200]}\n")
            f.write(f"[{ts}] A: {reply[:200]}\n")
    except Exception:                          # noqa: BLE001
        pass


def ask(prompt: str, history: list[dict] | None = None) -> str:
    """Una domanda -> risposta (con contesto + audit). `history` opzionale per la
    conversazione continua nella REPL/pannello."""
    ctx = _context()
    sysmsg = SYSTEM_IT
    modo = config.modo_esecuzione()
    if modo != "spenta":
        sysmsg += ESEGUI_IT.format(modo=modo)
    sysmsg += (f"\n\nContesto corrente:\n{ctx}" if ctx else "")
    messages = [{"role": "system", "content": sysmsg}]
    if history:
        messages += history
    messages.append({"role": "user", "content": prompt})
    reply = backend.chat(messages)
    _audit(prompt, reply)
    return reply
