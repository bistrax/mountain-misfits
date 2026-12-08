"""Previsioni per le stazioni europee da MET Norway (Locationforecast 2.0, licenza CC BY 4.0).

Per ogni stazione chiede due punti: la cima (quota massima) e la base (quota minima).
Regole MET rispettate: User-Agent che identifica il sito, al massimo 10 richieste al secondo,
e il workflow gira ogni 3 ore (cache minima richiesta fuori dai paesi nordici).
Uscita: site/data/weather.json
"""
import json, os, time, urllib.request, urllib.error
from datetime import datetime, timezone

BASE = "https://api.met.no/weatherapi/locationforecast/2.0/compact"
UA = "MountainMisfits/1.0 github.com/bistrax/mountain-misfits"
DIR = os.path.join(os.path.dirname(__file__), "..", "site", "data")
LIMITE = int(os.environ.get("WEATHER_MAX_RESORTS", "300"))  # le più grandi per km di piste


def previsione(lat, lon, quota):
    url = f"{BASE}?lat={lat:.4f}&lon={lon:.4f}" + (f"&altitude={int(quota)}" if quota is not None else "")
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def riassunto(dati):
    """Per i prossimi 3 giorni: minima e massima, pioggia/neve in mm e neve stimata in cm."""
    giorni = {}
    for t in (dati.get("properties") or {}).get("timeseries", []):
        ora = t["time"][:10]
        d = t.get("data", {})
        temp = d.get("instant", {}).get("details", {}).get("air_temperature")
        prec = ((d.get("next_1_hours") or {}).get("details") or {}).get("precipitation_amount")
        g = giorni.setdefault(ora, {"tmin": None, "tmax": None, "mm": 0.0, "snowCm": 0.0, "hours": 0})
        if temp is not None:
            g["tmin"] = temp if g["tmin"] is None else min(g["tmin"], temp)
            g["tmax"] = temp if g["tmax"] is None else max(g["tmax"], temp)
        if prec is not None:
            g["hours"] += 1
            g["mm"] += prec
            if temp is not None and temp <= 0.5:
                g["snowCm"] += prec  # stima grossolana: 1 mm d'acqua ≈ 1 cm di neve fresca
    out = []
    for giorno in sorted(giorni)[:4]:
        g = giorni[giorno]
        if g["hours"] == 0:
            continue
        out.append({"date": giorno, "tmin": g["tmin"], "tmax": g["tmax"], "mm": round(g["mm"], 1), "snowCm": round(g["snowCm"])})
    return out[:3]


def main():
    with open(os.path.join(DIR, "resorts.json"), encoding="utf-8") as fh:
        resorts = json.load(fh)["resorts"][:LIMITE]
    meteo = {}
    for s in resorts:
        voce = {}
        for nome, quota in (("top", s.get("maxEl")), ("base", s.get("minEl"))):
            try:
                voce[nome] = riassunto(previsione(s["lat"], s["lon"], quota))
            except (urllib.error.URLError, TimeoutError, ValueError) as e:
                print("errore", s["name"], nome, e)
            time.sleep(0.15)
        if voce:
            meteo[str(s["id"])] = voce
    with open(os.path.join(DIR, "weather.json"), "w", encoding="utf-8") as fh:
        json.dump({"source": "MET Norway (CC BY 4.0)", "updated": datetime.now(timezone.utc).isoformat(timespec="minutes"), "weather": meteo}, fh, separators=(",", ":"))
    print(f"meteo per {len(meteo)} stazioni")


if __name__ == "__main__":
    main()
