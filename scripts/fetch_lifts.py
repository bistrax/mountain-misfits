"""Impianti aperti e piste aperte da LiftRadar (liftradar.eu, dati CC BY 4.0).

LiftRadar raccoglie i bollettini delle stazioni stesse e li pubblica due volte al giorno
(circa 08:40 e 13:40 CET). Regole rispettate: un solo file (index.json) a ogni giro,
mai più di una volta all'ora, User-Agent che dice chi siamo.

Le stazioni di LiftRadar non hanno gli stessi id di OpenSkiMap: le abbiniamo per
vicinanza e somiglianza del nome. Se l'abbinamento non è sicuro la stazione resta
senza dato (meglio nessun numero che un numero sbagliato).
Uscita: site/data/lifts.json
"""
import json, math, os, re, sys, unicodedata, urllib.request
from datetime import datetime, timezone

URL = os.environ.get("LIFTRADAR_URL", "https://liftradar.eu/json/index.json")
UA = "MountainMisfits/1.0 (+https://github.com/bistrax/mountain-misfits)"
DIR = os.path.join(os.path.dirname(__file__), "..", "site", "data")

PAROLE_VUOTE = {
    "ski", "skiarea", "area", "resort", "station", "skigebiet", "skiregion", "region", "domaine",
    "skiable", "estacion", "esqui", "de", "du", "des", "la", "le", "les", "el", "di", "del", "della",
    "am", "im", "an", "der", "die", "das", "und", "et", "e", "y", "and", "the", "bergbahnen", "bergbahn",
    "comprensorio", "sciistico", "impianti", "funivie", "lifts", "arena", "skicircus", "skiworld",
}


def normale(nome):
    s = unicodedata.normalize("NFKD", nome or "").encode("ascii", "ignore").decode().lower()
    return [p for p in re.split(r"[^a-z0-9]+", s) if p and p not in PAROLE_VUOTE]


def somiglianza(a, b):
    """Da 0 a 1: quante parole del nome più corto compaiono nell'altro (anche come pezzo di parola)."""
    pa, pb = normale(a), normale(b)
    if not pa or not pb:
        return 0.0
    corto, lungo = (pa, pb) if len(pa) <= len(pb) else (pb, pa)
    unito = " ".join(lungo)
    trovate = sum(1 for p in corto if p in lungo or (len(p) >= 4 and p in unito))
    return trovate / len(corto)


def km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def coppia(v):
    """LiftRadar scrive {"open": n, "total": n}; accettiamo anche nomi simili, per sicurezza."""
    if not isinstance(v, dict):
        return None, None
    aperti = next((v[k] for k in ("open", "open_count", "opened") if isinstance(v.get(k), (int, float))), None)
    totali = next((v[k] for k in ("total", "total_count", "count") if isinstance(v.get(k), (int, float))), None)
    return aperti, totali


def fonti(s):
    out = []
    det = s.get("source_details") or []
    if isinstance(det, dict):
        det = list(det.values())
    for d in det if isinstance(det, list) else []:
        if isinstance(d, dict) and d.get("url"):
            out.append({"name": d.get("name") or d.get("title") or re.sub(r"^https?://(www\.)?", "", d["url"]).split("/")[0],
                        "url": d["url"]})
    return out[:3]


def scarica():
    if os.path.exists(URL):  # per le prove in locale: LIFTRADAR_URL=percorso/di/un/file.json
        with open(URL, encoding="utf-8") as fh:
            return json.load(fh)
    req = urllib.request.Request(URL, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def abbina(nostre, loro):
    """Per ogni stazione LiftRadar cerca la nostra più adatta; ogni stazione viene usata una volta sola."""
    proposte = []
    for j, s in enumerate(loro):
        loc = s.get("location") or {}
        if loc.get("lat") is None or loc.get("lon") is None:
            continue
        nomi = [s.get("name") or ""] + [a for a in (s.get("aliases") or []) if isinstance(a, str)]
        for i, r in enumerate(nostre):
            if abs(r["lat"] - loc["lat"]) > 0.4 or abs(r["lon"] - loc["lon"]) > 0.5:
                continue
            d = km(r["lat"], r["lon"], loc["lat"], loc["lon"])
            if d > (35 if s.get("gruppo") else 20):
                continue
            sim = max(somiglianza(r["name"], n) for n in nomi)
            # nome quasi uguale entro 20 km, oppure nome simile e stazione vicina
            if s.get("gruppo"):
                ok = sim >= 0.99  # un comprensorio solo se il nome coincide
            else:
                ok = sim >= 0.99 or (sim >= 0.5 and d <= 10) or (sim > 0 and d <= 3)
            if ok:
                proposte.append((sim - d / 40.0, i, j, round(d, 1), round(sim, 2)))
    proposte.sort(reverse=True)
    usate_i, usate_j, abbinate = set(), set(), {}
    for _, i, j, d, sim in proposte:
        if i in usate_i or j in usate_j:
            continue
        usate_i.add(i); usate_j.add(j)
        abbinate[i] = (j, d, sim)
    return abbinate


def gruppi(loro):
    """I grandi comprensori (Ski amadé, Zillertal...) su LiftRadar sono divisi in più stazioni
    legate da `ski_region` o `linked_area`: li sommiamo per poterli abbinare al comprensorio intero."""
    insiemi = {}
    for s in loro:
        for campo in ("ski_region", "linked_area"):
            g = s.get(campo)
            if isinstance(g, str) and g:
                insiemi.setdefault((campo, g), []).append(s)
    out = []
    for (campo, g), membri in insiemi.items():
        if len(membri) < 2:
            continue
        pos = [m["location"] for m in membri if (m.get("location") or {}).get("lat") is not None]
        if not pos:
            continue
        tot = {"lifts": [0, 0], "slopes": [0, 0], "km": [0.0, 0.0]}
        completi = True
        for m in membri:
            lo, lt = coppia(m.get("lifts"))
            so, st = coppia(m.get("slopes"))
            if lo is None or lt is None:
                completi = False
            tot["lifts"][0] += lo or 0; tot["lifts"][1] += lt or 0
            tot["slopes"][0] += so or 0; tot["slopes"][1] += st or 0
            sl = m.get("slopes") if isinstance(m.get("slopes"), dict) else {}
            tot["km"][0] += sl.get("open_km") or 0; tot["km"][1] += sl.get("total_km") or 0
        if not completi:  # se manca il bollettino di una parte, la somma sarebbe sbagliata
            continue
        stati = {m.get("status") for m in membri}
        fonti_g = [f for m in membri for f in (m.get("source_details") or []) if isinstance(f, dict)]
        out.append({
            "id": g, "name": g.replace("-", " "), "country": membri[0].get("country"),
            "location": {"lat": sum(p["lat"] for p in pos) / len(pos), "lon": sum(p["lon"] for p in pos) / len(pos)},
            "status": "open" if "open" in stati else ("closed" if "closed" in stati else "no_report"),
            "checked_at": max((m.get("checked_at") or "") for m in membri) or None,
            "lifts": {"open": tot["lifts"][0], "total": tot["lifts"][1]},
            "slopes": {"open": tot["slopes"][0] or None, "total": tot["slopes"][1] or None,
                       "open_km": tot["km"][0] or None, "total_km": tot["km"][1] or None},
            "source_details": fonti_g[:3], "gruppo": True,
        })
    return out


def main():
    with open(os.path.join(DIR, "resorts.json"), encoding="utf-8") as fh:
        nostre = json.load(fh)["resorts"]
    try:
        dati = scarica()
    except Exception as e:  # se LiftRadar non risponde teniamo il file vecchio
        print("LiftRadar non raggiungibile:", e)
        return 0
    loro = (dati.get("resorts") or []) + gruppi(dati.get("resorts") or [])
    abbinate = abbina(nostre, loro)
    uscita = {}
    for i, (j, d, sim) in abbinate.items():
        s = loro[j]
        lo, lt = coppia(s.get("lifts"))
        so, st = coppia(s.get("slopes"))
        sl = s.get("slopes") if isinstance(s.get("slopes"), dict) else {}
        uscita[str(nostre[i]["id"])] = {
            "lr": s.get("name") if not s.get("gruppo") else None, "group": bool(s.get("gruppo")), "lrId": s.get("id"), "lrCc": s.get("country"),
            "status": s.get("status"), "checked": s.get("checked_at"),
            "liftsOpen": lo, "liftsTotal": lt, "runsOpen": so, "runsTotal": st,
            "kmOpen": sl.get("open_km"), "kmTotal": sl.get("total_km"),
            "src": fonti(s), "distKm": d, "nameMatch": sim,
        }
    out = {"source": "LiftRadar (liftradar.eu), CC BY 4.0, from the resorts' own reports",
           "generated": dati.get("generated_at"),
           "updated": datetime.now(timezone.utc).isoformat(timespec="minutes"),
           "matched": len(uscita), "liftradarResorts": len(loro), "lifts": uscita}
    with open(os.path.join(DIR, "lifts.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"abbinate {len(uscita)} stazioni su {len(loro)} di LiftRadar")
    return 0


if __name__ == "__main__":
    sys.exit(main())
