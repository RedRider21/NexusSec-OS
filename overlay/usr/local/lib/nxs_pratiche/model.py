# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Daniele Deplano (RedRider21). Parte di NexusSec OS.
"""Pratiche - logica pura, senza GTK.

Il cliente si inserisce UNA volta (clienti.json); ogni cliente puo' avere
piu' pratiche, di tipologie diverse, nella stessa data o in date diverse.
Una «nuova pratica» con piu' tipologie scelte crea UNA pratica per
tipologia con i dati comuni copiati, collegate fra loro come «stesso
incarico»; da li' in poi ognuna vive da sola.

    <base>/clienti.json
    <base>/<numero>/pratica.json       dati della pratica
    <base>/<numero>/perimetro.json     perimetro (pentest, red team, NIS2)
    <base>/<numero>/risultati/         output degli strumenti (/loot)
    <base>/<numero>/registro/          registro dei lanci (catena sha256)
    <base>/<numero>/allegati/          lettera d'incarico, documenti
    <base>/<numero>/relazione/         relazioni generate
    <base>/<numero>/caso/              (Forense) il caso: reperti, custodia
    <base>/<numero>/impronte.sha256    scritto alla chiusura

Numero: P-<anno>-<progressivo a 3 cifre>, il primo libero dell'anno.
Dati del cliente = dati personali: cartelle 700, file 600.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import tarfile
import uuid
from pathlib import Path

from nxs_pratiche import corrente

TIPOLOGIE = ("pentest", "redteam", "blueteam", "forense", "nis2")
# tipologie che usano il perimetro autorizzato (chiesto una volta sola)
CON_PERIMETRO = ("pentest", "redteam", "nis2")
STATI = ("in_corso", "chiusa")
CAMPI_CLIENTE = ("ragione", "piva", "referente", "contatto", "indirizzo", "note")
CAMPI_PRATICA = ("oggetto", "dal", "al", "riferimento", "note")
SOTTOCARTELLE = ("risultati", "registro", "allegati", "relazione")
_NUM = re.compile(r"^P-(\d{4})-(\d{3,})$")


def ora():
    return _dt.datetime.now().astimezone().isoformat(timespec="seconds")


def base() -> Path:
    return corrente.base()


def _scrivi_json(p: Path, dati) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(dati, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.chmod(tmp, 0o600)
    os.replace(tmp, p)


def _leggi_json(p: Path, vuoto):
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, type(vuoto)) else vuoto
    except (OSError, ValueError):
        return vuoto


def _prepara_base() -> Path:
    b = base()
    b.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(b, 0o700)
    except OSError:
        pass
    return b


def data_iso(s: str) -> str:
    """'15/12/2026' o '2026-12-15' -> '2026-12-15'; '' resta ''. ValueError se rotta."""
    s = (s or "").strip()
    if not s:
        return ""
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return _dt.datetime.strptime(s, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError("data non valida: %s (es. 15/12/2026)" % s)


def data_it(s: str) -> str:
    try:
        return _dt.date.fromisoformat(s).strftime("%d/%m/%Y") if s else ""
    except ValueError:
        return s


# --------------------------------------------------------------- clienti
def clienti() -> list[dict]:
    d = _leggi_json(base() / "clienti.json", {})
    out = [c for c in d.get("clienti", []) if isinstance(c, dict) and c.get("id")]
    return sorted(out, key=lambda c: c.get("ragione", "").lower())


def cliente(cid: str) -> dict | None:
    return next((c for c in clienti() if c["id"] == cid), None)


def salva_cliente(dati: dict) -> dict:
    """Crea (senza id) o aggiorna (con id) un cliente. Ritorna il cliente salvato."""
    ragione = (dati.get("ragione") or "").strip()
    if not ragione:
        raise ValueError("serve la ragione sociale o il nome del cliente")
    tutti = clienti()
    cid = dati.get("id") or ""
    vecchio = next((c for c in tutti if c["id"] == cid), None) if cid else None
    if not vecchio and any(c.get("ragione", "").strip().lower() == ragione.lower() for c in tutti):
        raise ValueError("esiste gia' un cliente con questo nome: %s" % ragione)
    c = dict(vecchio or {"id": uuid.uuid4().hex[:12], "creato": ora()})
    for k in CAMPI_CLIENTE:
        if k in dati:
            c[k] = str(dati.get(k) or "").strip()
    c["ragione"] = ragione
    c["modificato"] = ora()
    tutti = [x for x in tutti if x["id"] != c["id"]] + [c]
    _prepara_base()
    _scrivi_json(base() / "clienti.json", {"clienti": tutti})
    return c


def elimina_cliente(cid: str) -> None:
    if any(p.get("cliente") == cid for p in pratiche()):
        raise ValueError("il cliente ha delle pratiche: non si puo' eliminare")
    tutti = [c for c in clienti() if c["id"] != cid]
    _scrivi_json(base() / "clienti.json", {"clienti": tutti})


# --------------------------------------------------------------- pratiche
def cartella(numero: str) -> Path:
    if not _NUM.match(numero or ""):
        raise ValueError("numero di pratica non valido: %s" % numero)
    return base() / numero


def pratica(numero: str) -> dict | None:
    try:
        d = _leggi_json(cartella(numero) / "pratica.json", {})
    except ValueError:
        return None
    return d or None


def pratiche(cliente: str | None = None, stato: str | None = None) -> list[dict]:
    """Tutte le pratiche (piu' recenti prima), filtrabili per cliente e stato."""
    out = []
    b = base()
    if not b.is_dir():
        return out
    for d in b.iterdir():
        if not (d.is_dir() and _NUM.match(d.name)):
            continue
        p = _leggi_json(d / "pratica.json", {})
        if not p:
            continue
        if cliente and p.get("cliente") != cliente:
            continue
        if stato and p.get("stato") != stato:
            continue
        out.append(p)
    return sorted(out, key=lambda p: _chiave_num(p.get("numero", "")), reverse=True)


def _chiave_num(n):
    m = _NUM.match(n)
    return (int(m.group(1)), int(m.group(2))) if m else (0, 0)


def prossimi_numeri(quanti: int = 1, anno: int | None = None) -> list[str]:
    """I prossimi `quanti` numeri liberi dell'anno (per l'anteprima)."""
    anno = anno or _dt.date.today().year
    usati = [0]
    b = base()
    if b.is_dir():
        for d in b.iterdir():
            m = _NUM.match(d.name)
            if m and int(m.group(1)) == anno:
                usati.append(int(m.group(2)))
    primo = max(usati) + 1
    return ["P-%d-%03d" % (anno, primo + i) for i in range(quanti)]


def nuove(cliente_id: str, tipologie, dati: dict, perimetro: dict | None = None) -> list[str]:
    """Crea una pratica per OGNI tipologia scelta, con i dati comuni copiati.

    dati: oggetto, dal, al, riferimento, note. perimetro: reti/domini/esclusi/
    orario/autorizzato_da/limite (opzionale), copiato nelle tipologie che lo
    usano. Ritorna i numeri creati, nell'ordine delle tipologie.
    """
    cl = cliente(cliente_id)
    if not cl:
        raise ValueError("cliente inesistente")
    tip = [t for t in TIPOLOGIE if t in set(tipologie or ())]
    if not tip:
        raise ValueError("scegli almeno una tipologia")
    comuni = {k: str(dati.get(k) or "").strip() for k in CAMPI_PRATICA}
    comuni["dal"], comuni["al"] = data_iso(comuni["dal"]), data_iso(comuni["al"])
    if comuni["dal"] and comuni["al"] and comuni["al"] < comuni["dal"]:
        raise ValueError("la data di fine e' prima di quella di inizio")
    if not comuni["oggetto"]:
        raise ValueError("serve l'oggetto della pratica")
    _prepara_base()
    numeri = prossimi_numeri(len(tip))
    incarico = numeri[0]
    for num, t in zip(numeri, tip):
        c = base() / num
        c.mkdir(mode=0o700)            # FileExistsError se qualcuno l'ha appena preso
        for s in SOTTOCARTELLE:
            (c / s).mkdir(mode=0o700)
        if t == "forense":
            _crea_caso(c, cl, comuni, dati.get("operatore"), dati)
        p = dict(comuni, numero=num, tipologia=t, cliente=cliente_id,
                 incarico=incarico, collegate=[n for n in numeri if n != num],
                 stato="in_corso", creata=ora())
        _scrivi_json(c / "pratica.json", p)
        if t in CON_PERIMETRO:
            _scrivi_json(c / "perimetro.json", _perimetro_iniziale(p, cl, perimetro or {}))
    return numeri


def _crea_caso(c: Path, cl: dict, comuni: dict, operatore=None, dati=None) -> None:
    """Forense: il caso (catena di custodia, reperti, linea temporale) nasce
    dentro la pratica, in <pratica>/caso, con gli strumenti dei casi forensi.
    Il tipo (certificabile o di lavoro) si sceglie qui: la catena certificata
    vale dall'apertura e non si attiva dopo."""
    dati = dati or {}
    from nxs_case import model as caso
    argomenti = (str(c), "caso", operatore or os.environ.get("USER") or "nexus",
                 comuni.get("riferimento", ""),
                 "%s - %s" % (cl.get("ragione", ""), comuni.get("oggetto", "")))
    if dati.get("certificabile"):
        # se la firma non e' possibile si deve SAPERE: niente ripiego muto
        try:
            caso.Caso.crea(*argomenti, certificabile=True, qualifica=dati.get("qualifica", ""),
                           luogo=dati.get("luogo", ""), presenti=dati.get("presenti", ""),
                           tsa=bool(dati.get("tsa")))
        except Exception as e:                          # noqa: BLE001
            shutil.rmtree(c, ignore_errors=True)        # la pratica appena creata, vuota
            raise OSError("caso certificabile non creato: %s" % e) from e
        return
    try:
        caso.Caso.crea(*argomenti)
    except Exception:                                   # noqa: BLE001
        (c / "caso").mkdir(mode=0o700, exist_ok=True)


def _perimetro_iniziale(p, cl, per):
    lista = lambda v: [x for x in re.split(r"[\s,;]+", v) if x] if isinstance(v, str) else list(v or [])
    return {
        "limite": per.get("limite", "nessuno"), "limite_ia": per.get("limite_ia", "nessuno"),
        "incarico": p["oggetto"], "committente": cl.get("ragione", ""),
        "autorizzato_da": per.get("autorizzato_da", "") or cl.get("referente", ""),
        "riferimento": p["riferimento"],
        "reti": lista(per.get("reti")), "domini": lista(per.get("domini")),
        "esclusi": lista(per.get("esclusi")),
        "dal": p["dal"], "al": p["al"], "orario": per.get("orario", ""),
    }


def aggiorna(numero: str, dati: dict) -> dict:
    p = pratica(numero)
    if not p:
        raise ValueError("pratica inesistente: %s" % numero)
    if p.get("stato") == "chiusa":
        raise ValueError("la pratica e' chiusa: non si modifica")
    for k in CAMPI_PRATICA:
        if k in dati:
            v = str(dati[k] or "").strip()
            p[k] = data_iso(v) if k in ("dal", "al") else v
    if p.get("dal") and p.get("al") and p["al"] < p["dal"]:
        raise ValueError("la data di fine e' prima di quella di inizio")
    p["modificata"] = ora()
    _scrivi_json(cartella(numero) / "pratica.json", p)
    return p


# --------------------------------------------------------------- aperta
def apri(numero: str) -> None:
    p = pratica(numero)
    if not p:
        raise ValueError("pratica inesistente: %s" % numero)
    if p.get("stato") == "chiusa":
        raise ValueError("la pratica e' chiusa: si puo' solo consultare")
    f = corrente.file_aperta()
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(numero + "\n", encoding="utf-8")
    _dopo_cambio("pratica-aperta", numero)


def metti_da_parte() -> None:
    num = corrente.aperta()
    try:
        corrente.file_aperta().unlink()
    except FileNotFoundError:
        pass
    if num:
        _dopo_cambio("pratica-messa-da-parte", num)


def _dopo_cambio(evento, numero):
    """Registro della pratica + guardia del terminale col perimetro giusto."""
    try:
        from nxs_profiles import registro
        registro.annota(evento, pratica=numero)
    except Exception:                                   # noqa: BLE001
        pass
    try:
        from nxs_profiles import perimetro
        perimetro.aggiorna_guardia(perimetro.carica())
    except Exception:                                   # noqa: BLE001
        pass


# --------------------------------------------------------------- chiusura
def _file_di(c: Path):
    for radice, _dirs, files in os.walk(c):
        for f in sorted(files):
            p = Path(radice) / f
            if p.name == "impronte.sha256" or p.is_symlink():
                continue
            yield p


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for blocco in iter(lambda: f.read(1 << 20), b""):
            h.update(blocco)
    return h.hexdigest()


def chiudi(numero: str) -> Path:
    """Chiude la pratica: impronte di tutti i file, stato chiusa, sola lettura."""
    p = pratica(numero)
    if not p:
        raise ValueError("pratica inesistente: %s" % numero)
    if p.get("stato") == "chiusa":
        raise ValueError("la pratica e' gia' chiusa")
    if corrente.aperta() == numero:
        metti_da_parte()
    c = cartella(numero)
    try:
        from nxs_profiles import registro
        registro.annota("pratica-chiusa", pratica=numero,
                        _in=c / "registro" / "registro-incarichi.jsonl")
    except Exception:                                   # noqa: BLE001
        pass
    p["stato"], p["chiusa_il"] = "chiusa", ora()
    _scrivi_json(c / "pratica.json", p)
    righe = ["%s  %s" % (sha256(f), f.relative_to(c)) for f in _file_di(c)]
    imp = c / "impronte.sha256"
    imp.write_text("\n".join(righe) + "\n", encoding="utf-8")
    for f in list(_file_di(c)) + [imp]:
        try:
            os.chmod(f, 0o400)
        except OSError:
            pass
    return imp


def verifica(numero: str) -> list[str]:
    """File cambiati o spariti dopo la chiusura (vuota = tutto integro)."""
    c = cartella(numero)
    diff = []
    try:
        righe = (c / "impronte.sha256").read_text(encoding="utf-8").splitlines()
    except OSError:
        return ["impronte.sha256 mancante"]
    for r in righe:
        if "  " not in r:
            continue
        h, rel = r.split("  ", 1)
        f = c / rel
        if not f.is_file():
            diff.append("sparito: %s" % rel)
        elif sha256(f) != h:
            diff.append("cambiato: %s" % rel)
    return diff


def esporta(numero: str, dest_dir: str | None = None) -> Path:
    """Pacchetto .tar.gz della pratica (con impronte) + il suo .sha256 accanto."""
    c = cartella(numero)
    if not c.is_dir():
        raise ValueError("pratica inesistente: %s" % numero)
    dd = Path(dest_dir) if dest_dir else base() / "esportazioni"
    dd.mkdir(parents=True, exist_ok=True)
    dest = dd / ("%s-%s.tar.gz" % (numero, _dt.datetime.now().strftime("%Y%m%d-%H%M%S")))
    with tarfile.open(dest, "w:gz") as tar:
        tar.add(c, arcname=numero)
        cl = cliente((pratica(numero) or {}).get("cliente", ""))
        if cl:
            tmp = dd / ".cliente.json"
            _scrivi_json(tmp, cl)
            tar.add(tmp, arcname=numero + "/cliente.json")
            tmp.unlink()
    os.chmod(dest, 0o600)
    (dest.parent / (dest.name + ".sha256")).write_text("%s  %s\n" % (sha256(dest), dest.name))
    return dest


def elimina(numero: str) -> None:
    """Solo pratiche ANCORA VUOTE (create per errore): niente risultati/registro."""
    c = cartella(numero)
    pieni = [f for f in _file_di(c) if f.name not in ("pratica.json", "perimetro.json")]
    if pieni:
        raise ValueError("la pratica contiene gia' dei file: si chiude, non si elimina")
    if corrente.aperta() == numero:
        metti_da_parte()
    shutil.rmtree(c)
    for altra in pratiche():
        if numero in altra.get("collegate", []) and altra.get("stato") != "chiusa":
            altra["collegate"] = [x for x in altra["collegate"] if x != numero]
            _scrivi_json(cartella(altra["numero"]) / "pratica.json", altra)
