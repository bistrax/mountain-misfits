# Mountain Misfits · Snow Map World

Pagina con tutte le stazioni sciistiche del mondo, le loro piste e la neve prevista nei prossimi 3 giorni.
Sito statico su GitHub Pages, aggiornato da solo con GitHub Actions. Costo: zero.

## Da dove vengono i dati

- **Stazioni, piste, impianti, quote:** OpenSkiMap, basato su OpenStreetMap, licenza ODbL. Copertura variabile:
  le Alpi sono mappate meglio dell'Appennino.
- **Meteo:** MET Norway, Locationforecast 2.0, licenza CC BY 4.0, uso commerciale permesso.
  Tre punti per stazione, ognuno con la sua quota scritta sul sito: cima, fondo delle piste e paese.
  Il dato "adesso" è quello dell'ora in cui si apre la pagina (salviamo le prossime 10 ore a ogni aggiornamento).
  I giorni sono in ora locale (fuso stimato dalla longitudine). MET corregge la temperatura per la quota con un
  valore fisso: con l'inversione termica può sbagliare di qualche grado. La neve in cm è una stima
  (precipitazione con temperatura sotto 0,5 °C), alla quota della cima.
- **Paesi:** OpenStreetMap via Overpass (ODbL), `scripts/find_towns.py`: il paese col nome della stazione,
  altrimenti il più vicino entro 6 km. Quota dal modello del terreno di MET; scartato se non credibile.
- **Impianti e piste aperti oggi:** LiftRadar (liftradar.eu), licenza CC BY 4.0, raccolti dai bollettini delle stazioni
  (aggiornati da loro due volte al giorno). Copre circa 1000 stazioni in 17 paesi: le altre mostrano "no live report".
  Abbinamento alle stazioni OpenSkiMap per distanza e nome; se non è sicuro, niente dato.
  Per un uso commerciale LiftRadar chiede di scrivergli (miron [at] liftradar.eu) e di controllare i termini delle stazioni.

## Come gira

`.github/workflows/update.yml`:
- ogni lunedì `scripts/build_resorts.py` riscarica le stazioni e salva `site/data/resorts.json` nel repository,
  poi `scripts/find_towns.py` cerca il paese di ogni stazione (`site/data/towns.json`);
- ogni 3 ore `scripts/fetch_weather.py` e `scripts/fetch_lifts.py` scaricano il meteo di tutte le stazioni
  (variabile `WEATHER_MAX_RESORTS` per limitarle alle più grandi) e gli impianti aperti, poi ripubblicano il sito.

## Da fare una volta (Luca)

1. Leggere e accettare i termini d'uso di MET Norway: https://docs.api.met.no/doc/TermsOfService
2. Settings › Pages › Source: **GitHub Actions**.
3. Actions › "Aggiorna dati e pubblica" › **Run workflow** per il primo aggiornamento.

## Prova in locale

```
python scripts/build_resorts.py
python scripts/fetch_weather.py
cd site && python -m http.server 8000
```
