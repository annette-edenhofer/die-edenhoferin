#!/usr/bin/env python3
"""Neue Folgen aus dem Spotify-Feed in content/folgen/ übernehmen.

Läuft automatisch auf GitHub (siehe .github/workflows/website.yml).
Von Hand:  python scripts/sync_feed.py            (holt den Feed aus dem Netz)
           python scripts/sync_feed.py --datei rss.xml

Regeln
- Für jede Folge im Feed gibt es genau eine Datei in content/folgen/.
- Neue Folgen werden angelegt und fortlaufend nummeriert.
- Audio-Adresse, Dauer und Spotify-Link werden immer aktualisiert.
- Titel, Gast und Shownotes werden nur dann aus dem Feed erneuert, wenn
  niemand sie auf der Website bearbeitet hat (Prüfsumme im Feld „quelle").
  Was Annette im Redaktionssystem ändert, bleibt also erhalten.
- Folgen, die aus dem Feed verschwinden, bleiben auf der Website.
"""

from __future__ import annotations

import argparse
import re
import sys
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inhalte import CONTENT, ROOT, fingerprint, load_settings, read_md, slugify, write_md  # noqa: E402
from shownotes import normalise  # noqa: E402

ITUNES = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"
BERLIN = ZoneInfo("Europe/Berlin")
FOLGEN = CONTENT / "folgen"
USER_AGENT = "Mozilla/5.0 (Website Die Edenhoferin; Feed-Abgleich)"


# ---------------------------------------------------------------- Titel

GUEST_RE = re.compile(
    r"(?:(?<=[?!.“\"'‘’)])\s*(?:[-–]\s*)?,?\s*|\s+[-–]\s+|,\s+)(?P<gast>[Mm]it\s+\S.*)$"
)


def german_quotes(s: str) -> str:
    s = re.sub(r'"([^"]+)"', "„\\1“", s)
    s = re.sub(r"(?<![\w])'([^']+)'(?![\w])", "‚\\1‘", s)
    return s


def split_title(title: str) -> tuple[str, str]:
    """„Frage? mit Prof. Dr. X" → („Frage?", „mit Prof. Dr. X")."""
    title = " ".join(title.split())
    m = GUEST_RE.search(title)
    if m:
        thema, gast = title[: m.start()], m.group("gast")
    else:
        thema, gast = title, ""
    thema = thema.strip(" -–,")
    if re.fullmatch(r'"[^"]+"', thema):
        thema = thema[1:-1]
    thema = german_quotes(thema).replace(" - ", " – ")
    gast = gast.strip()
    if gast:
        gast = "mit" + gast[3:]
        if gast.endswith(("“", '"')) and gast.count("„") == 0 and gast.count('"') < 2:
            gast = gast[:-1].rstrip()
        gast = german_quotes(gast)
    return thema, gast


# ---------------------------------------------------------------- Feed

def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def parse_feed(data: bytes) -> tuple[dict, list[dict]]:
    channel = ET.fromstring(data).find("channel")
    img = channel.find(f"{ITUNES}image")
    info = {
        "titel": channel.findtext("title", "").strip(),
        "bild": img.get("href") if img is not None else "",
    }
    items = []
    for it in channel.findall("item"):
        enc = it.find("enclosure")
        pub = parsedate_to_datetime(it.findtext("pubDate")).astimezone(BERLIN)
        items.append({
            "guid": (it.findtext("guid") or it.findtext("link") or "").strip(),
            "titel": " ".join((it.findtext("title") or "").split()),
            "beschreibung": it.findtext("description") or "",
            "datum": pub.date().isoformat(),
            "zeit": pub,
            "dauer": (it.findtext(f"{ITUNES}duration") or "").strip(),
            "audio": enc.get("url") if enc is not None else "",
            "spotify": (it.findtext("link") or "").strip(),
            "art": "trailer" if (it.findtext(f"{ITUNES}episodeType") or "") == "trailer" else "folge",
        })
    items.sort(key=lambda x: x["zeit"])
    return info, items


# ---------------------------------------------------------------- Abgleich

FIELD_ORDER = ["thema", "gast", "beschreibung", "themen", "datum", "nummer", "bild", "ausblenden",
               "dauer", "audio", "spotify", "titel_spotify", "art", "guid", "quelle"]


def ordered(meta: dict) -> dict:
    out = {k: meta[k] for k in FIELD_ORDER if k in meta}
    out.update({k: v for k, v in meta.items() if k not in out})
    return out


def sync(data: bytes, *, verbose: bool = True) -> dict:
    FOLGEN.mkdir(parents=True, exist_ok=True)
    info, items = parse_feed(data)

    existing = {}
    max_nr = 0
    for path in FOLGEN.glob("*.md"):
        meta, body = read_md(path)
        if meta.get("guid"):
            existing[str(meta["guid"])] = (path, meta, body)
        try:
            max_nr = max(max_nr, int(meta.get("nummer") or 0))
        except (TypeError, ValueError):
            pass

    stats = {"neu": 0, "aktualisiert": 0, "geschuetzt": 0}
    for it in items:
        thema, gast = split_title(it["titel"])
        body = normalise(it["beschreibung"], it["titel"])
        fp = fingerprint(thema, gast, body)
        technisch = {"dauer": it["dauer"], "audio": it["audio"], "spotify": it["spotify"],
                     "titel_spotify": it["titel"]}

        if it["guid"] in existing:
            path, meta, old_body = existing[it["guid"]]
            changed = False
            for k, v in technisch.items():
                if meta.get(k) != v:
                    meta[k] = v
                    changed = True
            unbearbeitet = fingerprint(meta.get("thema", ""), meta.get("gast", ""), old_body) == meta.get("quelle")
            if unbearbeitet:
                if fp != meta.get("quelle"):
                    meta.update(thema=thema, gast=gast, quelle=fp)
                    old_body = body
                    changed = True
            elif fp != meta.get("quelle"):
                stats["geschuetzt"] += 1
            if changed:
                write_md(path, ordered(meta), old_body)
                stats["aktualisiert"] += 1
            continue

        nummer = 0
        if it["art"] != "trailer":
            max_nr += 1
            nummer = max_nr
        meta = {
            "thema": thema, "gast": gast, "beschreibung": "", "themen": [], "datum": it["datum"], "nummer": nummer,
            "bild": "", "ausblenden": False, **technisch,
            "art": it["art"], "guid": it["guid"], "quelle": fp,
        }
        name = f"{it['datum']}-{slugify(thema)}.md"
        path = FOLGEN / name
        n = 2
        while path.exists():
            path = FOLGEN / f"{it['datum']}-{slugify(thema)}-{n}.md"
            n += 1
        write_md(path, ordered(meta), body)
        existing[it["guid"]] = (path, meta, body)
        stats["neu"] += 1
        if verbose:
            print(f"Neu: {path.name}")

    # Titelbild einmalig übernehmen, damit es auf der eigenen Website liegt
    cover = ROOT / "public" / "bilder" / "cover.jpg"
    if info["bild"] and not cover.exists():
        try:
            import io
            from PIL import Image
            cover.parent.mkdir(parents=True, exist_ok=True)
            img = Image.open(io.BytesIO(fetch(info["bild"]))).convert("RGB")
            img.thumbnail((800, 800))
            img.save(cover, "JPEG", quality=85, optimize=True)
            print("Titelbild übernommen.")
        except Exception as e:  # noqa: BLE001
            print(f"Titelbild nicht geladen: {e}")

    if verbose:
        print(f"{len(items)} Folgen im Feed: {stats['neu']} neu, {stats['aktualisiert']} aktualisiert, "
              f"{stats['geschuetzt']} auf der Website bearbeitet (nicht überschrieben).")
    return stats


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datei", help="Feed aus einer lokalen Datei lesen statt aus dem Netz")
    args = ap.parse_args()
    if args.datei:
        data = Path(args.datei).read_bytes()
    else:
        url = load_settings().get("feed")
        if not url:
            print("Keine Feed-Adresse in content/einstellungen.yml.")
            return 1
        data = fetch(url)
    sync(data)
    return 0


if __name__ == "__main__":
    sys.exit(main())
