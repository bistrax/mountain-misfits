"""Previsioni per le stazioni sciistiche di tutto il mondo da MET Norway (Locationforecast 2.0, licenza CC BY 4.0).

Per ogni stazione chiede tre punti: la cima (quota massima), la base delle piste (quota minima)
e il paese (towns.json, alla quota del modello del terreno di MET Norway, scartato se non credibile).
Per il dato "adesso" salva le prossime ORE ore: è la pagina a scegliere l'ora giusta quando la apri,
così il valore non resta fermo all'ora dell'ultimo aggiornamento (che GitHub a volte fa partire in ritardo).
I giorni sono quelli dell'ora locale della stazione (fuso stimato dalla longitudine), non quelli UTC.
Regole MET rispettate: User-Agent che identifica il sito, al massimo 10 richieste al secondo,
e il workflow gira ogni 3 ore (cache minima richiesta fuori dai paesi nordici).
Uscita: site/data/weather.json
"""
import json, os, threading, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

BASE = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
UA = "MountainMisfits/1.0 github.com/bistrax/mountain-misfits"
DIR = os.path.join(os.path.dirname(__file__), "..", "site", "data")
LIMITE = int(os.environ.get("WEATHER_MAX_RESORTS", "0"))  # 0 = tutte le stazioni
RITMO = 8.0  # richieste al secondo in totale, sotto il limite di MET Norway
_lock = threading.Lock()
_prossima = [0.0]


def aspetta_turno():
    with _lock:
        ora = time.monotonic()
        t = max(ora, _prossima[0])
        _prossima[0] = t + 1.0 / RITMO
    time.sleep(max(0.0, t - time.monotonic()))


def previsione(lat, lon, quota):
    url = f"{BASE}?lat={lat:.4f}&lon={lon:.4f}" + (f"&altitude={int(quota)}" if quota is not None else "")
    for tentativo in range(3):
        aspetta_turno()
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or tentativo == 2:
                raise
            time.sleep(5 * (tentativo + 1))


ORE = int(os.environ.get("WEATHER_HOURS", "10"))  # ore salvate ora per ora: coprono il ritardo degli aggiornamenti


def ore(dati):
    """Le prossime ORE ore, una per una: temperatura, umidità, vento, cielo. La pagina mostra l'ora attuale."""
    ts = (dati.get("properties") or {}).get("timeseries", [])[:ORE]
    if not ts:
        return None
    out = {"t0": ts[0].get("time"), "t": [], "rh": [], "w": [], "sky": []}
    for x in ts:
        d = x.get("data", {})
        det = d.get("instant", {}).get("details", {})
        sym = (((d.get("next_1_hours") or d.get("next_6_hours") or {}).get("summary") or {}).get("symbol_code") or "")
        t, rh, w = det.get("air_temperature"), det.get("relative_humidity"), det.get("wind_speed")
        out["t"].append(round(t, 1) if t is not None else None)
        out["rh"].append(round(rh) if rh is not None else None)
        out["w"].append(round(w * 3.6) if w is not None else None)
        out["sky"].append(sym.split("_")[0])
    return out


def quota(dati):
    c = (dati.get("geometry") or {}).get("coordinates") or []
    return round(c[2]) if len(c) > 2 and c[2] is not None else None


def riassunto(dati, fuso=0):
    """Per i prossimi 3 giorni (ora locale): minima e massima, pioggia/neve in mm e neve stimata in cm."""
    giorni = {}
    for t in (dati.get("properties") or {}).get("timeseries", []):
        ora = (datetime.fromisoformat(t["time"].replace("Z", "+00:00")) + timedelta(hours=fuso)).date().isoformat()
        d = t.get("data", {})
        temp = d.get("instant", {}).get("details", {}).get("air_temperature")
        prec = ((d.get("next_1_hours") or {}).get("details") or {}).get("precipitation_amount")
        det = d.get("instant", {}).get("details", {})
        g = giorni.setdefault(ora, {"tmin": None, "tmax": None, "mm": 0.0, "snowCm": 0.0, "rainMm": 0.0, "hours": 0, "rh": [], "wind": 0})
        if det.get("relative_humidity") is not None:
            g["rh"].append(det["relative_humidity"])
        if det.get("wind_speed") is not None:
            g["wind"] = max(g["wind"], det["wind_speed"] * 3.6)
        if temp is not None:
            g["tmin"] = temp if g["tmin"] is None else min(g["tmin"], temp)
            g["tmax"] = temp if g["tmax"] is None else max(g["tmax"], temp)
        if prec is not None:
            g["hours"] += 1
            g["mm"] += prec
            if temp is not None and temp <= 0.5:
                g["snowCm"] += prec  # stima grossolana: 1 mm d'acqua ≈ 1 cm di neve fresca
            else:
                g["rainMm"] += prec
    out = []
    for giorno in sorted(giorni)[:4]:
        g = giorni[giorno]
        if g["hours"] == 0:
            continue
        out.append({"date": giorno, "tmin": round(g["tmin"], 1) if g["tmin"] is not None else None, "tmax": round(g["tmax"], 1) if g["tmax"] is not None else None, "mm": round(g["mm"], 1),
                    "snowCm": round(g["snowCm"]), "rainMm": round(g["rainMm"], 1),
                    "rh": round(sum(g["rh"]) / len(g["rh"])) if g["rh"] else None, "windMax": round(g["wind"])})
    return out[:3]


def una(s, paese=None):
    voce, alt = {}, {}
    fuso = round(s["lon"] / 15)  # fuso orario stimato: basta per dividere i giorni
    punti = [("top", s["lat"], s["lon"], s.get("maxEl")), ("base", s["lat"], s["lon"], s.get("minEl"))]
    if paese:
        punti.append(("town", paese["lat"], paese["lon"], None))  # quota del terreno secondo MET Norway
    for nome, lat, lon, q in punti:
        try:
            dati = previsione(lat, lon, q)
            a = q if q is not None else quota(dati)
            if nome == "town":
                basso = (s.get("minEl") or -1000) - 300
                alto = s.get("maxEl") or 9000
                if a is None or not (basso <= a <= alto):
                    print("paese scartato", s["name"], paese["name"], a)
                    continue
                voce["townName"] = paese["name"]
            voce[nome] = riassunto(dati, fuso)
            voce[nome + "H"] = ore(dati)
            alt[nome] = a
        except (urllib.error.URLError, TimeoutError, ValueError, OSError) as e:
            print("errore", s["name"], nome, e)
    if alt:
        voce["alt"] = alt
    return str(s["id"]), voce


def main():
    with open(os.path.join(DIR, "resorts.json"), encoding="utf-8") as fh:
        resorts = json.load(fh)["resorts"]
    if LIMITE:
        resorts = resorts[:LIMITE]
    paesi = {}
    p = os.path.join(DIR, "towns.json")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as fh:
            paesi = json.load(fh).get("towns", {})
    meteo = {}
    with ThreadPoolExecutor(max_workers=8) as ex:
        for rid, voce in ex.map(lambda s: una(s, paesi.get(str(s["id"]))), resorts):
            if voce:
                meteo[rid] = voce
    with open(os.path.join(DIR, "weather.json"), "w", encoding="utf-8") as fh:
        json.dump({"source": "MET Norway (CC BY 4.0)", "updated": datetime.now(timezone.utc).isoformat(timespec="minutes"), "weather": meteo}, fh, separators=(",", ":"))
    print(f"meteo per {len(meteo)} stazioni")


if __name__ == "__main__":
    main()
