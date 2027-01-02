# Basi musicali del Pow Alert

Scelte da Luca il 2 gennaio 2027. Musica originale. La dubstep è tutta sintetizzata. La punk usa note registrate di chitarra e basso elettrico della raccolta tonejs-instruments (https://github.com/nbrosowsky/tonejs-instruments), licenza CC BY 3.0 (https://creativecommons.org/licenses/by/3.0/), modificate: la fonte va citata.

Si alternano una settimana ciascuna:

| Settimana ISO (`date +%V`) | File | Giovedì |
| --- | --- | --- |
| dispari | `pow-alert-dubstep.flac` | 7 e 21 gennaio 2027, ... |
| pari | `pow-alert-punk.flac` | 14 e 28 gennaio 2027, ... |

## Citazione obbligatoria (solo settimane punk)

Come ultima riga della didascalia, SOTTO gli hashtag (scelta di Luca), aggiungere:

```
Guitar & bass samples: tonejs-instruments, CC BY 3.0 (edited)
```

Con la dubstep non serve.

## Come montarle

La base dura 14,3 secondi e non si taglia, non si rallenta e non si sfuma. È il video che segue la musica:

| Da | A | Immagine |
| --- | --- | --- |
| 0,0 | 1,6 | apertura: il dato più forte, enorme |
| 1,6 | 8,2 | le 6 stazioni, 1,1 secondi ciascuna (cambio a 1,6 2,7 3,8 4,9 6,0 7,1) |
| 8,2 | 10,1 | dry zone |
| 10,1 | 11,9 | avviso valanghe |
| 11,9 | 14,3 | domanda finale |

```
ffmpeg -i video.mp4 -i musica/FILE.flac -map 0:v -map 1:a -c:v copy -c:a aac -b:a 320k -aac_coder fast -shortest reel.mp4
```

Dopo il montaggio controllare con `ffmpeg -i reel.mp4 -af ebur128=peak=true -f null -`: circa -14 LUFS e picco sotto 0. Il mix è già pronto per gli altoparlanti dei telefoni: niente equalizzazione e niente loudnorm.
