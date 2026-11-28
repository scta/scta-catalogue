"""Which viewers can show a resource, and the URL to open it there.

Viewers are a display concern, so they live here, not in the API or the graph. Each viewer decides from
the resource description alone (type, structure type, top-level expression, parent item): no extra API
request. The one outside lookup is the LombardPress Reader's sitemap, which says which texts the Reader
has actually built; it is fetched once a day, and if it can't be fetched the Reader link is shown anyway.
"""
import asyncio
import time
from dataclasses import dataclass

import httpx

from . import config
from .view import scta_id


@dataclass(frozen=True)
class Viewer:
    key: str
    name: str
    action: str  # the button label on a resource page
    summary: str  # one line, for the landing page and the resource page
    home: str
    image: str | None = None  # landing page screenshot, under /assets/


READER = Viewer(
    "reader", "LombardPress Reader", "Read",
    "A fast, clean reading edition of each text, with its table of contents.",
    "https://reader.lombardpress.org", "viewer-reader.jpg")
READING_ROOM = Viewer(
    "reading-room", "SCTA Reading Room", "Study",
    "Texts side by side with manuscript images, variants, citations and comments (LombardPress Web).",
    "https://scta.lombardpress.org", "viewer-reading-room.jpg")
MIRADOR = Viewer(
    "mirador", "Mirador", "Compare manuscripts",
    "View and compare the manuscript images that witness a text, from libraries around the world (IIIF).",
    "https://mirador.scta.info", "viewer-mirador.jpg")
PRINT = Viewer(
    "print", "LombardPress Print", "Print",
    "Typeset print layout of any part of any text in the catalogue.",
    "http://print.lombardpress.org", "viewer-print.jpg")

ALL = [READER, READING_ROOM, MIRADOR, PRINT]

# Types the Reading Room (lombardpress-webjs TextSwitch) has a view for.
READING_ROOM_TYPES = {
    "sctar:expression", "sctar:manifestation", "sctar:transcription", "sctar:person", "sctar:workGroup",
    "sctar:codex", "sctar:surface", "sctar:article", "sctar:expressionType",
}


@dataclass
class ViewerLink:
    viewer: Viewer
    url: str


def _first_id(data: dict, key: str) -> str | None:
    for v in data.get(key, []):
        if isinstance(v, dict) and (sid := scta_id(v.get("@id", ""))):
            return sid
    return None


def _first_literal(data: dict, key: str) -> str | None:
    for v in data.get(key, []):
        s = v.get("@value") if isinstance(v, dict) else v
        if isinstance(s, str) and s:
            return s
    return None


def reader_url(data: dict, the_id: str) -> str | None:
    """The Reader has a page per top-level expression (/text/{top}) and per item (/text/{top}/{item});
    a paragraph is an anchor on its item's page."""
    if "sctar:expression" not in data.get("@type", []):
        return None
    structure = _first_id(data, "sctap:structureType")
    top = _first_id(data, "sctap:isPartOfTopLevelExpression")
    base = READER.home + "/text/"
    if not top and (_first_literal(data, "sctap:level") == "1" or structure == "structureCollection"):
        return base + the_id  # the top-level expression itself
    if not top:
        return None
    if structure == "structureItem":
        return f"{base}{top}/{the_id}"
    if structure in ("structureBlock", "structureElement"):
        item = _first_id(data, "sctap:isPartOfStructureItem")
        return f"{base}{top}/{item}#{the_id}" if item else None
    return None  # divisions between the top level and the items have no Reader page


def links(data: dict, the_id: str, reader_has=None) -> list[ViewerLink]:
    """reader_has(url) -> True/False/None (None: unknown, show the link)."""
    types = set(data.get("@type", []))
    iri = data.get("@id", "")
    out = []
    url = reader_url(data, the_id)
    if url and (reader_has is None or reader_has(url.split("#")[0]) is not False):
        out.append(ViewerLink(READER, url))
    if types & READING_ROOM_TYPES:
        out.append(ViewerLink(READING_ROOM, f"{READING_ROOM.home}/res?resourceid={iri}"))
    # Mirador loads https://scta.info/iiif/{id}/collection, and uses only the last segment of the id.
    if types & {"sctar:expression", "sctar:workGroup"} and "/" not in the_id:
        out.append(ViewerLink(MIRADOR, f"{MIRADOR.home}/?resourceid={the_id}"))
    return out


class ReaderIndex:
    """The set of page URLs in the Reader's sitemap, refreshed once a day."""

    def __init__(self, url: str | None, ttl: float = 86400):
        self.url, self.ttl = url, ttl
        self.pages: set[str] | None = None
        self.loaded_at = 0.0
        self._lock = asyncio.Lock()

    async def refresh(self, client: httpx.AsyncClient) -> None:
        if not self.url or time.monotonic() - self.loaded_at < self.ttl:
            return
        async with self._lock:
            if time.monotonic() - self.loaded_at < self.ttl:
                return
            try:
                r = await client.get(self.url, timeout=10)
                r.raise_for_status()
                self.pages = {line.strip() for line in r.text.splitlines() if line.strip()}
                self.loaded_at = time.monotonic()
            except httpx.HTTPError:
                # Unknown: show Reader links rather than hide good ones; try again in ten minutes
                # (not on every page, which would slow them all down).
                self.loaded_at = time.monotonic() - self.ttl + 600

    def has(self, url: str) -> bool | None:
        return None if self.pages is None else url in self.pages


def reader_index() -> ReaderIndex:
    return ReaderIndex(config.READER_SITEMAP or None)
