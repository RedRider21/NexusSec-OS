# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Relazione di pentest automatica e mappa dell'incarico.

model.py  legge i risultati degli strumenti (nmap, masscan, naabu, nuclei,
          httpx, nikto, sslscan, wpscan, hydra) in ~/NexusSec-loot e li unisce
          in reperti, inventario degli host e credenziali trovate
report.py relazione HTML autonoma (sintesi, piano di rimedio, reperti con
          prove e impronte, inventario, attivita' dal registro)
mappa.py  grafo dell'incarico (host, servizi, reperti, credenziali)
view.py   finestra GTK3 (revisione dei reperti, relazione, mappa)
"""
