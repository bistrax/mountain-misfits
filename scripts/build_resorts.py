"""Scarica le stazioni sciistiche da OpenSkiMap e tiene quelle di tutto il mondo con piste da discesa.

Uscita: site/data/resorts.json
Dati: OpenSkiMap / OpenStreetMap, licenza ODbL (attribuzione obbligatoria, vedi il piè di pagina del sito).
"""
import json, math, os, re, sys, urllib.request

URL = os.environ.get("OPENSKIMAP_URL", "https://tiles.openskimap.org/geojson/ski_areas.geojson")
OUT = os.path.join(os.path.dirname(__file__), "..", "site", "data", "resorts.json")
UA = "MountainMisfits/1.0 (github.com/bistrax/mountain-misfits)"
# tutto il mondo; per tornare a una zona sola: RESORTS_BBOX="lon_min,lon_max,lat_min,lat_max" (Europa: -25,60,34,72)
LON_MIN, LON_MAX, LAT_MIN, LAT_MAX = [float(x) for x in os.environ.get("RESORTS_BBOX", "-180,180,-90,90").split(",")]


# Stazioni di confine che OpenSkiMap assegna al paese vicino: nome -> (paese, sigla, regione).
# Controllate il 10 dicembre 2026 con LiftRadar e con il sito della stazione.
CORREZIONI = {
    "Kaunertaler Gletscher": ("Austria", "AT", "Tyrol"),
    "Nassfeld, Mokrine": ("Austria", "AT", "Carinthia"),
    "Hochficht-Böhmerwald": ("Austria", "AT", "Upper Austria"),
    "Zinkenlifte – Dürrnberg (Hallein)": ("Austria", "AT", "Salzburg"),
    "Avoriaz": ("France", "FR", "Haute-Savoie"),
    "Les Rousses": ("France", "FR", "Jura"),
    "Claviere": ("Italy", "IT", "Turin"),
    "Riksgränsen": ("Sweden", "SE", "Norrbotten"),
    "Skiresort Černá Hora-Pec": ("Czechia", "CZ", "Hradec Králové"),
    "Skiareál Špindlerův Mlýn - Medvědín": ("Czechia", "CZ", "Hradec Králové"),
    "Deštné v Orlických horách": ("Czechia", "CZ", "Hradec Králové"),
    "Zadní Telnice": ("Czechia", "CZ", "Ústecký"),
    "Kohútka": ("Czechia", "CZ", "Zlín"),
    "Soszów": ("Poland", "PL", "Silesian Voivodeship"),
    "Stożek": ("Poland", "PL", "Silesian Voivodeship"),
    "Macesnovc Rateče": ("Slovenia", "SI", "Upper Carniola"),
    "Sella Nevea - Kanin, Sella Nevea - Canin, Kanin - Sella Nevea": ("Italy", "IT", "Udine"),
    "Norefjell": ("Norway", "NO", "Buskerud"),
    "Les Deux Alpes": ("France", "FR", "Isère"),
}
DOMINI = "at it ch de fr cz pl sk si se no fi es ad ro bg hr hu rs li gr".split()


def correggi_paesi(stazioni):
    """Applica le correzioni e segnala nel registro i casi nuovi: sito con dominio di un altro paese."""
    for s in stazioni:
        if s["name"] in CORREZIONI:
            s["country"], s["cc"], s["region"] = CORREZIONI[s["name"]]
        m = re.match(r"https?://[^/]*\.([a-z]{2})(?:[/:]|$)", s.get("website") or "")
        if m and m[1] in DOMINI and m[1].upper() != s["cc"]:
            print("paese da controllare:", s["name"], s["cc"], s["website"])


def centro(geom):
    pts = []
    def raccogli(c):
        if isinstance(c, (list, tuple)) and c and isinstance(c[0], (int, float)):
            pts.append(c)
        elif isinstance(c, (list, tuple)):
            for x in c:
                raccogli(x)
    raccogli((geom or {}).get("coordinates"))
    if not pts:
        return None
    return [sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)]


def km(d, *chiavi):
    for k in chiavi:
        d = (d or {}).get(k)
    return round(d, 1) if isinstance(d, (int, float)) else 0


def main():
    req = urllib.request.Request(URL, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=300) as r:
        dati = json.load(r)
    primo = (dati.get("features") or [{}])[0].get("properties") or {}
    print("campi:", sorted(primo.keys()), "| location:", json.dumps(primo.get("location") or primo.get("places"))[:400])
    stazioni = []
    for f in dati.get("features", []):
        p = f.get("properties") or {}
        if "downhill" not in (p.get("activities") or []):
            continue
        if p.get("status") not in (None, "operating"):
            continue
        nome = p.get("name")
        c = centro(f.get("geometry"))
        if not nome or not c or not (LON_MIN <= c[0] <= LON_MAX and LAT_MIN <= c[1] <= LAT_MAX):
            continue
        loc = p.get("location") or ((p.get("places") or [{}])[0]) or {}
        if not isinstance(loc, dict):
            loc = {}
        en = ((loc.get("localized") or {}).get("en") or {})
        st = p.get("statistics") or {}
        diff = ((((st.get("runs") or {}).get("byActivity") or {}).get("downhill") or {}).get("byDifficulty") or {})
        piste = {k: km(diff, k, "lengthInKm") for k in ("novice", "easy", "intermediate", "advanced", "expert", "freeride", "other")}
        impianti = 0
        for t in ((st.get("lifts") or {}).get("byType") or {}).values():
            impianti += (t or {}).get("count", 0) or 0
        lo, hi = st.get("minElevation"), st.get("maxElevation")
        stazioni.append({
            "id": p.get("id") or f.get("id"),
            "name": nome,
            "country": en.get("country") or loc.get("iso3166_1Alpha2") or "",
            "cc": loc.get("iso3166_1Alpha2") or "",
            "region": en.get("region") or "",
            "lon": round(c[0], 4), "lat": round(c[1], 4),
            "minEl": round(lo) if isinstance(lo, (int, float)) else None,
            "maxEl": round(hi) if isinstance(hi, (int, float)) else None,
            "runsKm": piste,
            "totalKm": round(sum(piste.values()), 1),
            "lifts": impianti,
            "website": (p.get("websites") or [None])[0],
            "wikidata": p.get("wikidataID") or None,
        })
    correggi_paesi(stazioni)
    stazioni.sort(key=lambda s: -s["totalKm"])
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump({"source": "OpenSkiMap / OpenStreetMap (ODbL)", "count": len(stazioni), "resorts": stazioni}, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(stazioni)} stazioni salvate")


if __name__ == "__main__":
    sys.exit(main())
