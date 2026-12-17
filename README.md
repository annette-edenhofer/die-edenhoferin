# Website „Die Edenhoferin"

Statische Website für den Podcast von Annette Edenhofer. Folgen und Shownotes kommen automatisch aus dem Spotify-Feed; alles andere lässt sich im Browser über [Pages CMS](https://pagescms.org) bearbeiten. Hosting auf GitHub Pages, ohne laufende Kosten außer der Domain.

## So funktioniert es

```
Spotify for Creators ──(RSS-Feed, alle 4 Stunden)──► scripts/sync_feed.py ──► content/folgen/*.md
                                                                                   │
Pages CMS (Annette, im Browser) ──(speichert als Commit)──► content/…  ────────────┤
                                                                                   ▼
                                                         scripts/build.py ──► _site/ ──► GitHub Pages
```

- **Annette ändert nichts an ihrem Ablauf.** Sie lädt Folgen wie bisher bei Spotify hoch; spätestens vier Stunden später steht die Folge auf der Website (sofort, wenn sie im Redaktionssystem auf „Neue Folgen jetzt von Spotify holen" klickt).
- **Shownotes werden beim Import vereinheitlicht** (`scripts/shownotes.py`): Die drei Formate aus dem Feed (Semikolon-Listen bis 2024, fett gesetzte Zwischenüberschriften, HTML-Listen seit Herbst 2024) werden zu Überschrift, Literaturliste und Abrufhinweis. Lange Adressen erscheinen als Name der Website („katholisch.de"). In Spotify ändert sich nichts.
- **Ordnen nach Datum oder Thema.** Das Archiv (`/folgen/`) zeigt die Folgen nach Jahren, wahlweise neueste oder älteste zuerst, mit Themenfilter und Volltextsuche (auch in den Shownotes). `/folgen/themen/` zeigt sie nach Themen. Die Themen liegen in `content/themen/` und sind im Redaktionssystem bearbeitbar; jede Folge verweist im Feld `themen` auf ein oder mehrere davon. Die erste Zuordnung der 76 Folgen ist ein Vorschlag nach Titeln und Shownotes. Neue Folgen kommen ohne Thema und stehen bis zur Zuordnung unter „Weitere Gespräche".
- **Kurzbeschreibungen** (`beschreibung` im Vorspann jeder Folge) stehen unter dem Titel, auf der Startseite und in der Seitenbeschreibung für Suchmaschinen. Spotify hat keine eigenen Kurzbeschreibungen (das Beschreibungsfeld enthält dort die Shownotes); die 76 Texte sind Entwürfe nach Titel und Shownotes und sollten von Annette geprüft werden. Neue Folgen kommen ohne Beschreibung.
- **Logos:** Titelbild des Podcasts oben neben dem Namen; das KHSB-Logo (`public/bilder/khsb-logo.png`) unten auf jeder Seite (weiß eingefärbt) und farbig auf „Über den Podcast". Einstellbar unter `hochschule` in `content/einstellungen.yml`.
- **Änderungen im Redaktionssystem bleiben erhalten.** Jede Folgendatei trägt eine Prüfsumme (`quelle`). Solange niemand Titel, Gast oder Shownotes auf der Website bearbeitet hat, übernimmt der Abgleich Korrekturen aus Spotify; danach nicht mehr.

## Einrichtung (einmalig, etwa 30 Minuten)

1. **Repository anlegen und hochladen** (öffentlich, sonst kostet GitHub Pages):
   ```bash
   cd ~/Sites/die-edenhoferin
   git init -b main && git add . && git commit -m "Erste Fassung"
   gh repo create die-edenhoferin --public --source=. --push
   ```
2. **GitHub Pages einschalten:** Repository → *Settings* → *Pages* → *Source*: **GitHub Actions**.
3. **Schreibrecht für die Automatik:** *Settings* → *Actions* → *General* → *Workflow permissions*: **Read and write permissions**.
4. **Ersten Lauf starten:** *Actions* → *Website aktualisieren* → *Run workflow*. Danach ist die Seite unter `https://<github-name>.github.io/die-edenhoferin/` erreichbar. Beim ersten Lauf wird auch das Titelbild in voller Qualität von Spotify übernommen.
5. **Redaktionssystem verbinden:** [app.pagescms.org](https://app.pagescms.org) → mit GitHub anmelden → GitHub-App für dieses Repository installieren → Projekt öffnen.
6. **Annette einladen:** im Projekt *Collaborators* → *Invite collaborator* → ihre E-Mail-Adresse. Sie braucht kein GitHub-Konto; sie meldet sich über den Link in der E-Mail an. Vorher selbst mit einer zweiten Adresse testen, was sie sieht.
7. **Domain (empfohlen):** z. B. `die-edenhoferin.de` bei einem deutschen Anbieter registrieren. Unter *Settings* → *Pages* → *Custom domain* eintragen, beim Anbieter die DNS-Einträge setzen, die GitHub dort anzeigt (A-Einträge auf 185.199.108.153, .109, .110, .111), *Enforce HTTPS* einschalten. Dann in `content/einstellungen.yml` das Feld `adresse` setzen (für Suchmaschinen und Vorschaubilder beim Teilen).

## Vor dem Freischalten

- **Impressum** (`content/seiten/impressum.md`): Name und ladungsfähige Anschrift sind Pflicht. Wer die Privatadresse nicht veröffentlichen will, kann eine Geschäfts- oder Impressumsadresse nutzen.
- **Datenschutz** (`content/seiten/datenschutz.md`) ist ein Entwurf und sollte geprüft werden.
- **Über den Podcast** und **Kontakt**: Platzhalter durch eigenen Text und E-Mail-Adresse ersetzen.

Das lässt sich alles im Redaktionssystem erledigen.

## Lokal ansehen

```bash
python3 -m pip install -r requirements.txt
python3 scripts/sync_feed.py          # holt den Feed (oder: --datei rss.xml)
python3 scripts/build.py --vorschau   # baut nach _site/
open _site/index.html
```

## Dateien

| Pfad | Inhalt |
| --- | --- |
| `content/folgen/` | eine Datei je Folge (Vorspann mit Titel, Gast, Datum, Audio; darunter die Shownotes) |
| `content/themen/` | die Themen (Name, Reihenfolge, ein Satz Beschreibung) |
| `content/seiten/` | Über den Podcast, Kontakt, Impressum, Datenschutz |
| `content/hinweise/` | Ankündigungen für die Startseite |
| `content/einstellungen.yml` | Name, Leitsatz, Links zu Spotify und Apple Podcasts |
| `public/bilder/` | hochgeladene Bilder |
| `templates/`, `static/` | Gestaltung (HTML-Vorlagen, CSS, Schriften, Spieler) |
| `scripts/` | Feed-Abgleich, Shownotes-Umwandlung, Bauen |
| `.pages.yml` | was im Redaktionssystem bearbeitbar ist |
| `.github/workflows/website.yml` | Automatik: abgleichen, bauen, veröffentlichen |

## Gut zu wissen

- GitHub pausiert zeitgesteuerte Abläufe in öffentlichen Repositories nach 60 Tagen ohne Änderung. Neue Folgen zählen als Änderung; falls doch einmal pausiert, unter *Actions* wieder einschalten. Der Knopf im Redaktionssystem funktioniert immer.
- Schriften (Newsreader, Saira Semi Condensed; SIL Open Font License) liegen auf der Website selbst. Es gibt keine Cookies und kein Tracking. Die Audiodatei wird erst beim Klick auf „Abspielen" von Spotify geladen.
- Eine Folge verschwindet von der Website nur, wenn im Redaktionssystem „Diese Folge auf der Website nicht zeigen" angehakt ist. Wird sie in Spotify gelöscht, bleibt sie auf der Website stehen, aber ohne funktionierendes Audio.
