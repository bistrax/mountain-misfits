"""Foto vere delle stazioni: immagine principale (P18) della voce Wikidata collegata da OpenSkiMap,
presa da Wikimedia Commons con autore e licenza. Le stazioni senza foto restano senza: niente immagini inventate.

Uscita: site/data/photos.json  {id stazione: {src, page, author, license, licenseUrl}}
"""
import json, math, os, re, sys, time, urllib.parse, urllib.request
from html import unescape

BASE = os.path.join(os.path.dirname(__file__), "..", "site", "data")
UA = "MountainMisfits/1.0 (github.com/bistrax/mountain-misfits)"
# licenze che permettono il riuso con attribuzione
OK = re.compile(r"^(cc0|public domain|pd|cc by(-sa)? [0-9.]+|cc by(-sa)?)", re.I)


def get(api, params):
    url = api + "?" + urllib.parse.urlencode(dict(params, format="json"))
    for tentativo in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as e:
            print("riprovo:", e)
            time.sleep(5 * (tentativo + 1))
    return {}


def testo(html):
    return unescape(re.sub(r"<[^>]+>", "", html or "")).strip()


def main():
    resorts = json.load(open(os.path.join(BASE, "resorts.json"), encoding="utf-8"))["resorts"]
    per_q = {}
    for r in resorts:
        if r.get("wikidata"):
            per_q.setdefault(r["wikidata"], []).append(str(r["id"]))
    print(len(per_q), "stazioni con voce Wikidata")

    # stazioni senza voce collegata: cerco le voci "stazione sciistica" con foto vicine e con il nome compatibile
    sparql = """SELECT ?item ?label ?img ?coord WHERE {
      ?item wdt:P31/wdt:P279* wd:Q130003; wdt:P18 ?img; wdt:P625 ?coord.
      SERVICE wikibase:box { ?item wdt:P625 ?coord.
        bd:serviceParam wikibase:cornerSouthWest "Point(-25 34)"^^geo:wktLiteral.
        bd:serviceParam wikibase:cornerNorthEast "Point(60 72)"^^geo:wktLiteral. }
      ?item rdfs:label ?label. FILTER(LANG(?label) IN ("en","de","fr","it","es","sl","cs","pl","sk","no","sv","fi"))
    }"""
    d = get("https://query.wikidata.org/sparql", {"query": sparql})
    cand = {}
    for b in ((d.get("results") or {}).get("bindings") or []):
        m = re.match(r"Point\(([-0-9.e]+) ([-0-9.e]+)\)", b["coord"]["value"])
        if not m:
            continue
        qid = b["item"]["value"].rsplit("/", 1)[1]
        c = cand.setdefault(qid, {"lon": float(m.group(1)), "lat": float(m.group(2)), "img": b["img"]["value"], "names": set()})
        c["names"].add(b["label"]["value"])
    print(len(cand), "voci di stazioni sciistiche europee con foto")

    def parole(t):
        return {w for w in re.findall(r"\w{4,}", t.lower()) if w not in {"ski", "skigebiet", "station", "resort", "area", "domaine", "skiable", "skiarena", "lifts"}}

    gia = {rid for v in per_q.values() for rid in v}
    abbinate = 0
    for r in resorts:
        rid = str(r["id"])
        if rid in gia:
            continue
        pr = parole(r["name"])
        migliore = None
        for qid, c in cand.items():
            dlat = (c["lat"] - r["lat"]) * 111
            dlon = (c["lon"] - r["lon"]) * 111 * math.cos(math.radians(r["lat"]))
            dist = math.hypot(dlat, dlon)
            if dist > 15:
                continue
            nome_ok = any(pr & parole(n) for n in c["names"])
            if (nome_ok and dist <= 15) or dist <= 1.5:
                if not migliore or dist < migliore[0]:
                    migliore = (dist, qid)
        if migliore:
            qid = migliore[1]
            per_q.setdefault(qid, []).append(rid)
            abbinate += 1
    print(abbinate, "stazioni abbinate per nome e posizione")

    file_di = {}
    for qid, c in cand.items():
        if qid in per_q:
            file_di[qid] = urllib.parse.unquote(c["img"].rsplit("/", 1)[1])
    q = [x for x in per_q if x not in file_di]
    for i in range(0, len(q), 50):
        d = get("https://www.wikidata.org/w/api.php", {"action": "wbgetentities", "ids": "|".join(q[i:i + 50]), "props": "claims"})
        for qid, ent in (d.get("entities") or {}).items():
            for c in ((ent.get("claims") or {}).get("P18") or []):
                v = ((c.get("mainsnak") or {}).get("datavalue") or {}).get("value")
                if v:
                    file_di[qid] = v
                    break
        time.sleep(1)
    print(len(file_di), "voci con immagine")

    info = {}
    nomi = sorted(set(file_di.values()))
    for i in range(0, len(nomi), 50):
        d = get("https://commons.wikimedia.org/w/api.php", {
            "action": "query", "titles": "|".join("File:" + n for n in nomi[i:i + 50]),
            "prop": "imageinfo", "iiprop": "url|extmetadata", "iiurlwidth": 640})
        norm = {x["to"]: x["from"] for x in (d.get("query") or {}).get("normalized", [])}
        for pg in ((d.get("query") or {}).get("pages") or {}).values():
            ii = (pg.get("imageinfo") or [None])[0]
            if not ii:
                continue
            m = ii.get("extmetadata") or {}
            lic = testo((m.get("LicenseShortName") or {}).get("value"))
            if not OK.match(lic):
                continue
            titolo = norm.get(pg["title"], pg["title"])
            info[titolo.split(":", 1)[1].replace("_", " ")] = {
                "src": ii.get("thumburl") or ii.get("url"),
                "page": ii.get("descriptionurl"),
                "author": testo((m.get("Artist") or {}).get("value"))[:80] or "unknown",
                "license": lic,
                "licenseUrl": testo((m.get("LicenseUrl") or {}).get("value")) or None,
            }
        time.sleep(1)

    foto = {}
    for qid, nome in file_di.items():
        f = info.get(nome.replace("_", " "))
        if f:
            for rid in per_q[qid]:
                foto[rid] = f
    with open(os.path.join(BASE, "photos.json"), "w", encoding="utf-8") as fh:
        json.dump({"source": "Wikidata + Wikimedia Commons", "photos": foto}, fh, ensure_ascii=False, separators=(",", ":"))
    print(len(foto), "stazioni con foto salvate")


if __name__ == "__main__":
    sys.exit(main())
