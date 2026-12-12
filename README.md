# Let's Share! website

De website van de podcast **Let's Share!**, eerlijke antwoorden over samenwerken in Microsoft 365, met Marcel Croonen en Pieter Kops.

## Hoe het werkt

- `build.py` bouwt de site naar de map `_site`. Er is alleen Python nodig, zonder extra pakketten.
- Afleveringen komen automatisch uit de RSS-feed van Spotify for Creators (`feed_url` in `site.json`). Zolang die leeg is, toont de site "De eerste aflevering komt binnenkort". Lokaal testen met de voorbeelden uit `data/sample-episodes.json` kan met `SAMPLE_EPISODES=1 python3 build.py`. Een trailer (itunes:episodeType trailer) krijgt het label "Trailer".
- De GitHub Action in `.github/workflows/deploy.yml` bouwt en publiceert de site bij elke wijziging op `main` en elke nacht. Een nieuwe aflevering op Spotify staat dus de volgende ochtend vanzelf op de site.

## Zelf aanpassen

| Wat | Waar |
| --- | --- |
| Links naar Spotify, YouTube, Apple, LinkedIn | `site.json` → `links` |
| RSS-feed | `site.json` → `feed_url` |
| Vragenformulier (Microsoft Forms) | `site.json` → `question_form_url` (de link uit Forms → Verzamelen → Insluiten) |
| Bio's en LinkedIn van de hosts | `site.json` → `hosts` |
| Eigen domein | `site.json` → `domain`, bijvoorbeeld `letsshare.nl` |
| Meetups en events | `data/agenda.json` |

## Eenmalig instellen

1. **Settings → Pages → Build and deployment → Source:** kies **GitHub Actions**.
2. Eigen domein: zet de naam in `site.json` → `domain` en maak bij je registrar deze DNS-records aan:
   - vier `A`-records voor het hoofddomein (`@`): `185.199.108.153`, `185.199.109.153`, `185.199.110.153`, `185.199.111.153`
   - een `CNAME`-record voor `www` naar `mcroonen.github.io`
   Vul daarna het domein ook in bij **Settings → Pages → Custom domain** en zet **Enforce HTTPS** aan.

## Lokaal bekijken

```
python3 build.py
python3 -m http.server -d _site 8000
```
Open daarna http://localhost:8000.
