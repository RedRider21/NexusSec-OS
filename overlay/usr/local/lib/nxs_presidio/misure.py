# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Presidio NIS2 - autovalutazione delle misure di base.

Quello che una scansione non puo' vedere (backup, MFA, formazione, piani) si
chiede con domande semplici. Ogni domanda e' legata alla sottocategoria del
Framework nazionale per la cybersecurity (struttura del NIST CSF 2.0) su cui
sono costruite le specifiche di base ACN (determinazione n. 379907/2025, che ha
sostituito la n. 164179/2025). I codici servono a ritrovare il requisito nel
testo ufficiale: lo strumento NON sostituisce la lettura delle specifiche.

Testi: chiavi i18n pr.q.<id>.t (domanda) e pr.q.<id>.r (come rimediare).
"""
from __future__ import annotations

# id, sottocategoria, peso: "alto" -> un "no" e' urgente
DOMANDE = [
    ("gv_ruoli",     "GV.RR-02", "medio"),
    ("gv_organi",    "GV.RR-01", "medio"),
    ("gv_politiche", "GV.PO-01", "medio"),
    ("gv_fornitori", "GV.SC-05", "medio"),
    ("id_inventario", "ID.AM-01", "medio"),
    ("id_rischi",    "ID.RA-05", "medio"),
    ("pr_mfa",       "PR.AA-03", "alto"),
    ("pr_privilegi", "PR.AA-05", "medio"),
    ("pr_formazione", "PR.AT-01", "medio"),
    ("pr_cifratura", "PR.DS-01", "medio"),
    ("pr_backup",    "PR.DS-11", "alto"),
    ("pr_aggiornamenti", "PR.PS-02", "alto"),
    ("pr_log",       "PR.PS-04", "medio"),
    ("de_monitoraggio", "DE.CM-01", "medio"),
    ("de_endpoint",  "DE.CM-09", "medio"),
    ("rs_piano",     "RS.MA-01", "alto"),
    ("rc_ripristino", "RC.RP-01", "medio"),
]

RISPOSTE = ("si", "parte", "no", "nonso")

FUNZIONI = {"GV": "governo", "ID": "identificare", "PR": "proteggere",
            "DE": "rilevare", "RS": "rispondere", "RC": "recuperare"}


def funzione(codice):
    return FUNZIONI.get(codice.split(".")[0], "")


def esiti(risposte):
    """Dalle risposte agli esiti (stesso formato dei controlli di rete)."""
    out = []
    for qid, cod, peso in DOMANDE:
        r = risposte.get(qid)
        if r is None:
            continue
        if r == "si":
            liv = "ok"
        elif r == "no" and peso == "alto":
            liv = "urgente"
        else:
            liv = "migliorare"
        out.append({"k": "q." + qid, "livello": liv, "misura": cod, "risposta": r, "dove": []})
    return out


def completezza(risposte):
    return sum(1 for q, _c, _p in DOMANDE if q in risposte), len(DOMANDE)
