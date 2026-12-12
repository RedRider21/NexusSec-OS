@echo off
rem SPDX-License-Identifier: AGPL-3.0-or-later
rem Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
rem Raccolta di primo intervento NexusSec: solo letture. Avviare con "Esegui come amministratore".
net session >nul 2>&1
if errorlevel 1 echo ATTENZIONE: senza "Esegui come amministratore" mancheranno i registri di sicurezza e alcune informazioni.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0raccogli.ps1"
pause
