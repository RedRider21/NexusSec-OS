# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
#
# Raccolta di primo intervento per Windows (PowerShell 5.1 o successivo).
# SOLO LETTURE: non installa nulla, non cambia impostazioni, non ferma nulla.
# Scrive tutto in risultati\<COMPUTER>-<data UTC> accanto a questo script,
# con il manifesto delle impronte SHA-256. Poi la cartella si importa in
# NexusSec: Casi forensi -> Primo intervento.
# Il file e' tutto ASCII di proposito (PowerShell 5.1 legge gli script senza
# BOM come ANSI).

$ErrorActionPreference = 'Continue'
$inizio = (Get-Date).ToUniversalTime()
$fmt = 'yyyy-MM-ddTHH:mm:ssZ'
$giorni = 14

function U($d) {
  if ($null -eq $d -or "$d" -eq '') { return '' }
  try { return ([datetime]$d).ToUniversalTime().ToString($fmt) } catch { return '' }
}

$nome = $env:COMPUTERNAME + '-' + $inizio.ToString('yyyyMMdd-HHmmss')
$out = Join-Path (Join-Path $PSScriptRoot 'risultati') $nome
New-Item -ItemType Directory -Force -Path $out | Out-Null
$errori = New-Object System.Collections.ArrayList

function Passo($titolo, [scriptblock]$blocco) {
  Write-Host ('* ' + $titolo)
  try { & $blocco } catch { [void]$errori.Add($titolo + ': ' + $_.Exception.Message) }
}
function Csv($righe, $file) {
  @($righe) | Export-Csv -Path (Join-Path $out $file) -NoTypeInformation -Encoding UTF8
}

Passo 'sistema' {
  $os = Get-CimInstance Win32_OperatingSystem
  $cs = Get-CimInstance Win32_ComputerSystem
  $id = [Security.Principal.WindowsIdentity]::GetCurrent()
  $adm = ([Security.Principal.WindowsPrincipal]$id).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
  Csv ([pscustomobject]@{
    computer = $env:COMPUTERNAME; dominio = $cs.Domain; utente = $id.Name
    sistema = $os.Caption; versione = $os.Version; avvio = (U $os.LastBootUpTime)
    ora_utc = (U (Get-Date)); fuso = [string](Get-TimeZone).Id; amministratore = $adm
    tipo = 'windows' }) 'sistema.csv'
}

Passo 'processi' {
  Csv (Get-CimInstance Win32_Process | ForEach-Object {
    [pscustomobject]@{ pid = $_.ProcessId; ppid = $_.ParentProcessId; nome = $_.Name
      percorso = $_.ExecutablePath; comando = $_.CommandLine; avvio = (U $_.CreationDate) } }) 'processi.csv'
}

Passo 'eseguibili' {
  $p = Get-CimInstance Win32_Process | Where-Object { $_.ExecutablePath } |
       Select-Object -ExpandProperty ExecutablePath -Unique
  Csv ($p | ForEach-Object {
    $h = Get-FileHash -Algorithm SHA256 -LiteralPath $_ -ErrorAction SilentlyContinue
    $f = Get-AuthenticodeSignature -LiteralPath $_ -ErrorAction SilentlyContinue
    $chi = ''
    if ($f -and $f.SignerCertificate) { $chi = $f.SignerCertificate.Subject }
    [pscustomobject]@{ percorso = $_; sha256 = $(if ($h) { $h.Hash.ToLower() } else { '' })
      firma = $(if ($f) { [string]$f.Status } else { '' }); firmatario = $chi } }) 'eseguibili.csv'
}

Passo 'servizi' {
  Csv (Get-CimInstance Win32_Service | ForEach-Object {
    [pscustomobject]@{ nome = $_.Name; descrizione = $_.DisplayName; stato = $_.State
      avvio = $_.StartMode; comando = $_.PathName } }) 'servizi.csv'
}

Passo 'connessioni' {
  $proc = @{}
  Get-Process | ForEach-Object { $proc[[int]$_.Id] = $_.ProcessName }
  $c = @(Get-NetTCPConnection -ErrorAction SilentlyContinue | ForEach-Object {
    [pscustomobject]@{ proto = 'TCP'; locale = $_.LocalAddress; porta_locale = $_.LocalPort
      remoto = $_.RemoteAddress; porta_remota = $_.RemotePort; stato = [string]$_.State
      pid = $_.OwningProcess; processo = $proc[[int]$_.OwningProcess]; inizio = (U $_.CreationTime) } })
  $c += @(Get-NetUDPEndpoint -ErrorAction SilentlyContinue | ForEach-Object {
    [pscustomobject]@{ proto = 'UDP'; locale = $_.LocalAddress; porta_locale = $_.LocalPort
      remoto = ''; porta_remota = ''; stato = 'Listen'
      pid = $_.OwningProcess; processo = $proc[[int]$_.OwningProcess]; inizio = (U $_.CreationTime) } })
  Csv $c 'connessioni.csv'
  cmd /c 'netstat -ano' | Out-File -Encoding UTF8 (Join-Path $out 'netstat.txt')
}

Passo 'dns' {
  Csv (Get-DnsClientCache -ErrorAction SilentlyContinue | ForEach-Object {
    [pscustomobject]@{ nome = $_.Entry; dato = $_.Data; tipo = [string]$_.Type } }) 'dns.csv'
}

Passo 'utenti' {
  $adm = @()
  try { $adm = @(Get-LocalGroupMember -SID 'S-1-5-32-544' -ErrorAction Stop | ForEach-Object { [string]$_.SID }) }
  catch { [void]$errori.Add('amministratori: ' + $_.Exception.Message) }
  Csv (Get-LocalUser | ForEach-Object {
    [pscustomobject]@{ nome = $_.Name; attivo = $_.Enabled; ultimo_accesso = (U $_.LastLogon)
      password_cambiata = (U $_.PasswordLastSet); amministratore = ($adm -contains [string]$_.SID)
      sid = [string]$_.SID } }) 'utenti.csv'
  cmd /c 'query user 2>nul' | Out-File -Encoding UTF8 (Join-Path $out 'sessioni.txt')
}

Passo 'attivita' {
  Csv (Get-ScheduledTask | ForEach-Object {
    $t = $_
    $i = $null
    try { $i = $t | Get-ScheduledTaskInfo -ErrorAction Stop } catch { }
    $az = ($t.Actions | ForEach-Object { ((@($_.Execute, $_.Arguments) -join ' ')).Trim() }) -join ' ; '
    [pscustomobject]@{ nome = $t.TaskName; cartella = $t.TaskPath; stato = [string]$t.State
      comando = $az; autore = $t.Author; creata = (U $t.Date)
      ultima = $(if ($i) { U $i.LastRunTime } else { '' }) } }) 'attivita.csv'
}

Passo 'avvio' {
  $r = New-Object System.Collections.ArrayList
  $rel = @('SOFTWARE\Microsoft\Windows\CurrentVersion\Run', 'SOFTWARE\Microsoft\Windows\CurrentVersion\RunOnce',
           'SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Run')
  $radici = @('HKLM:') + @(Get-ChildItem 'Registry::HKEY_USERS' -ErrorAction SilentlyContinue |
            Where-Object { $_.PSChildName -notlike '*_Classes' } | ForEach-Object { 'Registry::HKEY_USERS\' + $_.PSChildName })
  foreach ($rad in $radici) {
    foreach ($k in $rel) {
      $p = Get-ItemProperty -Path ($rad + '\' + $k) -ErrorAction SilentlyContinue
      if ($p) {
        $p.PSObject.Properties | Where-Object { $_.Name -notlike 'PS*' } | ForEach-Object {
          [void]$r.Add([pscustomobject]@{ dove = ($rad + '\' + $k); nome = $_.Name; comando = [string]$_.Value; data = '' }) }
      }
    }
  }
  $w = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion\Winlogon' -ErrorAction SilentlyContinue
  if ($w) {
    foreach ($n in @('Shell', 'Userinit')) {
      [void]$r.Add([pscustomobject]@{ dove = 'HKLM\Winlogon'; nome = $n; comando = [string]$w.$n; data = '' }) }
  }
  $cart = @(Join-Path $env:ProgramData 'Microsoft\Windows\Start Menu\Programs\Startup')
  $cart += @(Get-ChildItem 'C:\Users' -Directory -ErrorAction SilentlyContinue | ForEach-Object {
    Join-Path $_.FullName 'AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Startup' })
  foreach ($c in $cart) {
    Get-ChildItem -LiteralPath $c -File -ErrorAction SilentlyContinue | ForEach-Object {
      [void]$r.Add([pscustomobject]@{ dove = $c; nome = $_.Name; comando = $_.FullName; data = (U $_.CreationTime) }) }
  }
  Get-CimInstance -Namespace 'root\subscription' -ClassName CommandLineEventConsumer -ErrorAction SilentlyContinue |
    ForEach-Object { [void]$r.Add([pscustomobject]@{ dove = 'WMI'; nome = $_.Name; comando = $_.CommandLineTemplate; data = '' }) }
  Get-CimInstance -Namespace 'root\subscription' -ClassName ActiveScriptEventConsumer -ErrorAction SilentlyContinue |
    ForEach-Object { [void]$r.Add([pscustomobject]@{ dove = 'WMI'; nome = $_.Name; comando = 'script ' + $_.ScriptingEngine; data = '' }) }
  Csv $r 'avvio.csv'
}

Passo 'eventi' {
  $da = (Get-Date).AddDays(-$giorni)
  $campi = @('TargetUserName', 'SubjectUserName', 'TargetDomainName', 'LogonType', 'IpAddress', 'WorkstationName',
             'MemberName', 'MemberSid', 'TargetSid', 'TaskName', 'ServiceName', 'ImagePath', 'ProcessName', 'Image',
             'CommandLine', 'ParentImage', 'DestinationIp', 'DestinationPort', 'DestinationHostname',
             'TargetFilename', 'TargetObject', 'QueryName', 'ThreatName', 'Path', 'ScriptBlockText')
  $filtri = @(
    @{ LogName = 'Security'; Id = 4624, 4625, 4648, 4672, 4720, 4722, 4724, 4728, 4732, 4738, 4698, 4702, 1102; StartTime = $da },
    @{ LogName = 'System'; Id = 7045, 104, 6005, 6006; StartTime = $da },
    @{ LogName = 'Microsoft-Windows-PowerShell/Operational'; Id = 4104; StartTime = $da },
    @{ LogName = 'Microsoft-Windows-Windows Defender/Operational'; Id = 1116, 1117, 5001; StartTime = $da },
    @{ LogName = 'Microsoft-Windows-Sysmon/Operational'; Id = 1, 3, 11, 22; StartTime = $da })
  $r = foreach ($f in $filtri) {
    Get-WinEvent -FilterHashtable $f -MaxEvents 20000 -ErrorAction SilentlyContinue | ForEach-Object {
      $d = @()
      try {
        $x = [xml]$_.ToXml()
        foreach ($e in @($x.Event.EventData.Data)) {
          if ($e -and $campi -contains $e.Name) {
            $v = [string]$e.'#text'
            if ($v.Length -gt 300) { $v = $v.Substring(0, 300) }
            $d += ($e.Name + '=' + ($v -replace '[\r\n\t;]+', ' '))
          }
        }
      } catch { }
      [pscustomobject]@{ quando = (U $_.TimeCreated); registro = $_.LogName; id = $_.Id
        fonte = $_.ProviderName; dati = ($d -join ';') }
    }
  }
  Csv $r 'eventi.csv'
}

Passo 'browser' {
  $dest = Join-Path $out 'browser'
  New-Item -ItemType Directory -Force -Path $dest | Out-Null
  $mod = @(@('Chrome', 'AppData\Local\Google\Chrome\User Data', 'History'),
           @('Edge', 'AppData\Local\Microsoft\Edge\User Data', 'History'),
           @('Brave', 'AppData\Local\BraveSoftware\Brave-Browser\User Data', 'History'),
           @('Firefox', 'AppData\Roaming\Mozilla\Firefox\Profiles', 'places.sqlite'))
  Get-ChildItem 'C:\Users' -Directory -ErrorAction SilentlyContinue | ForEach-Object {
    $u = $_
    foreach ($m in $mod) {
      Get-ChildItem -LiteralPath (Join-Path $u.FullName $m[1]) -Directory -ErrorAction SilentlyContinue | ForEach-Object {
        $f = Join-Path $_.FullName $m[2]
        if (Test-Path -LiteralPath $f) {
          $n = ('{0}_{1}_{2}_{3}' -f $u.Name, $m[0], $_.Name, $m[2]) -replace '[^A-Za-z0-9._-]', '_'
          try { Copy-Item -LiteralPath $f -Destination (Join-Path $dest $n) -ErrorAction Stop }
          catch { [void]$errori.Add('browser ' + $f + ': ' + $_.Exception.Message) }
          if (Test-Path -LiteralPath ($f + '-wal')) {
            Copy-Item -LiteralPath ($f + '-wal') -Destination (Join-Path $dest ($n + '-wal')) -ErrorAction SilentlyContinue }
        }
      }
    }
  }
}

$fine = (Get-Date).ToUniversalTime()
@($errori) | Out-File -Encoding UTF8 (Join-Path $out 'errori.txt')
$hs = ''
try { $hs = (Get-FileHash -Algorithm SHA256 -LiteralPath $PSCommandPath).Hash.ToLower() } catch { }
Csv ([pscustomobject]@{ computer = $env:COMPUTERNAME; tipo = 'windows'; inizio = $inizio.ToString($fmt)
  fine = $fine.ToString($fmt); script_sha256 = $hs; giorni = $giorni }) 'raccolta.csv'
Get-ChildItem -LiteralPath $out -Recurse -File | Where-Object { $_.Name -ne 'manifesto.csv' } | ForEach-Object {
  [pscustomobject]@{ file = $_.FullName.Substring($out.Length + 1).Replace('\', '/'); byte = $_.Length
    sha256 = (Get-FileHash -Algorithm SHA256 -LiteralPath $_.FullName).Hash.ToLower() } } |
  Export-Csv -Path (Join-Path $out 'manifesto.csv') -NoTypeInformation -Encoding UTF8
Write-Host ''
Write-Host ('Raccolta completata: ' + $out)
Write-Host 'Ora la chiavetta si puo togliere e la cartella si importa in NexusSec (Casi forensi, Primo intervento).'
