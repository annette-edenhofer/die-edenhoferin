"""Gemeinsame Hilfsfunktionen: Markdown-Dateien mit Vorspann lesen und schreiben."""

from __future__ import annotations

import datetime as dt
import hashlib
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
CONTENT = ROOT / "content"


def read_md(path: Path) -> tuple[dict, str]:
    text = path.read_text(encoding="utf-8").replace("\r\n", "\n")
    if text.startswith("---\n"):
        end = text.find("\n---", 4)
        if end != -1:
            meta = yaml.safe_load(text[4:end]) or {}
            body = text[end + 4:].lstrip("\n")
            return meta, body
    return {}, text


class _Dumper(yaml.SafeDumper):
    pass


def _str_presenter(dumper, data):
    style = "|" if "\n" in data else None
    return dumper.represent_scalar("tag:yaml.org,2002:str", data, style=style)


_Dumper.add_representer(str, _str_presenter)


def write_md(path: Path, meta: dict, body: str) -> None:
    head = yaml.dump(meta, Dumper=_Dumper, allow_unicode=True, sort_keys=False, width=10_000)
    path.write_text(f"---\n{head}---\n\n{body.strip()}\n", encoding="utf-8")


def load_settings() -> dict:
    return yaml.safe_load((CONTENT / "einstellungen.yml").read_text(encoding="utf-8")) or {}


def as_date(value) -> dt.date | None:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    if isinstance(value, str) and re.match(r"\d{4}-\d{2}-\d{2}", value):
        return dt.date.fromisoformat(value[:10])
    return None


def fingerprint(thema: str, gast: str, body: str) -> str:
    """Prüfsumme der Textfelder, um Änderungen im Redaktionssystem zu erkennen."""
    def norm(s: str) -> str:
        s = (s or "").replace("\r\n", "\n")
        lines = [l.rstrip() for l in s.strip().split("\n")]
        return re.sub(r"\n{3,}", "\n\n", "\n".join(lines))
    raw = "\x1f".join(norm(x) for x in (thema, gast, body))
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def slugify(text: str, maxlen: int = 60) -> str:
    text = text.lower()
    for a, b in (("ä", "ae"), ("ö", "oe"), ("ü", "ue"), ("ß", "ss")):
        text = text.replace(a, b)
    import unicodedata
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    if len(text) > maxlen:
        text = text[:maxlen].rsplit("-", 1)[0]
    return text or "folge"
