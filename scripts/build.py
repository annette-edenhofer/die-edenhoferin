#!/usr/bin/env python3
"""Die Website aus content/ bauen. Ergebnis: Ordner _site/

Aufruf:  python scripts/build.py
         python scripts/build.py --vorschau   (Links zeigen ausdrücklich auf index.html,
                                               damit die Seiten auch ohne Webserver gehen)
"""

from __future__ import annotations

import argparse
import datetime as dt
import html as htmllib
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

import markdown
from bs4 import BeautifulSoup, NavigableString
from jinja2 import Environment, FileSystemLoader, select_autoescape

sys.path.insert(0, str(Path(__file__).resolve().parent))
from inhalte import CONTENT, ROOT, as_date, load_settings, read_md  # noqa: E402
from shownotes import URL_RE, normalise_url, split_url  # noqa: E402

OUT = ROOT / "_site"
MONATE = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli",
          "August", "September", "Oktober", "November", "Dezember"]

# Wie Links in den Shownotes beschriftet werden: statt langer Adressen nur die Website
LINK_NAMEN = {
    "de.wikipedia.org": "Wikipedia", "en.wikipedia.org": "Wikipedia (englisch)",
    "youtube.com": "YouTube", "youtu.be": "YouTube", "m.youtube.com": "YouTube",
    "open.spotify.com": "Spotify", "podcasters.spotify.com": "Spotify",
    "books.google.de": "Google Books", "books.google.com": "Google Books",
    "web.archive.org": "Internet Archive", "doi.org": "DOI", "dx.doi.org": "DOI",
    "instagram.com": "Instagram", "facebook.com": "Facebook", "linkedin.com": "LinkedIn",
    "tinyurl.com": "Link", "hdl.handle.net": "Handle",
}
ABRUF_INLINE = re.compile(
    r"(?P<a>(?:Zugriff|[Aa]b\w*rufen|[Aa]ngerufen)(?:\s+am)?:?\s*\d{1,2}\.\s?\d{1,2}\.\s?\d{2,4}"
    r"(?:,?\s*\d{1,2}[:.]\d{2}(?:\s*(?:Uhr|bis|-|–)\s*\d{1,2}[:.]\d{2})?(?:\s*Uhr)?)?)"
)
ABRUF_ABSATZ = re.compile(r"^\s*(?:alle\s+)?links\s+a\w*ufen", re.I)


# ---------------------------------------------------------------- Formatierung

def datum_lang(d: dt.date | None) -> str:
    return f"{d.day}. {MONATE[d.month - 1]} {d.year}" if d else ""


def sekunden(dauer) -> int:
    if isinstance(dauer, int):
        return dauer
    teile = [int(x) for x in re.findall(r"\d+", str(dauer or ""))]
    s = 0
    for t in teile:
        s = s * 60 + t
    return s


def minuten(dauer) -> str:
    s = sekunden(dauer)
    return f"{round(s / 60)} Minuten" if s else ""


def link_name(url: str) -> str:
    if url.startswith("mailto:"):
        return url[7:]
    host = (urlparse(url).hostname or url).lower()
    host = re.sub(r"^www\d?\.", "", host)
    return LINK_NAMEN.get(host, host)


def is_external(url: str) -> bool:
    return url.startswith(("http://", "https://"))


def render_markdown(md: str, *, shownotes: bool = False) -> str:
    """Markdown → HTML, danach Links und Abruf-Hinweise einheitlich gestalten."""
    md = md or ""
    # Das Redaktionssystem schreibt Zeilenumbrüche manchmal als „\" am Zeilenende
    md = re.sub(r"\\\n", "  \n", md)
    raw = markdown.markdown(md, extensions=["sane_lists"], output_format="html")
    soup = BeautifulSoup(raw, "html.parser")

    # Adressen im Fließtext zu Links machen
    for text in list(soup.find_all(string=True)):
        if text.find_parent("a") or not URL_RE.search(text):
            continue
        frag, pos, s = [], 0, str(text)
        for m in URL_RE.finditer(s):
            url, rest = split_url(m.group(0))
            frag.append(s[pos:m.start()])
            a = soup.new_tag("a", href=normalise_url(url))
            a.string = url
            frag.append(a)
            frag.append(rest)
            pos = m.end()
        frag.append(s[pos:])
        for f in frag:
            text.insert_before(f if not isinstance(f, str) else NavigableString(f))
        text.extract()

    for a in soup.find_all("a"):
        href = a.get("href", "")
        txt = a.get_text(" ", strip=True)
        if href.startswith("mailto:"):
            continue
        if not txt or URL_RE.fullmatch(txt) or txt.rstrip("/") == href.rstrip("/"):
            a.string = link_name(href)
            a["class"] = ["quelle"]
            a["title"] = unquote(href)
        if is_external(href):
            a["target"] = "_blank"
            a["rel"] = "noopener"

    if shownotes:
        for h in soup.find_all(re.compile(r"^h[1-6]$")):
            h.name = "h3"
        for p in soup.find_all("p"):
            if ABRUF_ABSATZ.match(p.get_text()):
                p["class"] = ["abruf"]
        # „Zugriff: 20.03.2023, 16:30 Uhr" in Einträgen zurücknehmen
        for li in soup.find_all("li"):
            for text in list(li.find_all(string=True)):
                if text.find_parent("a") or not ABRUF_INLINE.search(text):
                    continue
                parts = ABRUF_INLINE.split(str(text))
                new = []
                for i, part in enumerate(parts):
                    if i % 2:
                        span = soup.new_tag("span", attrs={"class": "abruf"})
                        span.string = part
                        new.append(span)
                    elif part:
                        new.append(NavigableString(part))
                for n in new:
                    text.insert_before(n)
                text.extract()

    for el in soup.find_all(["li", "p"]):
        if not el.get_text(strip=True) and not el.find("img"):
            el.decompose()
    return str(soup)


def plain_text(html: str) -> str:
    return " ".join(BeautifulSoup(html, "html.parser").get_text(" ").split())


# ---------------------------------------------------------------- Inhalte laden

def load_themes() -> dict[str, dict]:
    """Themen aus content/themen/, Schlüssel ist der Dateiname ohne Endung."""
    themes = {}
    folder = CONTENT / "themen"
    for path in sorted(folder.glob("*.md")) if folder.exists() else []:
        meta, body = read_md(path)
        themes[path.stem] = {
            "slug": path.stem,
            "titel": str(meta.get("titel") or path.stem),
            "reihenfolge": meta.get("reihenfolge") or 99,
            "beschreibung": render_markdown(body),
            "folgen": [],
        }
    return themes


def theme_keys(value, themes: dict) -> list[str]:
    """Verweise aus dem Redaktionssystem auflösen: Pfad, Dateiname oder Titel."""
    if not value:
        return []
    if isinstance(value, str):
        value = [value]
    by_title = {t["titel"].lower(): k for k, t in themes.items()}
    keys = []
    for v in value:
        v = str(v).strip()
        k = Path(v).stem if v.endswith(".md") else v
        k = k if k in themes else by_title.get(v.lower())
        if k and k not in keys:
            keys.append(k)
    return keys


def load_episodes(themes: dict) -> list[dict]:
    eps = []
    for path in sorted((CONTENT / "folgen").glob("*.md")):
        meta, body = read_md(path)
        if meta.get("ausblenden"):
            continue
        d = as_date(meta.get("datum"))
        notes = render_markdown(body, shownotes=True)
        eps.append({
            "slug": path.stem,
            "pfad": f"folgen/{path.stem}/",
            "thema": str(meta.get("thema") or meta.get("titel_spotify") or path.stem),
            "gast": str(meta.get("gast") or ""),
            "beschreibung": str(meta.get("beschreibung") or "").strip(),
            "datum": d,
            "datum_lang": datum_lang(d),
            "jahr": d.year if d else "",
            "nummer": int(meta.get("nummer") or 0),
            "trailer": meta.get("art") == "trailer",
            "dauer_s": sekunden(meta.get("dauer")),
            "dauer": minuten(meta.get("dauer")),
            "audio": meta.get("audio") or "",
            "spotify": meta.get("spotify") or "",
            "bild": meta.get("bild") or "",
            "shownotes": notes,
            "themen": [themes[k] for k in theme_keys(meta.get("themen"), themes)],
            "suchtext": " ".join([str(meta.get("thema") or ""), str(meta.get("gast") or ""),
                                 str(meta.get("beschreibung") or ""), plain_text(notes)]).lower(),
        })
    eps.sort(key=lambda e: (e["datum"] or dt.date.min, e["nummer"]), reverse=True)
    for i, e in enumerate(eps):
        e["neuer"] = eps[i - 1] if i > 0 else None
        e["aelter"] = eps[i + 1] if i + 1 < len(eps) else None
    return eps


def load_pages() -> list[dict]:
    pages = []
    for path in sorted((CONTENT / "seiten").glob("*.md")):
        meta, body = read_md(path)
        pages.append({
            "slug": path.stem,
            "pfad": f"{path.stem}/",
            "titel": meta.get("titel") or path.stem.capitalize(),
            "menue": bool(meta.get("im_menue")),
            "fuss": bool(meta.get("in_fusszeile")),
            "reihenfolge": meta.get("reihenfolge") or 99,
            "html": render_markdown(body),
            "bild": meta.get("bild") or "",
            "bild_alt": meta.get("bild_alt") or "",
        })
    pages.sort(key=lambda p: (p["reihenfolge"], p["titel"]))
    return pages


def load_notices(today: dt.date) -> list[dict]:
    out = []
    folder = CONTENT / "hinweise"
    if not folder.exists():
        return out
    for path in sorted(folder.glob("*.md")):
        meta, body = read_md(path)
        bis = as_date(meta.get("bis"))
        if not meta.get("sichtbar") or (bis and bis < today):
            continue
        out.append({"titel": meta.get("titel") or "", "html": render_markdown(body), "link": meta.get("link") or ""})
    return out


# ---------------------------------------------------------------- Bauen

def build(vorschau: bool = False) -> None:
    settings = load_settings()
    themes = load_themes()
    episodes = load_episodes(themes)
    for e in episodes:
        for t in e["themen"]:
            t["folgen"].append(e)
    themenliste = sorted(themes.values(), key=lambda t: (t["reihenfolge"], t["titel"]))
    pages = load_pages()
    today = dt.date.today()
    notices = load_notices(today)

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    shutil.copytree(ROOT / "static", OUT / "static")
    if (ROOT / "public" / "bilder").exists():
        shutil.copytree(ROOT / "public" / "bilder", OUT / "bilder", ignore=shutil.ignore_patterns(".gitkeep"))

    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html"]),
                      trim_blocks=True, lstrip_blocks=True)
    # Zahlen nicht vom folgenden Wort trennen („10 Jahre", „§ 218")
    env.filters["fest"] = lambda t: re.sub(r"(?<=\d)\s(?=\w)|(?<=§)\s", "\u00a0", str(t))
    adresse = (settings.get("adresse") or "").rstrip("/")
    css_version = str(int((ROOT / "static" / "css" / "stil.css").stat().st_mtime))

    def render(template: str, pfad: str, **ctx) -> None:
        tiefe = pfad.count("/")
        root = "../" * tiefe
        if pfad == "404.html" and adresse:
            root = adresse + "/"

        def u(ziel: str) -> str:
            if ziel.startswith(("http://", "https://", "mailto:", "#")):
                return ziel
            ziel = ziel.lstrip("/")
            if vorschau and (ziel == "" or ziel.endswith("/")):
                ziel += "index.html"
            return (root + ziel) or "./"

        def absolut(ziel: str) -> str:
            return f"{adresse}/{ziel.lstrip('/')}" if adresse else ""

        html = env.get_template(template).render(
            s=settings, folgen=episodes, seiten=pages, themen=themenliste, u=u, absolut=absolut, pfad=pfad,
            jahr=today.year, css_version=css_version, **ctx)
        ziel = OUT / pfad / "index.html" if pfad.endswith("/") or pfad == "" else OUT / pfad
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(html, encoding="utf-8")

    anzahl = int(settings.get("startseite_folgen") or 6)
    nicht_trailer = [e for e in episodes if not e["trailer"]]
    render("start.html", "", neueste=nicht_trailer[0] if nicht_trailer else None,
           weitere=nicht_trailer[1:anzahl + 1], hinweise=notices, anzahl_folgen=len(nicht_trailer))

    jahrgaenge: dict = {}
    for e in episodes:
        jahrgaenge.setdefault(e["jahr"], []).append(e)
    render("folgen.html", "folgen/", jahrgaenge=jahrgaenge, anzahl_folgen=len(nicht_trailer),
           erste=nicht_trailer[-1]["datum_lang"] if nicht_trailer else "")
    ohne_thema = [e for e in episodes if not e["themen"] and not e["trailer"]]
    render("themen.html", "folgen/themen/", ohne_thema=ohne_thema, anzahl_folgen=len(nicht_trailer))
    for e in episodes:
        render("folge.html", e["pfad"], f=e)
    for p in pages:
        render("seite.html", p["pfad"], seite=p)
    render("404.html", "404.html")

    (OUT / "robots.txt").write_text("User-agent: *\nAllow: /\n" + (f"Sitemap: {adresse}/sitemap.xml\n" if adresse else ""),
                                    encoding="utf-8")
    if adresse:
        urls = [""] + ["folgen/", "folgen/themen/"] + [e["pfad"] for e in episodes] + [p["pfad"] for p in pages]
        sm = "".join(f"<url><loc>{htmllib.escape(adresse + '/' + x)}</loc></url>" for x in urls)
        (OUT / "sitemap.xml").write_text(
            f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{sm}</urlset>',
            encoding="utf-8")
    (OUT / ".nojekyll").write_text("", encoding="utf-8")
    print(f"Website gebaut: {len(episodes)} Folgen, {len(pages)} Seiten → {OUT.relative_to(ROOT)}/")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--vorschau", action="store_true", help="Links auf index.html (für Ansicht ohne Webserver)")
    args = ap.parse_args()
    build(vorschau=args.vorschau)
    return 0


if __name__ == "__main__":
    sys.exit(main())
