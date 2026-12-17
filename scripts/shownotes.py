"""Shownotes aus dem Spotify-Feed in einheitliches Markdown übersetzen.

Die Beschreibungen im Feed stammen aus drei Phasen:

1. 2022 bis Mitte 2024: reiner Text, Literaturangaben nur durch Semikolons getrennt.
2. Mitte 2024: ein einziger Absatz mit fett gesetzten Zwischenüberschriften
   („CV:", „Publikationen:") und Semikolon-Listen.
3. Seit Herbst 2024: HTML mit Überschriften-Absätzen und Aufzählungen.

Alle drei werden in dieselbe Struktur gebracht:

    ### Überschrift

    - Eintrag
    - Eintrag

    Alle Links abgerufen am …

Links bleiben als vollständige Adressen stehen (<https://…>); wie sie angezeigt
werden, entscheidet erst build.py. So sieht auch ein Link, den Annette später
im Redaktionssystem einfügt, genauso aus wie die alten.
"""

from __future__ import annotations

import html
import re

from bs4 import BeautifulSoup, NavigableString, Tag

URL_RE = re.compile(r"(?:https?://|(?<![\w/@.])www\.)[^\s<>\"„“”»«]+", re.I)
TRAILING_PUNCT = ".,;:)]}'’\"“”»"
ABRUF_NOTE_RE = re.compile(r"^(?:alle\s+)?links\s+a\w*ufen\b", re.I)
CV_RE = re.compile(r"^(?P<name>.*?)[\s,]*\bCV\b\s*:?\s*$")
ZW = dict.fromkeys(map(ord, "\u200b\u200c\u200d\ufeff"), None)


# ---------------------------------------------------------------- Hilfsfunktionen

def clean_text(s: str) -> str:
    s = s.translate(ZW).replace("\xa0", " ")
    return re.sub(r"[ \t\r\f\v]+", " ", s)


def split_url(raw: str) -> tuple[str, str]:
    """Trennt Satzzeichen ab, die nicht mehr zur Adresse gehören."""
    url, rest = raw, ""
    while url and url[-1] in TRAILING_PUNCT:
        # Eine schließende Klammer gehört dazu, wenn die Adresse auch eine öffnet
        if url[-1] == ")" and url.count("(") >= url.count(")"):
            break
        rest = url[-1] + rest
        url = url[:-1]
    return url, rest


def normalise_url(url: str) -> str:
    return url if re.match(r"https?://", url, re.I) else "https://" + url


def escape_md(text: str) -> str:
    """Markdown-Sonderzeichen in Fließtext entschärfen, Adressen auslassen."""
    out, pos = [], 0
    for m in URL_RE.finditer(text):
        out.append(_escape_plain(text[pos:m.start()]))
        url, rest = split_url(m.group(0))
        out.append(f"<{normalise_url(url)}>" + _escape_plain(rest))
        pos = m.end()
    out.append(_escape_plain(text[pos:]))
    return "".join(out)


def _escape_plain(s: str) -> str:
    return re.sub(r"([\\`*_\[\]<>])", r"\\\1", s)


def is_url_only(md: str) -> bool:
    return bool(re.fullmatch(r"\s*<https?://[^>]+>\s*", md))


def has_url(md: str) -> bool:
    return "<http" in md or "](http" in md


def plain(md: str) -> str:
    """Markdown grob zu Text, nur für Längen- und Mustertests."""
    s = re.sub(r"<(https?://[^>]+)>", r"\1", md)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    return re.sub(r"\\(.)", r"\1", s).replace("*", "").strip()


def tidy_inline(md: str) -> str:
    # „Tr<em>ansformation" → „*Transformation": Kursiv am Wortanfang beginnen lassen
    md = re.sub(r"(?<![\w*\\])([A-Za-zÄÖÜäöü]{1,2})\*(?=[a-zäöüß])", r"*\1", md)
    md = re.sub(r"(?<! )[ ]{2,}(?!\n)|(?<=\S) {3,}(?=\n)", " ", md)
    md = re.sub(r"\*\*?\s*\*\*?", "", md)          # leere Hervorhebungen
    md = re.sub(r"\s+([,;.:])(?=\s|$)", r"\1", md)  # Leerzeichen vor Satzzeichen
    return md.strip(" ;")


# ---------------------------------------------------------------- HTML → Inline-Markdown

def inline_md(node, *, keep_bold: bool = False) -> str:
    if isinstance(node, NavigableString):
        return escape_md(clean_text(str(node)))
    if not isinstance(node, Tag):
        return ""
    name = node.name.lower()
    if name == "br":
        return "  \n"
    inner = "".join(inline_md(c, keep_bold=keep_bold) for c in node.children)
    if name in ("em", "i"):
        core = inner.strip()
        if not re.search(r"[\wÄÖÜäöüß]", plain(core)):
            return inner  # nur Satzzeichen kursiv – ignorieren
        lead = inner[: len(inner) - len(inner.lstrip())]
        trail = inner[len(inner.rstrip()):]
        return f"{lead}*{core}*{trail}"
    if name in ("strong", "b"):
        return inner if not keep_bold else f"**{inner.strip()}**"
    if name == "a":
        href = (node.get("href") or "").strip()
        text = plain(inner)
        if not href:
            return inner
        if not text or URL_RE.fullmatch(text.strip()) or text.strip() == href:
            return f"<{normalise_url(href)}>"
        return f"[{inner.strip()}]({href})"
    return inner


def collapse_soft_breaks(md: str) -> str:
    """Zeilenumbrüche nur dort behalten, wo sie Sinn tragen (z. B. Bankverbindung)."""
    lines = [l.strip() for l in md.split("  \n")]
    lines = [l for l in lines if l]
    return "  \n".join(lines)


# ---------------------------------------------------------------- Blöcke

class Doc:
    def __init__(self, title: str = ""):
        self.blocks: list[tuple[str, object]] = []
        self.notes: list[str] = []
        self.title = title

    def heading(self, text: str):
        text, extra = clean_heading(plain(text), self.title)
        if text and re.search(r"[A-Za-zÄÖÜäöü]", text):
            self.blocks.append(("h", text))
            if extra:
                self.blocks.append(("p", escape_md(extra)))

    def items(self, items: list[str]):
        items = [tidy_inline(i) for i in items]
        items = [i for i in items if plain(i)]
        if not items:
            return
        rest = []
        for it in items:
            if ABRUF_NOTE_RE.match(plain(it)):
                self.notes.append(it)
            else:
                rest.append(it)
        if not rest:
            return
        if self.blocks and self.blocks[-1][0] == "ul":
            self.blocks[-1][1].extend(rest)
        else:
            self.blocks.append(("ul", rest))

    def para(self, md: str):
        md = tidy_inline(md)
        if not plain(md):
            return
        if ABRUF_NOTE_RE.match(plain(md)):
            self.notes.append(md)
            return
        self.blocks.append(("p", md))

    def to_markdown(self) -> str:
        out = []
        blocks = self._label_pairs(self._drop_empty_headings())
        for kind, val in blocks:
            if kind == "h":
                out.append(f"### {val}")
            elif kind == "p":
                out.append(val)
            else:
                out.append("\n".join(f"- {li_md(i)}" for i in merge_label_items(val)))
        for n in self.notes:
            n = plain(n) if not has_url(n) else n
            n = n.strip().rstrip(";")
            n = n[0].upper() + n[1:]
            if not n.endswith("."):
                n += "."
            out.append(n)
        return "\n\n".join(out).strip() + "\n"

    @staticmethod
    def _label_pairs(blocks):
        """Kurze Überschrift + kurze Zeile (z. B. „IBAN" / „DE03 …") → „IBAN: DE03 …"."""
        res = []
        i = 0
        while i < len(blocks):
            kind, val = blocks[i]
            nxt = blocks[i + 1] if i + 1 < len(blocks) else None
            after = blocks[i + 2][0] if i + 2 < len(blocks) else None
            if (kind == "h" and len(val) <= 25 and nxt and nxt[0] == "p" and "\n" not in nxt[1]
                    and len(plain(nxt[1])) <= 45 and not has_url(nxt[1]) and after != "ul"):
                line = f"{val}: {nxt[1]}"
                if res and res[-1][0] == "kv":
                    res[-1] = ("kv", res[-1][1] + "  \n" + line)
                else:
                    res.append(("kv", line))
                i += 2
                continue
            res.append((kind, val))
            i += 1
        return [("p", v) if k == "kv" else (k, v) for k, v in res]

    def _drop_empty_headings(self):
        res = []
        for i, (kind, val) in enumerate(self.blocks):
            if kind == "h":
                nxt = self.blocks[i + 1][0] if i + 1 < len(self.blocks) else None
                if nxt in (None, "h"):
                    continue
            res.append((kind, val))
        return res


def li_md(item: str) -> str:
    item = item.replace("  \n", " ")
    # Eine Zahl mit Punkt am Anfang würde sonst zur nummerierten Liste
    return re.sub(r"^(\d+)\.(\s)", r"\1\\.\2", item)


def merge_label_items(items: list[str]) -> list[str]:
    """„Erzbistum Berlin:" + nächste Zeile nur mit Link → ein Eintrag."""
    out: list[str] = []
    for it in items:
        if out and plain(out[-1]).endswith(":") and is_url_only(it):
            out[-1] = out[-1] + " " + it.strip()
        else:
            out.append(it)
    return out


ORDENS_KUERZEL = re.compile(r"^(SJ|OSF|MMS|SAC|UAC|OP|OSB|OFM|CJ|M\.A\.)$")


def clean_heading(text: str, title: str) -> tuple[str, str]:
    """Überschrift vereinheitlichen. Gibt (Überschrift, Zusatzzeile) zurück."""
    text = re.sub(r"\s+", " ", text).strip().rstrip(":,;").strip()
    m = re.match(r"^CV\b[\s:,]*(?P<a>.*)$", text) or re.match(r"^(?P<a>.*?)[\s,]*\bCV\b\s*$", text)
    if not m:
        return text, ""
    name = m.group("a").strip(" ,:")
    if not name:
        return "Zur Person", ""
    core, _, rest = name.partition(",")
    rest = ", ".join(r.strip() for r in rest.split(",") if r.strip() and not ORDENS_KUERZEL.match(r.strip()))
    tokens = [t for t in core.split() if not ORDENS_KUERZEL.match(t)]
    surname = (tokens[-1] if tokens else "").lower()
    title_words = [w for w in re.findall(r"[\wÄÖÜäöüß\-]{4,}", title.lower())]
    if surname and (surname in title.lower() or any(w in surname for w in title_words)):
        return "Zur Person", rest
    return f"Zur Person: {core.strip()}", rest


# ---------------------------------------------------------------- Semikolon-Listen

def balance_emphasis(segs: list[str]) -> list[str]:
    """Kursivsetzung, die über ein Semikolon reicht, je Eintrag schließen."""
    out, carried = [], False
    for seg in segs:
        k = len(re.findall(r"(?<![\\*])\*(?!\*)", seg))
        if carried:
            seg = "*" + seg.lstrip()
        if (k % 2 == 1) != carried:
            seg = seg.rstrip() + "*"
            carried = True
        else:
            carried = False if carried and k % 2 == 1 else carried
        out.append(seg)
    return out


def split_segments(md: str) -> list[str]:
    """Teilt an Semikolons, aber nicht innerhalb von <…>-Adressen oder [..](..)."""
    segs, buf, depth = [], [], 0
    for ch in md:
        if ch in "<[(":
            depth += 1
        elif ch in ">])" and depth:
            depth -= 1
        if ch == ";" and depth == 0:
            segs.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    segs.append("".join(buf))
    return balance_emphasis([s.strip() for s in segs if plain(s)])


def split_trailing_note(seg: str) -> tuple[str, str | None]:
    m = re.search(r"(?:^|[.;]\s+)((?:Alle\s+)?Links\s+a\w*ufen\b.*)$", seg, re.I)
    if m and m.start(1) > 0:
        return seg[: m.start(1)].rstrip(" .;") + ("." if seg[: m.start(1)].rstrip().endswith(".") else ""), m.group(1)
    return seg, None


CITATION_HINT = re.compile(
    r"(^[A-ZÄÖÜ][\w\-’']+,\s*[A-ZÄÖÜ][\w.\-]*.*?:)"   # Nachname, Vorname:
    r"|(\bin:\s)|(<https?://)|(\b(19|20)\d{2}\b)|(\bders\.|\bdies\.|\bdiess\.)|([„\"].+[“\"])"
)


def looks_like_citation(seg: str) -> bool:
    return bool(CITATION_HINT.search(seg))


def add_semicolon_text(doc: Doc, md: str, *, default_heading: str | None):
    md = md.strip()
    m = re.match(r"^(Literatur|Quellen|Links)\s*:\s*", plain(md), re.I)
    heading = None
    if m:
        heading = m.group(1).capitalize()
        md = re.sub(r"^\s*(Literatur|Quellen|Links)\s*:\s*", "", md, flags=re.I)
    segs = split_segments(md)
    expanded = []
    # „vgl.: https://…: Brechenmacher, Thomas: …" – fehlendes Semikolon nach Adresse
    segs = [part for s in segs for part in re.split(r"(?<=>):\s+(?=[A-ZÄÖÜ][\w\-]+,\s*[A-ZÄÖÜ][\w.\-]*\s*:)", s)]
    for s in segs:
        s, note = split_trailing_note(s)
        if plain(s):
            expanded.append(s)
        if note:
            expanded.append(note)
    segs = expanded
    real = [s for s in segs if not ABRUF_NOTE_RE.match(plain(s))]
    if len(real) >= 2 or (len(real) == 1 and looks_like_citation(real[0])):
        h = heading or default_heading
        if h:
            doc.heading(h)
        doc.items(segs)
    else:
        if heading:
            doc.heading(heading)
        for s in segs:
            doc.para(s)


# ---------------------------------------------------------------- Einstieg

BULLET_RE = re.compile(r"^\s*(?:[·•▪◦‣]|[–-](?=\s))\s*")


def is_html(desc: str) -> bool:
    return bool(re.search(r"<(p|ul|ol|li|br|strong|em|a)\b", desc, re.I))


def normalise(description: str, title: str = "") -> str:
    """Hauptfunktion: Beschreibung aus dem Feed → einheitliches Markdown."""
    description = (description or "").strip()
    doc = Doc(title)
    if not description:
        return ""
    if not is_html(description):
        text = clean_text(html.unescape(description))
        paragraphs = [p for p in re.split(r"\n\s*\n", text) if p.strip()]
        for p in paragraphs:
            add_semicolon_text(doc, escape_md(" ".join(p.split())), default_heading="Literatur")
        return doc.to_markdown()

    soup = BeautifulSoup(description, "html.parser")
    seq: list[list] = []  # ["items", [md…]] oder ["p", md, node, ist_überschrift]
    for node in soup.children:
        if isinstance(node, NavigableString):
            md = escape_md(clean_text(str(node))).strip()
            if plain(md):
                seq.append(["p", md, None, False])
            continue
        name = node.name.lower()
        if name in ("ul", "ol"):
            seq.append(["items", [collapse_soft_breaks(inline_md(li)) for li in node.find_all("li", recursive=False)]])
            continue
        md = collapse_soft_breaks(inline_md(node))
        if not plain(md):
            continue
        # Eigene Aufzählungszeichen („· …") und Absätze, die nur aus einem Link bestehen, sind Listeneinträge
        if BULLET_RE.match(plain(md)) and not plain(md).startswith("-"):
            seq.append(["items", [BULLET_RE.sub("", md, count=1)]])
        elif is_url_only(md):
            seq.append(["items", [md]])
        else:
            seq.append(["p", md, node, name in ("h1", "h2", "h3", "h4", "h5", "h6")])
    # aufeinanderfolgende Listen zusammenführen
    merged: list[list] = []
    for el in seq:
        if el[0] == "items" and merged and merged[-1][0] == "items":
            merged[-1][1].extend(el[1])
        else:
            merged.append(el)
    for i, el in enumerate(merged):
        if el[0] == "items":
            doc.items(el[1])
        else:
            nxt = merged[i + 1][0] if i + 1 < len(merged) else None
            handle_paragraph(doc, el[1], el[2], next_is_list=(nxt == "items"), force_heading=el[3])
    return doc.to_markdown()


def handle_paragraph(doc: Doc, md: str, p: Tag | None, *, next_is_list: bool, force_heading: bool):
    text = plain(md)
    if not text:
        return
    labels, only_bold = [], False
    if p is not None:
        labels = [s for s in p.find_all(["strong", "b"]) if plain(inline_md(s)).endswith(":")]
        only_bold = all(
            (isinstance(c, Tag) and c.name in ("strong", "b", "br"))
            or (isinstance(c, NavigableString) and not clean_text(str(c)).strip())
            for c in p.children
        )
    is_cv = bool(re.search(r"\bCV\s*:?$|^CV\b", text)) and len(text) < 200 and not has_url(md)
    if force_heading or is_cv or (only_bold and len(text) < 140 and not has_url(md)):
        doc.heading(text)
        return
    if labels and not only_bold:
        # Phase 2: <strong>Label:</strong> Text; Text; <strong>Label:</strong> …
        handle_labelled_paragraph(doc, p)
        return
    if len(text) < 90 and not has_url(md) and (text.endswith(":") or next_is_list):
        doc.heading(text)
        return
    if ";" in md and len(split_segments(md)) >= 3:
        add_semicolon_text(doc, md, default_heading=None)
        return
    doc.para(md)


def handle_labelled_paragraph(doc: Doc, p: Tag):
    sections: list[tuple[str | None, list[str]]] = [(None, [])]
    for c in p.children:
        if isinstance(c, Tag) and c.name in ("strong", "b") and plain(inline_md(c)).endswith(":"):
            sections.append((plain(inline_md(c)), []))
        else:
            sections[-1][1].append(inline_md(c))
    for label, parts in sections:
        body = collapse_soft_breaks("".join(parts)).strip()
        if label:
            doc.heading(label)
        if plain(body):
            add_semicolon_text(doc, body, default_heading=None)
