#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""collaudo-iso.py - collaudo AUTOMATICO di una ISO NexusSec in QEMU, prima di
ogni release. Nessun download: usa solo qemu, OVMF/AAVMF e socat del PC.

Perche' (2026-11-21): quasi tutti i difetti trovati quel giorno (doas rotto dai
permessi, blkid di busybox, persistenza impossibile sulla chiavetta, GRUB ARM
fermo al prompt) erano INVISIBILI senza avviare davvero la ISO.

Prove (ognuna con esito OK/KO):
  bios        avvio x86_64 in BIOS fino al desktop (terminale funzionante)
  uefi        avvio x86_64 in UEFI (OVMF) fino al desktop
  doas        doas funziona (comandi da amministratore)
  persist     da chiavetta USB virtuale: crea la persistenza dopo la distro,
              scrive un file, RIAVVIA, la ritrova montata e il file c'e'
  estranea    una seconda chiavetta con NXSDATA in chiaro viene IGNORATA
  anon        modalita' anonima: connessioni aperte prima tagliate, uscita
              Tor, DNS, IPv6, kill-switch, nuova identita', spegnimento
  ab          aggiornamento A/B: installa, aggiorna dalla chiavetta (slot B,
              dm-verity attivo, conferma), poi un aggiornamento ROVINATO di
              proposito: dopo 3 avvii falliti GRUB torna da solo allo slot sano
  bridges     bridge Tor integrati SENZA rete: lyrebird presente nella ISO,
              torrc valido per obfs4/snowflake/meek, Tor avvia il trasporto
  arm         (solo con --arm) avvio aarch64 in UEFI (AAVMF), lento: ~15 min

Come legge i risultati: la live, dal suo terminale, scrive le righe di esito
su un piccolo disco virtuale "risultati" (/dev/disk con etichetta NXSTEST);
lo script lo rilegge dal PC. Niente interpretazione di schermate.
Le schermate restano comunque salvate per controllo a vista.

Uso:
  build-alpine/collaudo-iso.py out/alpine-nexussec-AAMMGG-x86_64.iso [--arm ISO_ARM]
                                [--solo bios,uefi,...] [--dir CARTELLA]
Esce 0 se tutte le prove sono OK.
"""
import argparse
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import itertools
import threading
import time

# La live ha la tastiera ITALIANA, QEMU invia scancode US: mappatura dei
# caratteri che servono (verificata a mano il 2026-11-21).
_TASTI = {" ": "spc", "/": "shift-7", "-": "slash", ".": "dot", ";": "shift-comma",
          "_": "shift-slash", "|": "shift-grave_accent", ">": "shift-less",
          "=": "shift-0", "$": "shift-4", "&": "shift-6", ",": "comma",
          ":": "shift-dot", "'": "minus", "(": "shift-8", ")": "shift-9",
          "?": "shift-minus", "<": "less",
          # tastiera italiana (2026-11-29): servono alle prove ab/bridges
          '"': "shift-2", "*": "shift-bracket_right", "+": "bracket_right",
          "!": "shift-1", "[": "ralt-bracket_left", "]": "ralt-bracket_right",
          "{": "ralt-shift-bracket_left", "}": "ralt-shift-bracket_right",
          "\n": "ret"}

OVMF_CODE = "/usr/share/OVMF/OVMF_CODE_4M.fd"
OVMF_VARS = "/usr/share/OVMF/OVMF_VARS_4M.fd"
AAVMF_CODE = "/usr/share/AAVMF/AAVMF_CODE.fd"
AAVMF_VARS = "/usr/share/AAVMF/AAVMF_VARS.fd"

ATTESA_BOOT = 150      # secondi fino al desktop (x86, KVM)
ATTESA_ARM = 600       # aarch64 emulata
# 2026-12-05 collaudo VELOCE: le ATTESA_* sono solo il TETTO. Si aspetta a
# segnale: desktop = barra in basso visibile + schermo fermo (attendi_desktop),
# esiti = marcatore FINE-ESITO-n letto dal disco NXSTEST (VM.esito).
_MARCA = itertools.count(1)


class VM:
    """Una macchina QEMU pilotata dal monitor (socket UNIX corto)."""

    def __init__(self, nome, argv, cartella):
        self.nome = nome
        self.dir = cartella
        self.mon = "/run/user/%d/nxsck-%s.mon" % (os.getuid(), nome)
        if not os.path.isdir(os.path.dirname(self.mon)):
            self.mon = "/tmp/nxsck-%s-%d.mon" % (nome, os.getpid())
        if os.path.exists(self.mon):
            os.remove(self.mon)
        self.p = subprocess.Popen(argv + ["-display", "none", "-monitor",
                                          "unix:%s,server,nowait" % self.mon],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def cmd(self, c):
        for _ in range(30):
            try:
                s = socket.socket(socket.AF_UNIX)
                s.connect(self.mon)
                break
            except OSError:
                time.sleep(1)
        else:
            return
        time.sleep(0.2)
        try:
            s.recv(4096)
        except OSError:
            pass
        s.send((c + "\n").encode())
        time.sleep(0.3)
        s.close()

    def scrivi(self, testo, pausa=0.06):
        s = socket.socket(socket.AF_UNIX)
        s.connect(self.mon)
        time.sleep(0.2)
        s.recv(4096)
        for ch in testo:
            k = _TASTI.get(ch) or (("shift-" + ch.lower()) if ch.isupper() else ch)
            s.send(("sendkey %s\n" % k).encode())
            time.sleep(pausa)
        time.sleep(0.5)
        s.close()

    def schermata(self, etichetta):
        self.cmd("screendump %s" % os.path.join(self.dir, "%s-%s.ppm" % (self.nome, etichetta)))

    def _foto(self):
        """Schermata attuale come immagine PIL ridotta (None se non riesce)."""
        p = os.path.join(self.dir, ".foto-%s.ppm" % self.nome)
        try:
            os.remove(p)
        except OSError:
            pass
        self.cmd("screendump %s" % p)
        for _ in range(10):
            if os.path.exists(p) and os.path.getsize(p) > 1000:
                break
            time.sleep(0.3)
        try:
            from PIL import Image
            time.sleep(0.3)
            return Image.open(p).convert("RGB")
        except Exception:                  # noqa: BLE001
            return None

    def attendi_desktop(self, massimo=None, minimo=15):
        """Aspetta il desktop: barra in basso (icone nel colore d'accento) e
        schermo FERMO (escluse le ultime righe: orologio e grafici della barra
        cambiano sempre) per due controlli di fila. La splash animata e il
        testo d'avvio che scorre non sono mai fermi. Tetto: massimo."""
        massimo = massimo or ATTESA_BOOT
        t0 = time.time()
        time.sleep(minimo)
        prec, fermi = None, 0
        while time.time() - t0 < massimo:
            im = self._foto()
            if im is not None and _barra_visibile(im):
                if prec is not None and _quasi_uguali(prec, im):
                    fermi += 1
                else:
                    fermi = 0
                prec = im
                if fermi >= 2:
                    time.sleep(3)
                    print("  [%s] desktop dopo %.0f s" % (self.nome, time.time() - t0))
                    return True
            else:
                prec, fermi = None, 0
            time.sleep(3)
        print("  [%s] desktop: tetto di %d s raggiunto" % (self.nome, massimo))
        return False

    def attendi_fermo(self, minimo, massimo, volte=4):
        """Aspetta che lo schermo (testo) resti fermo: es. richiesta della
        passphrase. Tetto: massimo."""
        t0 = time.time()
        time.sleep(minimo)
        prec, fermi = None, 0
        while time.time() - t0 < massimo:
            im = self._foto()
            if im is not None and prec is not None and _quasi_uguali(prec, im, basso=0):
                fermi += 1
                if fermi >= volte:
                    return True
            else:
                fermi = 0
            prec = im
            time.sleep(3)
        return False

    def esito(self, righe, img, massimo, pausa=0.06):
        """Scrive il comando degli esiti con un marcatore finale e aspetta che
        il marcatore compaia sul disco dei risultati (tetto: massimo)."""
        m = "FINE-ESITO-%d" % next(_MARCA)
        self.scrivi(_cmd_esito(righe.rstrip().rstrip(";") + "; echo " + m), pausa=pausa)
        t0 = time.time()
        while time.time() - t0 < massimo:
            time.sleep(3)
            if m in _leggi_risultati(img):
                time.sleep(1)
                return True
        print("  [%s] esito: tetto di %d s raggiunto" % (self.nome, massimo))
        return False

    def terminale(self, attesa=6):
        self.cmd("sendkey meta_l-t")
        time.sleep(attesa)

    def chiudi(self):
        self.cmd("quit")
        try:
            self.p.wait(timeout=20)
        except subprocess.TimeoutExpired:
            self.p.kill()


def _disco_risultati(cartella, nome):
    """Disco da 4 MB con filesystem ext2 etichettato NXSTEST (via mke2fs del PC)."""
    p = os.path.join(cartella, "risultati-%s.img" % nome)
    with open(p, "wb") as f:
        f.truncate(4 * 1024 * 1024)
    subprocess.run(["mke2fs", "-q", "-F", "-t", "ext2", "-L", "NXSTEST", p], check=True)
    return p


def _barra_visibile(im):
    """True se nelle ultime righe dello schermo c'e' la barra di NexusSec: pixel
    nel colore d'accento (ciano: blu e verde alti, rosso basso), non grigi."""
    w, h = im.size
    st = im.crop((0, h - max(8, h // 48), w, h)).resize((320, 8))
    n = sum(1 for r, g, b in st.getdata() if b > 150 and g > 120 and b - r > 70)
    return n > 12


def _quasi_uguali(a, b, basso=48):
    """Due schermate uguali a meno di poche differenze (escluse le ultime
    `basso` righe su 800: barra con orologio e grafici)."""
    if a is None or b is None or a.size != b.size:
        return False
    w, h = a.size
    taglio = h - int(h * basso / 800)
    pa = a.crop((0, 0, w, taglio)).resize((160, 100)).getdata()
    pb = b.crop((0, 0, w, taglio)).resize((160, 100)).getdata()
    diversi = sum(1 for x, y in zip(pa, pb) if abs(x[0] - y[0]) + abs(x[1] - y[1]) + abs(x[2] - y[2]) > 30)
    return diversi < 80


def _leggi_risultati(img):
    """Legge il file esito.txt dal disco risultati (debugfs, niente mount/root)."""
    r = subprocess.run(["debugfs", "-R", "cat /esito.txt", img],
                       capture_output=True, text=True)
    return r.stdout


# Comando che la live esegue per scrivere gli esiti sul disco NXSTEST. Tutto con
# caratteri della mappa _TASTI. `nxs-findlabel` trova il disco senza indovinare
# il nome (sdb/sdc...).
def _cmd_esito(righe_shell):
    return ("clear; D=$(nxs-findlabel NXSTEST); doas mkdir -p /mnt/t; "
            "doas mount -t ext2 $D /mnt/t; ( %s ) | doas tee /mnt/t/esito.txt; "
            "doas umount /mnt/t\n" % righe_shell)


# Misure (2026-11-22, confronto fast-boot): secondi dall'accensione all'avvio
# del pannello (= desktop pronto; campo 22 di /proc/PID/stat, in centesimi di
# secondo) e memoria (free -m) a desktop pronto.
# KERNEL (2026-12-09): versione che ha girato davvero (niente ^ [ ] { }: la
# tastiera virtuale e' italiana).
_CONTROLLI_BASE = ("echo DESKTOP-OK; echo KERNEL $(uname -r); "
                   "doas true && echo DOAS-OK || echo DOAS-KO; "
                   "nxs-persist status; P=$(pgrep -f nxs_cc.panel | head -1); "
                   "echo PANNELLO-CS $(cut -d' ' -f22 /proc/$P/stat); free -m; "
                   "grep -c nxs-ram /proc/mounts | sed 's/^/RAMCOPY /'")


def _qemu_x86(iso_o_disco, uefi, cartella, nome, dischi=(), usb_boot=False):
    a = ["qemu-system-x86_64", "-enable-kvm", "-m", "4096", "-smp", "2", "-vga", "std",
         "-nic", "user,model=virtio-net-pci", "-device", "qemu-xhci"]
    if uefi:
        vars_ = os.path.join(cartella, "%s.vars" % nome)
        shutil.copy(OVMF_VARS, vars_)
        a += ["-drive", "if=pflash,format=raw,readonly=on,file=%s" % OVMF_CODE,
              "-drive", "if=pflash,format=raw,file=%s" % vars_]
    if usb_boot:
        a += ["-drive", "if=none,id=boot,format=raw,file=%s" % iso_o_disco,
              "-device", "usb-storage,drive=boot,removable=on,bootindex=0"]
    else:
        a += ["-cdrom", iso_o_disco, "-boot", "d"]
    for i, d in enumerate(dischi):
        a += ["-drive", "if=none,id=d%d,format=raw,file=%s" % (i, d),
              "-device", "usb-storage,drive=d%d,removable=on" % i]
    return a


def prova_avvio(iso, uefi, cartella):
    nome = "uefi" if uefi else "bios"
    ris = _disco_risultati(cartella, nome)
    vm = VM(nome, _qemu_x86(iso, uefi, cartella, nome, dischi=[ris]), cartella)
    vm.attendi_desktop()
    vm.schermata("desktop")
    vm.terminale()
    vm.esito(_CONTROLLI_BASE, ris, 40)
    vm.schermata("esito")
    vm.chiudi()
    out = _leggi_risultati(ris)
    esiti = {nome: "DESKTOP-OK" in out, "doas": "DOAS-OK" in out}
    for riga in out.splitlines():
        if riga.startswith("PANNELLO-CS"):
            try:
                print("  [%s] desktop pronto dopo %.0f s dall'accensione"
                      % (nome, int(riga.split()[1]) / 100.0))
            except (IndexError, ValueError):
                pass
        if riga.startswith("KERNEL "):
            print("  [%s] kernel %s" % (nome, riga.split(None, 1)[1].strip()))
        if riga.startswith("Mem:"):
            c = riga.split()
            print("  [%s] RAM: totale %s MB, usata %s MB, disponibile %s MB"
                  % (nome, c[1], c[2], c[-1]))
    return esiti, out


def prova_persistenza(iso, cartella):
    """Chiavetta USB virtuale da 8 GB con la ISO + chiavetta estranea NXSDATA."""
    chiavetta = os.path.join(cartella, "chiavetta.img")
    shutil.copyfile(iso, chiavetta)
    with open(chiavetta, "r+b") as f:
        f.truncate(8 * 1024 ** 3)
    estranea = os.path.join(cartella, "estranea.img")
    with open(estranea, "wb") as f:
        f.truncate(256 * 1024 ** 2)
    subprocess.run(["mkfs.ext4", "-q", "-F", "-L", "NXSDATA", estranea], check=True)
    ris = _disco_risultati(cartella, "persist")
    argv = _qemu_x86(chiavetta, False, cartella, "persist", dischi=[estranea, ris],
                     usb_boot=True)
    vm = VM("persist", argv, cartella)
    vm.attendi_desktop()
    vm.terminale()
    # risposte: [1] spazio dopo la distro, 1G, conferma, niente LUKS
    vm.scrivi("clear; nxs-persist\n")
    time.sleep(7)
    vm.schermata("menu")
    for r in ("1\n", "1G\n", "\n", "n\n"):
        vm.scrivi(r)
        time.sleep(4 if r != "n\n" else 20)
    vm.schermata("creata")
    vm.scrivi("echo prova-collaudo > /var/nxs-data/loot/prova.txt; sync\n")
    time.sleep(3)
    vm.cmd("system_reset")
    vm.attendi_desktop()
    vm.terminale()
    vm.esito(
        "nxs-persist status; mountpoint -q /var/nxs-data && echo PERSIST-MONTATA; "
        "cat /var/nxs-data/loot/prova.txt; "
        "test -s /run/nxs/persist-ignored && echo ESTRANEA-IGNORATA; "
        "findmnt -rno SOURCE /var/nxs-data", ris, 40)
    vm.schermata("riavvio")
    vm.chiudi()
    out = _leggi_risultati(ris)
    esiti = {"persist": "PERSIST-MONTATA" in out and "prova-collaudo" in out,
             "estranea": "ESTRANEA-IGNORATA" in out}
    return esiti, out


def prova_installa(iso, cartella):
    """Installazione su disco (2026-11-22): la live installa con setup-disk -m sys
    su un disco virtuale da 8 GB, SENZA RETE (deve bastare la chiavetta), poi si
    controlla dalla live cosa c'e' sul disco e infine si riavvia DAL DISCO."""
    disco = os.path.join(cartella, "disco-install.img")
    with open(disco, "wb") as f:
        f.truncate(8 * 1024 ** 3)
    ris = _disco_risultati(cartella, "installa")
    argv = _qemu_x86(iso, False, cartella, "installa", dischi=[ris])
    argv = [x for x in argv if x not in ("-nic", "user,model=virtio-net-pci")]
    argv += ["-nic", "none", "-drive", "if=virtio,format=raw,file=%s" % disco]
    vm = VM("installa", argv, cartella)
    time.sleep(ATTESA_BOOT)
    vm.terminale()
    t0 = time.time()
    vm.scrivi("clear; doas sh -c 'ERASE_DISKS=/dev/vda setup-disk -m sys /dev/vda "
              ">/tmp/inst.log 2>&1 && echo INST-OK >>/tmp/inst.log "
              "|| echo INST-KO >>/tmp/inst.log'; echo FATTO\n")
    time.sleep(420)
    vm.schermata("dopo-install")
    vm.scrivi(_cmd_esito(
        "tail -12 /tmp/inst.log; lsblk -o NAME,SIZE,FSTYPE /dev/vda; "
        "doas mkdir -p /mnt/i; doas mount -t ext4 /dev/vda3 /mnt/i; "
        "doas test -f /mnt/i/usr/local/bin/nxs-install && echo NXS-PRESENTE "
        "|| echo NXS-ASSENTE; doas test -d /mnt/i/usr/local/lib/nxs_cc "
        "&& echo PANNELLO-PRESENTE || echo PANNELLO-ASSENTE; "
        "doas test -d /mnt/i/home/nexus && echo HOME-PRESENTE || echo HOME-ASSENTE; "
        "doas grep -c nexus /mnt/i/etc/passwd; doas du -sh /mnt/i; doas umount /mnt/i"))
    time.sleep(15)
    vm.chiudi()
    out1 = _leggi_risultati(ris)
    # riavvio dal disco installato (niente ISO)
    ris2 = _disco_risultati(cartella, "dal-disco")
    argv2 = ["qemu-system-x86_64", "-enable-kvm", "-m", "4096", "-smp", "2",
             "-vga", "std", "-nic", "none", "-device", "qemu-xhci",
             "-drive", "if=virtio,format=raw,file=%s" % disco, "-boot", "c",
             "-drive", "if=none,id=r,format=raw,file=%s" % ris2,
             "-device", "usb-storage,drive=r,removable=on"]
    vm = VM("daldisco", argv2, cartella)
    time.sleep(ATTESA_BOOT)
    vm.schermata("desktop")
    vm.terminale()
    vm.scrivi(_cmd_esito(_CONTROLLI_BASE))
    time.sleep(8)
    vm.schermata("esito")
    vm.chiudi()
    out2 = _leggi_risultati(ris2)
    try:
        os.remove(disco)
    except OSError:
        pass
    out = out1 + "\n--- avvio dal disco ---\n" + out2
    esiti = {"install": "INST-OK" in out1, "inst-nxs": "NXS-PRESENTE" in out1
             and "PANNELLO-PRESENTE" in out1, "daldisco": "DESKTOP-OK" in out2}
    return esiti, out


def prova_disco(iso, cartella):
    """Installazione IMMUTABILE (nxs-install-disco, 2026-11-22) da ISO fast-boot,
    senza rete, su disco virtuale da 12 GB; poi avvio DAL DISCO in BIOS e in
    UEFI, passphrase dei dati al login, controlli (desktop, dati montati,
    sistema in sola lettura)."""
    disco = os.path.join(cartella, "disco-install.img")
    with open(disco, "wb") as f:
        f.truncate(12 * 1024 ** 3)
    ris = _disco_risultati(cartella, "disco")
    argv = _qemu_x86(iso, False, cartella, "disco", dischi=[ris])
    argv = [x for x in argv if x not in ("-nic", "user,model=virtio-net-pci")]
    argv += ["-nic", "none", "-drive", "if=virtio,format=raw,file=%s" % disco]
    vm = VM("disco", argv, cartella)
    vm.attendi_desktop()
    vm.terminale()
    # 2026-11-28: password utente DIVERSA dalla passphrase (passo 6a); qui si
    # installa anche dopo la copia in RAM in sottofondo (bug vmlinuz-lts)
    vm.esito("echo provaprova > /tmp/pp; echo utente99 > /tmp/up; doas nxs-install-disco "
             "--disco /dev/vda --passfile /tmp/pp --utentefile /tmp/up --si >/tmp/inst.log 2>&1; "
             "cat /tmp/inst.log; cat /run/nxs-toram.state; lsblk -o NAME,SIZE,FSTYPE,LABEL /dev/vda",
             ris, 300)
    vm.schermata("installato")
    vm.chiudi()
    out = "--- installazione ---\n" + _leggi_risultati(ris)
    esiti = {"disco-inst": "INSTALLAZIONE-OK" in out}
    for modo in ("bios", "uefi"):
        r2 = _disco_risultati(cartella, "disco-" + modo)
        a2 = ["qemu-system-x86_64", "-enable-kvm", "-m", "4096", "-smp", "2",
              "-vga", "std", "-nic", "none", "-device", "qemu-xhci",
              "-drive", "if=virtio,format=raw,file=%s" % disco,
              "-drive", "if=none,id=r,format=raw,file=%s" % r2,
              "-device", "usb-storage,drive=r,removable=on"]
        if modo == "uefi":
            vars_ = os.path.join(cartella, "disco-uefi.vars")
            shutil.copy(OVMF_VARS, vars_)
            a2 += ["-drive", "if=pflash,format=raw,readonly=on,file=%s" % OVMF_CODE,
                   "-drive", "if=pflash,format=raw,file=%s" % vars_]
        vm = VM("d" + modo, a2, cartella)
        vm.attendi_fermo(40, 90)
        vm.schermata("passphrase")
        leggibile = _testo_visibile(os.path.join(cartella, "d%s-passphrase.ppm" % modo))
        vm.scrivi("provaprova\n")
        vm.attendi_desktop(ATTESA_BOOT - 60, minimo=10)
        vm.schermata("desktop")
        vm.terminale()
        # dal 2026-11-28 sul sistema installato doas chiede la password
        # dell'utente (scelta nell'installatore): la scriviamo una volta, poi
        # doas la ricorda per la sessione del terminale (persist)
        # doas di Alpine non ricorda la password fra un comando e l'altro:
        # la usiamo una volta per tornare senza password (e se fosse sbagliata
        # gli esiti non verrebbero scritti -> KO, che e' quello che vogliamo)
        vm.scrivi("doas nxs-harden doas nopass\n")
        time.sleep(4)
        vm.scrivi("utente99\n")
        time.sleep(4)
        vm.esito(_CONTROLLI_BASE + "; mountpoint -q /var/nxs-data && echo DATI-MONTATI; "
                 "findmnt -no SOURCE,FSTYPE,OPTIONS /media/root-ro; "
                 "doas touch /media/root-ro/x 2>/dev/null || echo SISTEMA-SOLA-LETTURA; "
                 "doas getent shadow nexus root | cut -c1-9; "
                 "cat /proc/cmdline", r2, 40)
        vm.schermata("esito")
        vm.chiudi()
        o = _leggi_risultati(r2)
        out += "\n--- avvio dal disco %s ---\n%s" % (modo, o)
        esiti["disco-" + modo] = "DESKTOP-OK" in o and "DATI-MONTATI" in o \
            and "SISTEMA-SOLA-LETTURA" in o
        # passo 6a: password dell'installatore applicata (sha512) e root bloccato
        esiti["pw-" + modo] = "nexus:$6$" in o and "root:!" in o
        # la richiesta della passphrase deve LEGGERSI (2026-11-23: con la splash
        # lo schermo restava nero e il collaudo passava scrivendo alla cieca)
        esiti["pass-" + modo] = leggibile
    try:
        os.remove(disco)
    except OSError:
        pass
    return esiti, out


# Programmi aperti dal collaudo di usabilita': (nome, comando, attesa in s)
_APP = [("centro-controllo", "nxs-control-center", 12), ("horus", "nxs-horus", 30),
        ("browser", "nxs-browser", 25), ("dischi", "nxs-disks", 12),
        ("installatore", "nxs-installer", 12), ("profili", "nxs-profile", 12),
        ("sistema", "nxs-sysinfo", 10), ("monitor", "nxs-monitor", 10),
        ("editor", "nxs-editor", 10), ("file", "nxs-files", 8)]


def prova_usabilita(iso, cartella):
    """Collaudo di USABILITA' (2026-11-22): quello che fa un utente nei primi
    minuti. Apre ogni programma principale (foto di ciascuno), cambia profilo,
    installa e avvia uno strumento dal catalogo (nmap: SCARICA pochi MB dai
    repository Alpine dentro la VM, che poi sparisce), cambia lingua e alla
    fine cerca gli errori Python nei log. Le schermate restano da guardare."""
    ris = _disco_risultati(cartella, "usabilita")
    vm = VM("usa", _qemu_x86(iso, False, cartella, "usa", dischi=[ris]), cartella)
    vm.attendi_desktop()
    vm.schermata("00-desktop")

    def apri(nome, comando, attesa):
        vm.terminale()
        vm.scrivi("setsid %s >/tmp/u-%s.log 2>&1 & sleep 1; exit\n" % (comando, nome))
        time.sleep(attesa)
        vm.schermata(nome)
        vm.cmd("sendkey alt-f4")
        time.sleep(3)

    for nome, comando, attesa in _APP:
        apri(nome, comando, attesa)
    vm.terminale()
    vm.scrivi("nxs-tool profile pentest >/tmp/u-profilo.log 2>&1; exit\n")
    time.sleep(15)
    vm.schermata("profilo-pentest")
    apri("cc-pentest", "nxs-control-center", 12)
    vm.terminale()
    vm.scrivi("clear; nxs-tool install nmap >/tmp/u-nmap.log 2>&1; nmap -V\n")
    time.sleep(120)
    vm.schermata("nmap")
    vm.cmd("sendkey alt-f4")
    time.sleep(3)
    vm.terminale()
    vm.scrivi("nxs-lang set en; exit\n")
    time.sleep(4)
    apri("cc-inglese", "nxs-control-center", 12)
    vm.terminale()
    vm.scrivi("nxs-lang set it; nxs-tool profile base >/dev/null 2>&1; exit\n")
    time.sleep(10)
    vm.terminale()
    vm.esito("echo DESKTOP-OK; nmap -V | head -1; grep -l Traceback /tmp/u-*.log "
             "/tmp/nxs-*.log 2>/dev/null | sed s/^/ERRORI-IN:/; "
             "tail -3 /tmp/u-nmap.log; cat /tmp/u-profilo.log | tail -2", ris, 40, pausa=0.08)
    vm.chiudi()
    out = _leggi_risultati(ris)
    esiti = {"usab-nmap": "Nmap version" in out, "usab-log": "ERRORI-IN:" not in out
             and "DESKTOP-OK" in out}
    # finestre del motore web (HORUS, browser): una finestra tutta nera o tutta
    # bianca ha pochissimi colori (compositor + OpenGL software, 2026-11-22)
    for nome in ("horus", "browser"):
        esiti["usab-" + nome] = _colori_centro(
            os.path.join(cartella, "usa-%s.ppm" % nome)) > 40
    return esiti, out


def _testo_visibile(ppm):
    """True se la schermata contiene testo di console (pixel grigi/bianchi:
    il logo della splash e' ciano, quindi non conta)."""
    try:
        from PIL import Image
        im = Image.open(ppm).convert("RGB").resize((400, 250))
        n = sum(1 for r, g, b in im.getdata() if min(r, g, b) > 110 and max(r, g, b) - min(r, g, b) < 25)
        return n > 150
    except Exception:                      # noqa: BLE001
        return False


def _colori_centro(ppm):
    """Numero di colori diversi al centro della schermata (0 se illeggibile)."""
    try:
        from PIL import Image
        im = Image.open(ppm).convert("RGB")
        w, h = im.size
        c = im.crop((w // 4, h // 4, 3 * w // 4, 3 * h // 4))
        return len(c.getcolors(maxcolors=1 << 20) or [])
    except Exception:                      # noqa: BLE001
        return 0


def prova_arm(iso, cartella):
    ris = _disco_risultati(cartella, "arm")
    vars_ = os.path.join(cartella, "arm.vars")
    shutil.copy(AAVMF_VARS, vars_)
    argv = ["qemu-system-aarch64", "-M", "virt", "-cpu", "max", "-smp", "4", "-m", "4096",
            "-drive", "if=pflash,format=raw,readonly=on,file=%s" % AAVMF_CODE,
            "-drive", "if=pflash,format=raw,file=%s" % vars_,
            "-device", "virtio-gpu-pci", "-device", "qemu-xhci", "-device", "usb-kbd",
            "-device", "usb-tablet",
            "-drive", "if=none,id=cd,format=raw,readonly=on,file=%s" % iso,
            "-device", "usb-storage,drive=cd,removable=on",
            "-drive", "if=none,id=r,format=raw,file=%s" % ris,
            "-device", "usb-storage,drive=r,removable=on",
            "-nic", "user,model=virtio-net-pci"]
    vm = VM("arm", argv, cartella)
    vm.attendi_desktop(ATTESA_ARM, minimo=60)
    vm.schermata("desktop")
    # ARM e' EMULATA (lenta): il terminale ci mette molto ad aprirsi e i tasti
    # mandati troppo presto andavano persi (comando monco -> falso KO, 2026-11-22)
    vm.terminale(attesa=75)
    # 2026-11-29: il terminale mostra prima il logo (nxs-fetch): i primi tasti
    # si perdevano ("xs-findlabel"). Invio di riscaldamento, poi il comando.
    vm.scrivi("\n", pausa=0.2)
    time.sleep(15)
    vm.esito("echo DESKTOP-OK; uname -m; echo KERNEL $(uname -r)", ris, 90, pausa=0.25)
    vm.schermata("esito")
    vm.chiudi()
    out = _leggi_risultati(ris)
    return {"arm": "DESKTOP-OK" in out and "aarch64" in out}, out


def prova_anon(iso, cartella):
    """Modalita' anonima (nxs-anon, 2026-11-28, confronto con AnonSurf 6): serve
    la rete della VM (Tor scarica il consenso). Una connessione TCP aperta PRIMA
    dell'attivazione verso il PC (10.0.2.2 = il PC visto dalla VM) manda un byte
    al secondo: dopo `nxs-anon on` il PC non deve ricevere piu' nulla (prima
    passava in chiaro). Poi `nxs-anon check` (uscita Tor, DNS, IPv6,
    kill-switch), nuova identita' e spegnimento con ritorno al firewall normale."""
    import threading
    ricevuti = []                                  # istanti dei byte ricevuti
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", 0))
    porta = srv.getsockname()[1]
    srv.listen(4)

    def servi():
        while True:
            try:
                c, _ = srv.accept()
            except OSError:
                return

            def leggi(c=c):
                while True:
                    try:
                        d = c.recv(64)
                    except OSError:
                        return
                    if not d:
                        return
                    ricevuti.append(time.time())
            threading.Thread(target=leggi, daemon=True).start()
    threading.Thread(target=servi, daemon=True).start()

    ris = _disco_risultati(cartella, "anon")
    vm = VM("anon", _qemu_x86(iso, False, cartella, "anon", dischi=[ris]), cartella)
    vm.attendi_desktop()
    vm.terminale()
    vm.scrivi("clear; while sleep 1; do echo x; done | nc 10.0.2.2 %d > /dev/null &\n" % porta)
    time.sleep(8)
    prima = len(ricevuti)
    vm.scrivi("nxs-anon on; sleep 90; nxs-anon check > /tmp/anon.txt 2>&1; "
              "nxs-anon newnym >> /tmp/anon.txt 2>&1; echo FATTO\n")
    t_on = time.time()
    time.sleep(190)
    durante = [t for t in ricevuti if t > t_on + 25]   # margine per l'avvio di Tor
    vm.esito("cat /tmp/anon.txt; nxs-anon off; echo STATO-$(nxs-anon status); "
             "doas nft list tables", ris, 40, pausa=0.08)
    vm.schermata("anon-esito")
    vm.chiudi()
    srv.close()
    out = _leggi_risultati(ris)
    out += "\nbyte ricevuti dal PC prima dell'attivazione: %d, dopo: %d\n" % (prima, len(durante))
    esiti = {
        "anon-prec": prima > 0 and not durante,            # connessione vecchia tagliata
        "anon-tor": "il traffico esce da Tor" in out,
        "anon-check": "0 problemi" in out,
        "anon-nym": "Nuova identita': i prossimi" in out,
        "anon-off": "STATO-off" in out and "nxsfw" in out,
    }
    return esiti, out


def prova_doaspw(iso, cartella):
    """Password di doas dalla grafica (finestrella nxs-doas-gui, 2026-11-28).
    Nella live: password a nexus, regole "con password" (nxs-harden doas pass),
    poi da un processo SENZA terminale (setsid) come fa la grafica:
      1. comando che chiede la password -> finestrella, password giusta -> OK;
      2. password sbagliata e poi giusta -> OK al secondo tentativo;
      3. Annulla -> rifiutato, e per 30 s nessuna nuova finestrella;
      4. azione di tutti i giorni (lsblk) -> nessuna domanda.
    Da terminale vero doas resta quello di sempre."""
    ris = _disco_risultati(cartella, "doaspw")
    vm = VM("dpw", _qemu_x86(iso, False, cartella, "dpw", dischi=[ris]), cartella)
    vm.attendi_desktop()
    vm.terminale()
    vm.scrivi("clear; echo nexus:prova99 | doas chpasswd; doas nxs-harden doas pass; "
              "rm -f /tmp/r1 /tmp/r2 /tmp/r3 /tmp/r4; exit\n")
    time.sleep(5)
    # 1) finestrella, password giusta
    vm.terminale()
    vm.scrivi("setsid sh -c 'doas id -u > /tmp/r1 2>&1; echo RC=$? >> /tmp/r1' < /dev/null & exit\n")
    time.sleep(6)
    vm.schermata("finestrella")
    vm.scrivi("prova99\n")
    time.sleep(5)
    # 2) sbagliata poi giusta
    vm.terminale()
    vm.scrivi("setsid sh -c 'doas id -u > /tmp/r2 2>&1; echo RC=$? >> /tmp/r2' < /dev/null & exit\n")
    time.sleep(6)
    vm.scrivi("sbagliata\n")
    time.sleep(6)
    vm.schermata("riprova")
    vm.scrivi("prova99\n")
    time.sleep(5)
    # 3) Annulla (Esc), poi subito un'altra richiesta: nessuna finestrella
    vm.terminale()
    vm.scrivi("setsid sh -c 'doas id -u > /tmp/r3 2>&1; echo RC=$? >> /tmp/r3; "
              "doas id -u >> /tmp/r3 2>&1; echo RC=$? >> /tmp/r3' < /dev/null & exit\n")
    time.sleep(6)
    vm.cmd("sendkey esc")
    time.sleep(6)
    vm.schermata("dopo-annulla")
    # 4) eccezione senza password
    vm.terminale()
    vm.scrivi("setsid sh -c 'doas lsblk -d -o NAME > /tmp/r4 2>&1; echo RC=$? >> /tmp/r4' < /dev/null & exit\n")
    time.sleep(6)
    # per scrivere gli esiti (doas mount) torna doas senza password: da un
    # terminale vero doas chiede la password sul terminale stesso
    vm.terminale()
    vm.scrivi("doas nxs-harden doas nopass\n")
    time.sleep(4)
    vm.scrivi("prova99\n")
    time.sleep(4)
    vm.esito("for f in 1 2 3 4; do echo == r$f; cat /tmp/r$f; done", ris, 40, pausa=0.08)
    vm.chiudi()
    out = _leggi_risultati(ris)
    import re as _re
    blocchi = dict(_re.findall(r"== r(\d)\n(.*?)(?=\n== r|\Z)", out, _re.S))
    r3 = blocchi.get("3", "")
    esiti = {
        "dpw-giusta": "0\nRC=0" in blocchi.get("1", ""),
        "dpw-riprova": "0\nRC=0" in blocchi.get("2", ""),
        "dpw-annulla": r3.count("RC=1") == 2 and "annullata" in r3,
        "dpw-libera": "RC=0" in blocchi.get("4", "") and "NAME" in blocchi.get("4", ""),
    }
    return esiti, out


def prova_ab(iso, cartella):
    """Aggiornamenti A/B + dm-verity (2026-11-29), in UEFI, senza rete.
    1) installa sul disco virtuale (slot A); 2) dal disco, con la ISO come
    chiavetta USB, `nxs-update da` scrive lo slot B; 3) riavvio: deve partire B
    con dm-verity attivo e l'aggiornamento confermato; 4) nuovo aggiornamento
    nello slot A e lo si ROVINA (superblocco dello squashfs azzerato);
    5) riavvio: tre tentativi falliti e GRUB torna da solo a B."""
    disco = os.path.join(cartella, "disco-ab.img")
    with open(disco, "wb") as f:
        f.truncate(12 * 1024 ** 3)
    out = ""
    # 1) installazione dalla live (come prova_disco)
    ris = _disco_risultati(cartella, "ab-inst")
    argv = _qemu_x86(iso, False, cartella, "ab-inst", dischi=[ris])
    argv = [x for x in argv if x not in ("-nic", "user,model=virtio-net-pci")]
    argv += ["-nic", "none", "-drive", "if=virtio,format=raw,file=%s" % disco]
    vm = VM("ab-inst", argv, cartella)
    vm.attendi_desktop()
    vm.terminale()
    vm.esito("echo provaprova > /tmp/pp; echo utente99 > /tmp/up; doas nxs-install-disco "
             "--disco /dev/vda --passfile /tmp/pp --utentefile /tmp/up --si >/tmp/inst.log 2>&1; "
             "tail -12 /tmp/inst.log", ris, 300)
    vm.chiudi()
    o = _leggi_risultati(ris)
    out += "--- installazione ---\n" + o
    esiti = {"ab-inst": "INSTALLAZIONE-OK" in o and "dm-verity: sistema verificato" in o}
    vars_ = os.path.join(cartella, "ab-uefi.vars")
    shutil.copy(OVMF_VARS, vars_)
    # trova la chiavetta (iso9660) e aggiorna nello slot libero
    # NB: niente [ ] { } " nei comandi digitati (la tastiera virtuale italiana
    # non li scrive in modo affidabile): grep/cut/xargs al loro posto
    chiave = ("D=$(doas lsblk -dnpro NAME,FSTYPE | grep iso9660 | head -1 | cut -d' ' -f1); "
              "echo CHIAVETTA $D; doas nxs-update da $D > /tmp/up.log 2>&1; tail -4 /tmp/up.log; ")

    def avvia(nome, attesa_pass, comandi):
        r = _disco_risultati(cartella, nome)
        a = ["qemu-system-x86_64", "-enable-kvm", "-m", "4096", "-smp", "2",
             "-vga", "std", "-nic", "none", "-device", "qemu-xhci",
             "-drive", "if=none,id=hd,format=raw,file=%s" % disco,
             "-device", "virtio-blk-pci,drive=hd,bootindex=0",
             "-drive", "if=none,id=iso,format=raw,readonly=on,file=%s" % iso,
             "-device", "usb-storage,drive=iso",
             "-drive", "if=none,id=r,format=raw,file=%s" % r,
             "-device", "usb-storage,drive=r,removable=on",
             "-drive", "if=pflash,format=raw,readonly=on,file=%s" % OVMF_CODE,
             "-drive", "if=pflash,format=raw,file=%s" % vars_]
        v = VM(nome, a, cartella)
        if attesa_pass <= 90:
            v.attendi_fermo(40, attesa_pass)
        else:
            # ritorno automatico: tre avvii falliti con 10 s di messaggio fermo
            # ciascuno -> lo schermo fermo NON basta, si aspetta il tempo pieno
            time.sleep(attesa_pass)
        v.schermata("passphrase")
        v.scrivi("provaprova\n")
        v.attendi_desktop(ATTESA_BOOT - 60, minimo=10)
        v.terminale()
        v.scrivi("doas nxs-harden doas nopass\n")
        time.sleep(4)
        v.scrivi("utente99\n")
        time.sleep(4)
        v.esito(comandi, r, 260 if "nxs-update da" in comandi else 40, pausa=0.05)
        v.schermata("esito")
        v.chiudi()
        return _leggi_risultati(r)

    stato = ("xargs -n1 < /proc/cmdline | grep nxs_slot= | sed s/nxs_slot/AVVIATO_nxs_slot/; "
             "doas dmsetup table nxsroot 2>/dev/null | grep -q ' verity ' && echo VERITY-ATTIVO; "
             "doas nxs-update stato; ")
    # 2) dallo slot A: aggiornamento nello slot B
    o = avvia("ab-a", 90, stato + chiave + "doas nxs-update stato")
    out += "\n--- slot A: aggiornamento nello slot B ---\n" + o
    esiti["ab-update"] = "AVVIATO_nxs_slot=A" in o and "AGGIORNAMENTO-OK" in o \
        and "IN PROVA nello slot B" in o
    # 3) riavvio: deve partire B (verity, confermato); poi nuovo aggiornamento
    #    in A, rovinato di proposito (superblocco dello squashfs azzerato)
    rovina = ("P=$(doas lsblk -npro NAME,LABEL | grep NXS_SYS_A | cut -d' ' -f1); "
              "doas mkdir -p /mnt/sa; doas mount -t ext4 $P /mnt/sa && "
              "doas dd if=/dev/zero of=/mnt/sa/nxs-rootfs.squashfs bs=4096 count=1 conv=notrunc "
              "2>/dev/null && echo SLOT-A-ROVINATO; doas umount /mnt/sa; doas nxs-update stato")
    o = avvia("ab-b", 90, stato + chiave + rovina)
    out += "\n--- slot B (aggiornato) ---\n" + o
    esiti["ab-slotB"] = "AVVIATO_nxs_slot=B" in o and "VERITY-ATTIVO" in o
    esiti["ab-conferma"] = o.count("IN PROVA") == 1      # solo dopo il 2o aggiornamento
    esiti["ab-rovinato"] = "SLOT-A-ROVINATO" in o and "IN PROVA nello slot A" in o
    # 4) riavvio: A non parte (3 tentativi da ~25 s), GRUB torna a B
    o = avvia("ab-ritorno", 220, stato + "cat /run/nxs-update.rollback")
    out += "\n--- ritorno automatico ---\n" + o
    esiti["ab-ritorno"] = "AVVIATO_nxs_slot=B" in o and "tornati alla versione precedente" in o
    try:
        os.remove(disco)
    except OSError:
        pass
    return esiti, out


def prova_bridges(iso, cartella):
    """Bridge Tor integrati (2026-11-29). Si SPEGNE la rete della VM: lyrebird
    deve esserci gia' (fast-boot) o installarsi dal pacchetto incluso, e per
    ogni tipo integrato il torrc generato deve essere valido. In fine Tor viene
    avviato con snowflake e deve agganciare il trasporto (log "Managed proxy")."""
    ris = _disco_risultati(cartella, "bridges")
    vm = VM("bridges", _qemu_x86(iso, False, cartella, "bridges", dischi=[ris]), cartella)
    vm.attendi_desktop()
    vm.terminale()
    cmd = ("for i in $(ls /sys/class/net | grep -v lo); do doas ip link set $i down; done; "
           "echo RETE-SPENTA; doas nxs-tor-pt install && echo PT-OK; "
           "for t in obfs4 snowflake meek; do nxs-anon bridges builtin $t >/dev/null; "
           "( echo SocksPort 127.0.0.1:9151; echo DataDirectory /tmp/tb; "
           "nxs-tor-pt torrc ) > /tmp/torrc.$t; "
           "tor --verify-config -f /tmp/torrc.$t 2>&1 | grep -q 'Configuration was valid' "
           "&& echo VALIDO-$t; done; mkdir -p /tmp/tb; "
           "timeout 20 tor -f /tmp/torrc.snowflake 2>&1 | grep -q 'Managed proxy' "
           "&& echo PROXY-OK; nxs-anon bridges clear")
    vm.esito(cmd, ris, 90, pausa=0.08)
    vm.schermata("bridges-esito")
    vm.chiudi()
    out = _leggi_risultati(ris)
    esiti = {
        "br-pt": "RETE-SPENTA" in out and "PT-OK" in out,
        "br-torrc": all(("VALIDO-" + t) in out for t in ("obfs4", "snowflake", "meek")),
        "br-proxy": "PROXY-OK" in out,
    }
    return esiti, out


def main():
    ap = argparse.ArgumentParser(description="Collaudo automatico di una ISO NexusSec")
    ap.add_argument("iso", help="ISO x86_64 da collaudare")
    ap.add_argument("--arm", help="ISO aarch64 da collaudare (lento)")
    ap.add_argument("--solo", help="prove da eseguire, es. bios,uefi,persist")
    ap.add_argument("--dir", help="cartella di lavoro (default: temporanea)")
    ap.add_argument("--seriale", action="store_true",
                    help="una VM alla volta (come prima del 2026-12-05)")
    a = ap.parse_args()
    for t in ("qemu-system-x86_64", "mke2fs", "debugfs", "mkfs.ext4"):
        if not shutil.which(t):
            print("manca %s sul PC" % t)
            return 2
    cartella = a.dir or tempfile.mkdtemp(prefix="nxs-collaudo-")
    os.makedirs(cartella, exist_ok=True)
    solo = set((a.solo or "bios,uefi,persist").split(","))
    iso = a.iso
    # (chiave, titolo, funzione): tutte le prove x86 e la ARM
    prove = {
        "bios": ("BIOS", lambda: prova_avvio(iso, False, cartella)),
        "uefi": ("UEFI", lambda: prova_avvio(iso, True, cartella)),
        "persist": ("PERSISTENZA", lambda: prova_persistenza(iso, cartella)),
        "usabilita": ("USABILITA", lambda: prova_usabilita(iso, cartella)),
        "disco": ("DISCO", lambda: prova_disco(iso, cartella)),
        "doaspw": ("DOAS-PASSWORD", lambda: prova_doaspw(iso, cartella)),
        "anon": ("ANONIMATO", lambda: prova_anon(iso, cartella)),
        "ab": ("A/B", lambda: prova_ab(iso, cartella)),
        "bridges": ("BRIDGE", lambda: prova_bridges(iso, cartella)),
        "installa": ("INSTALLA", lambda: prova_installa(iso, cartella)),
        "arm": ("ARM", lambda: prova_arm(a.arm, cartella)),
    }
    ordine = ["bios", "uefi", "persist", "usabilita", "disco", "doaspw", "anon",
              "ab", "bridges", "installa", "arm"]
    scelte = [k for k in ordine if k in solo or (k == "arm" and a.arm)]
    # 2026-12-05 collaudo VELOCE: due corsie x86 in parallelo (2 VM da 4 GB:
    # con ~10 GB liberi non ne entrano tre); la ARM va in coda alla corsia piu'
    # corta. --seriale = tutto in fila come prima.
    if a.seriale:
        corsie = [scelte]
    else:
        lunghe = ("disco", "ab", "installa", "anon")
        c1 = [k for k in scelte if k not in lunghe and k != "arm"]
        c2 = [k for k in scelte if k in lunghe]
        if "arm" in scelte:
            c1.append("arm")
        corsie = [c for c in (c1, c2) if c]
    risultati = {}
    t0 = time.time()

    def corri(lista):
        for k in lista:
            titolo, fn = prove[k]
            ts = time.time()
            try:
                e, o = fn()
            except Exception as ex:          # noqa: BLE001
                e, o = {k: False}, "ERRORE: %r" % ex
            print("  [%s] finita in %.1f min" % (k, (time.time() - ts) / 60))
            risultati[k] = (titolo, e, o)

    fili = [threading.Thread(target=corri, args=(c,)) for c in corsie]
    for f in fili:
        f.start()
        time.sleep(5)        # le VM non partono tutte nello stesso istante
    for f in fili:
        f.join()
    esiti, log = {}, []
    for k in scelte:
        if k in risultati:
            titolo, e, o = risultati[k]
            esiti.update(e)
            log.append((titolo, o))
    print("\nDurata totale: %.1f minuti" % ((time.time() - t0) / 60))
    with open(os.path.join(cartella, "rapporto.txt"), "w") as f:
        for titolo, o in log:
            f.write("=== %s ===\n%s\n" % (titolo, o))
    print("\nCOLLAUDO di %s" % os.path.basename(a.iso))
    for k, v in esiti.items():
        print("  %-10s %s" % (k, "OK" if v else "KO"))
    print("\nSchermate e rapporto in: %s" % cartella)
    # i dischi grandi non servono piu'
    for g in ("chiavetta.img", "estranea.img", "disco-install.img"):
        try:
            os.remove(os.path.join(cartella, g))
        except OSError:
            pass
    return 0 if esiti and all(esiti.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
