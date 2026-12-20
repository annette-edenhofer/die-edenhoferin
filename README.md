# Die Edenhoferin – Website

Website des Podcasts **„Die Edenhoferin – Glaube, Liebe, Hoffnung aus Berlin“** von Prof. Dr. Annette Edenhofer: Gespräche über Kirche, Gesellschaft und Politik aus katholischer Perspektive.

**Zur Website:** <https://annette-edenhofer.github.io/die-edenhoferin/>

Das Repository enthält den Quelltext einer statischen Website. Folgen und Shownotes kommen automatisch aus dem Spotify-Feed, alle übrigen Inhalte werden im Browser über [Pages CMS](https://pagescms.org) gepflegt. Gehostet wird auf GitHub Pages.

## So funktioniert es

```
Spotify for Creators ──(RSS-Feed, alle 4 Stunden)──► scripts/sync_feed.py ──► content/folgen/*.md
                                                                                   │
Pages CMS (Redaktion im Browser) ──(speichert als Commit)──► content/… ────────────┤
                                                                                   ▼
                                                         scripts/build.py ──► _site/ ──► GitHub Pages
```

- **Neue Folgen** erscheinen spätestens vier Stunden nach der Veröffentlichung bei Spotify auf der Website; im Redaktionssystem lässt sich der Abgleich auch sofort anstoßen.
- **Shownotes** werden beim Import vereinheitlicht (`scripts/shownotes.py`): Überschriften, Literaturliste und Abrufhinweis sind einheitlich gesetzt, lange Adressen erscheinen als Name der Website.
- **Archiv und Themen:** Das Archiv (`/folgen/`) ordnet die Folgen nach Jahr, mit Themenfilter und Volltextsuche (auch in den Shownotes). Die Seite `/folgen/themen/` zeigt sie nach Themen.
- **Redaktionelle Änderungen bleiben erhalten:** Wurde eine Folge im Redaktionssystem bearbeitet, überschreibt der Abgleich mit Spotify sie nicht mehr.

## Lokal ansehen

Voraussetzung ist Python 3 (unter Windows `py` statt `python3`).

```
python3 -m pip install -r requirements.txt
python3 scripts/sync_feed.py          # holt den Feed (oder: --datei rss.xml)
python3 scripts/build.py --vorschau   # baut nach _site/
```

Anschließend `_site/index.html` im Browser öffnen.

## Verzeichnisse

| Pfad                            | Inhalt                                                          |
| ------------------------------- | --------------------------------------------------------------- |
| `content/folgen/`               | eine Datei je Folge (Titel, Gast, Datum, Audio, Shownotes)      |
| `content/themen/`               | Themen (Name, Reihenfolge, Kurzbeschreibung)                    |
| `content/seiten/`               | Über den Podcast, Kontakt, Impressum, Datenschutz               |
| `content/hinweise/`             | Ankündigungen für die Startseite                                |
| `content/einstellungen.yml`     | Name, Leitsatz, Links zu Spotify und Apple Podcasts             |
| `public/bilder/`                | hochgeladene Bilder                                             |
| `templates/`, `static/`         | Gestaltung (HTML-Vorlagen, CSS, Schriften, Audio-Player)        |
| `scripts/`                      | Feed-Abgleich, Shownotes-Umwandlung, Seitenbau                  |
| `.pages.yml`                    | Konfiguration des Redaktionssystems                             |
| `.github/workflows/website.yml` | Automatik: abgleichen, bauen, veröffentlichen                   |

## Betrieb

- GitHub pausiert zeitgesteuerte Abläufe in öffentlichen Repositories nach 60 Tagen ohne Änderung. Neue Folgen zählen als Änderung; falls der Ablauf doch pausiert wurde, lässt er sich unter *Actions* wieder einschalten.
- Eine Folge verschwindet nur dann von der Website, wenn sie im Redaktionssystem ausgeblendet wird. Wird sie bei Spotify gelöscht, bleibt sie ohne funktionierendes Audio stehen.

## Schriften und Datenschutz

Die Schriften liegen auf der Website selbst (Newsreader und Saira Semi Condensed, jeweils unter der SIL Open Font License). Die Website setzt keine Cookies und verwendet kein Tracking. Die Audiodatei wird erst beim Klick auf „Abspielen“ von Spotify geladen.
