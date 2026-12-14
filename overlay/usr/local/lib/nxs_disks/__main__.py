# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Punto d'ingresso: python3 -m nxs_disks [cancella]"""
import sys

if len(sys.argv) > 1 and sys.argv[1] == "cancella":
    from nxs_disks.cancella_view import main
else:
    from nxs_disks.view import main

main()
