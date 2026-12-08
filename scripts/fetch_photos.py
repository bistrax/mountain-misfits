"""Foto vere delle stazioni: immagine principale (P18) della voce Wikidata collegata da OpenSkiMap,
presa da Wikimedia Commons con autore e licenza. Le stazioni senza foto restano senza: niente immagini inventate.

Uscita: site/data/photos.json  {id stazione: {src, page, author, license, licenseUrl}}
"""
import json, os, re, sys, time, urllib.parse, urllib.request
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

    file_di = {}
    q = list(per_q)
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
