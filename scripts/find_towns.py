"""Il paese di ogni stazione: la località abitata (OpenStreetMap, place=town/village/hamlet) più adatta vicino alla stazione.

Serve per dare il meteo alla quota del paese, che è quella che la gente confronta con le app meteo.
Scelta: prima un paese che ha una parola del nome in comune con la stazione (es. "Les Deux Alpes"),
altrimenti la town o il village più vicino. Le frazioni (hamlet) valgono solo se il nome combacia.
Se non c'è niente entro 6 km, la stazione resta senza paese: niente dati inventati.
La quota non si prende qui: la dà MET Norway con il suo modello del terreno, e fetch_weather.py
scarta il paese se la quota non è credibile (più di 300 m sotto la base delle piste o sopra la cima).

Uscita: site/data/towns.json  {id stazione: {name, lat, lon, place}}
Dati: OpenStreetMap via Overpass API, licenza ODbL.
"""
import json, math, os, re, time, urllib.parse, urllib.request

DIR = os.path.join(os.path.dirname(__file__), "..", "site", "data")
UA = "MountainMisfits/1.0 (github.com/bistrax/mountain-misfits)"
OVERPASS = os.environ.get("OVERPASS_URL", "https://overpass-api.de/api/interpreter")
RAGGIO = 6000  # metri dal centro della stazione
LOTTO = 40     # stazioni per richiesta
RANGO = {"town": 3, "village": 2, "hamlet": 1}
VUOTE = {"ski", "skigebiet", "station", "resort", "area", "domaine", "skiable", "skiarena", "lifts", "monte",
         "mont", "mount", "mountain", "valley", "valle", "center", "centre", "snow", "park", "sport", "sports",
         "les", "le", "la", "di", "del", "della", "san", "saint", "sankt"}


def parole(t):
    return {w for w in re.findall(r"\w{3,}", (t or "").lower()) if w not in VUOTE}


def distanza(lat1, lon1, lat2, lon2):
    x = math.radians(lon2 - lon1) * math.cos(math.radians((lat1 + lat2) / 2))
    y = math.radians(lat2 - lat1)
    return 6371.0 * math.hypot(x, y)


def chiedi(lotto):
    pezzi = "".join(f'node(around:{RAGGIO},{s["lat"]},{s["lon"]})[place~"^(town|village|hamlet)$"][name];' for s in lotto)
    q = f"[out:json][timeout:120];({pezzi});out;"
    data = urllib.parse.urlencode({"data": q}).encode()
    for tentativo in range(4):
        try:
            req = urllib.request.Request(OVERPASS, data=data, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.load(r).get("elements", [])
        except Exception as e:
            print("riprovo:", e)
            time.sleep(20 * (tentativo + 1))
    return None


def scegli(s, luoghi):
    nome = parole(s["name"])
    migliore, punti_migliori = None, None
    for p in luoghi:
        tag = p.get("tags") or {}
        tipo = tag.get("place")
        d = distanza(s["lat"], s["lon"], p["lat"], p["lon"])
        if d > RAGGIO / 1000 or tipo not in RANGO:
            continue
        nomi = " ".join(v for k, v in tag.items() if k == "name" or k.startswith("name:"))
        combacia = bool(nome & parole(nomi))
        if tipo == "hamlet" and not combacia:
            continue
        punti = (1 if combacia else 0, RANGO[tipo], -d)
        if punti_migliori is None or punti > punti_migliori:
            migliore, punti_migliori = p, punti
    if not migliore:
        return None
    tag = migliore["tags"]
    return {"name": tag.get("name:en") or tag.get("name"), "lat": round(migliore["lat"], 4),
            "lon": round(migliore["lon"], 4), "place": tag.get("place")}


def main():
    resorts = json.load(open(os.path.join(DIR, "resorts.json"), encoding="utf-8"))["resorts"]
    percorso = os.path.join(DIR, "towns.json")
    prima = {}
    if os.path.exists(percorso):
        prima = json.load(open(percorso, encoding="utf-8")).get("towns", {})
    paesi, falliti = {}, 0
    for i in range(0, len(resorts), LOTTO):
        lotto = resorts[i:i + LOTTO]
        luoghi = chiedi(lotto)
        if luoghi is None:  # Overpass non risponde: tengo i paesi della settimana scorsa
            falliti += 1
            for s in lotto:
                if str(s["id"]) in prima:
                    paesi[str(s["id"])] = prima[str(s["id"])]
            continue
        for s in lotto:
            p = scegli(s, luoghi)
            if p:
                paesi[str(s["id"])] = p
        time.sleep(2)
    with open(percorso, "w", encoding="utf-8") as fh:
        json.dump({"source": "OpenStreetMap (ODbL) via Overpass", "towns": paesi}, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"paese trovato per {len(paesi)} stazioni su {len(resorts)}; lotti non riusciti: {falliti}")


if __name__ == "__main__":
    main()
