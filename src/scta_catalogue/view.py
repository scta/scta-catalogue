"""Turn a resource description (the API's JSON-LD) into what the template shows.

Relies only on the contract's JSON-LD rules: every value is an array; a linked resource is
{"@id", "dc:title"?, order numbers?, "role:AUT"?}; a literal is a string or {"@value", ...}; an SCTA id is
the part after /resource/. `data_rows` reads the concise view (`?view=concise`): the resource's own triples.
"""
import re
import unicodedata
from dataclasses import dataclass, field

from .api import id_path

SCTA_RESOURCE = ("http://scta.info/resource/", "https://scta.info/resource/")

# Properties shown first, in this order. Everything else follows, alphabetically by label.
IMPORTANT = [
    "dc:title",
    "sctap:longTitle",
    "dc:description",
    "role:AUT",
    "role:EDT",
    "dcterms:isPartOf",
    "sctap:isPartOfTopLevelExpression",
    "sctap:isManifestationOf",
    "sctap:isTranscriptionOf",
    "dcterms:hasPart",
    "sctap:hasExpression",
    "sctap:hasCanonicalManifestation",
    "sctap:hasManifestation",
    "sctap:hasCanonicalTranscription",
    "sctap:hasTranscription",
    "sctap:hasTranslation",
    "sctap:structureType",
    "sctap:level",
]

LABELS = {
    "dc:title": "Title",
    "dc:description": "Description",
    "dc:language": "Language",
    "role:AUT": "Author",
    "role:EDT": "Editor",
    "dcterms:isPartOf": "Part of",
    "dcterms:hasPart": "Parts",
    "owl:sameAs": "Same as",
    "ldp:inbox": "Inbox",
    "rdfs:label": "Label",
    "sctap:isPartOfTopLevelExpression": "Top-level expression",
    "sctap:hasCanonicalManifestation": "Canonical manifestation",
    "sctap:hasCanonicalTranscription": "Canonical transcription",
    "sctap:hasXML": "XML",
    "sctap:dtsurn": "DTS URN",
    "sctap:rcsid": "RCS id",
    "sctap:shortId": "Short id",
}

# Lists of linked resources put in reading (or page) order when every value carries an order number.
ORDERED = ("dcterms:hasPart", "sctap:hasStructureItem", "sctap:hasStructureBlock", "sctap:hasSurface",
           "sctap:hasExpression")

# Shown as a navigation bar, not in the table.
NAV = ("sctap:previous", "sctap:next")

STRUCTURE_LABELS = {
    "structureCollection": "Collection",
    "structureItem": "Item",
    "structureBlock": "Paragraph",
    "structureElement": "Element",
}

# Placeholder text in the data that shouldn't be shown as a description.
NO_DESCRIPTION = {"No Description Available", ""}

# Lists longer than this are collapsed in a <details> (still in the HTML, so crawlers see them).
COLLAPSE_AFTER = 25


@dataclass
class Value:
    label: str
    href: str | None = None
    external: bool = False  # True for a link outside the SCTA resource space
    lang: str | None = None
    term: bool = False  # an SCTA IRI with no description of its own (a vocabulary term): shown, not linked
    by: list["Value"] = field(default_factory=list)  # a linked resource's authors (role:AUT), when not the page's


@dataclass
class Row:
    key: str
    label: str
    values: list[Value]
    ordered: bool = False  # render as a numbered list (parts)

    @property
    def collapsed(self) -> bool:
        return len(self.values) > COLLAPSE_AFTER


@dataclass
class Page:
    id: str
    iri: str
    title: str
    types: list[Value]
    important: list[Row] = field(default_factory=list)
    other: list[Row] = field(default_factory=list)
    previous: list[Value] = field(default_factory=list)
    next: list[Value] = field(default_factory=list)
    description: str | None = None
    type_keys: list[str] = field(default_factory=list)  # the compact @type values
    kind: str = ""  # "Expression · Item": type and structure, for the masthead
    authors: list[Value] = field(default_factory=list)
    trail: list[Value] = field(default_factory=list)  # top-level expression, then the direct parent

    def has_type(self, compact: str) -> bool:
        return compact in self.type_keys


def scta_id(iri: str) -> str | None:
    """The SCTA id of an IRI, or None if it isn't an SCTA resource IRI."""
    for prefix in SCTA_RESOURCE:
        if iri.startswith(prefix) and len(iri) > len(prefix):
            return iri[len(prefix):]
    return None


def humanize(key: str) -> str:
    """'sctap:hasStructureBlock' -> 'Has structure block'; a full IRI -> its last segment."""
    if key in LABELS:
        return LABELS[key]
    local = re.split(r"[:/#]", key)[-1] or key
    words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", local).lower()
    return words[:1].upper() + words[1:]


def first_title(obj: dict) -> str | None:
    for t in obj.get("dc:title", []):
        s = t if isinstance(t, str) else t.get("@value", "") if isinstance(t, dict) else ""
        if s.strip():
            return s.strip()
    return None


def _value(v, resource_href) -> Value | None:
    if isinstance(v, dict) and "@id" in v:
        iri = v["@id"]
        if iri in SCTA_RESOURCE:  # the bare namespace: a data error, nothing to link to
            return Value(first_title(v) or iri)
        sid = scta_id(iri)
        if sid is not None:
            # The API gives dc:title to every linked resource that has one. SCTA IRIs without it are
            # vocabulary terms (structureItem, codexTypeManuscript, lectio, ...) that the API answers
            # with 404, so they are shown by id rather than linked.
            if "dc:title" not in v:
                return Value(sid, term=True)
            by = [a for a in (_value(x, resource_href) for x in v.get("role:AUT", [])) if a is not None]
            return Value(first_title(v) or sid, resource_href(sid), by=by)
        return Value(first_title(v) or iri, iri, external=True)
    if isinstance(v, dict):
        s, lang = str(v.get("@value", "")), v.get("@language")
    else:
        s, lang = str(v), None
    if not s.strip():
        return None
    if re.match(r"https?://\S+$", s):
        sid = scta_id(s)
        return Value(s, resource_href(sid)) if sid else Value(s, s, external=True)
    return Value(s, lang=lang)


def _values(vals, resource_href) -> list[Value]:
    out = []
    for v in vals if isinstance(vals, list) else [vals]:
        val = _value(v, resource_href)
        if val is not None:
            out.append(val)
    return out


def _order_key(v: dict):
    for k in ("sctap:totalOrderNumber", "sctap:sectionOrderNumber", "sctap:order"):
        n = v.get(k) if isinstance(v, dict) else None
        if n:
            s = n[0] if isinstance(n, list) else n
            s = s.get("@value", "") if isinstance(s, dict) else str(s)
            return (0, int(s)) if s.isdigit() else (0, s)
    return None


def order_parts(parts: list) -> list:
    """Parts in reading order when every part carries an order number (the API adds them to linked
    resources: totalOrderNumber/sectionOrderNumber for expressions, order for surfaces); otherwise the
    API order (by IRI)."""
    keys = [_order_key(p) for p in parts]
    if parts and all(k is not None for k in keys):
        return [p for _, p in sorted(zip(keys, parts), key=lambda kp: kp[0])]
    return parts


def _sort_text(s: str) -> str:
    """For sorting names and titles: accents and case ignored."""
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c)).casefold()


def order_by_author(parts: list) -> list:
    """Parts by author, then title, when they have authors (a work group's works, which carry no order
    number). Parts without an author come last, by title. A list where none has an author is unchanged."""
    if not any(isinstance(p, dict) and p.get("role:AUT") for p in parts):
        return parts

    def key(p: dict):
        authors = sorted(_sort_text(first_title(a) or a.get("@id", "")) for a in p.get("role:AUT", [])
                         if isinstance(a, dict))
        return (not authors, authors, _sort_text(first_title(p) or p.get("@id", "")), p.get("@id", ""))
    return sorted(parts, key=key)


def build(data: dict, resource_href) -> Page:
    """resource_href(id) -> the URL of this app's page for an SCTA id."""
    iri = data.get("@id", "")
    the_id = scta_id(iri) or iri
    types = data.get("@type", [])
    types = types if isinstance(types, list) else [types]
    page = Page(
        id=the_id,
        iri=iri,
        title=first_title(data) or the_id,
        types=[Value(humanize(t)) for t in types],
        type_keys=list(types),
    )
    for key in ("dc:description", "sctap:longTitle"):
        for d in data.get(key, []):
            text = (d.get("@value") if isinstance(d, dict) else str(d)) or ""
            if text.strip() not in NO_DESCRIPTION and text.strip() != page.title:
                page.description = text.strip()
                break
        if page.description:
            break

    structure = [scta_id(v.get("@id", "")) for v in data.get("sctap:structureType", []) if isinstance(v, dict)]
    level = data.get("sctap:level", [])
    top = data.get("sctap:isPartOfTopLevelExpression", [])
    kind = [humanize(t) for t in types]
    if "sctar:expression" in types and not top and level[:1] == ["1"]:
        kind.append("Top level")
    elif structure and structure[0] in STRUCTURE_LABELS:
        kind.append(STRUCTURE_LABELS[structure[0]])
    page.kind = " · ".join(kind)
    page.authors = _values(data.get("role:AUT", []), resource_href)
    own_authors = {a.href for a in page.authors}
    trail = _values(top, resource_href)
    for parent in _values(data.get("dcterms:isPartOf", []), resource_href):
        if all(parent.href != t.href for t in trail):
            trail.append(parent)
    page.trail = trail

    for key in NAV:
        setattr(page, key.split(":")[1], _values(data.get(key, []), resource_href))
    for v in page.authors + page.trail + page.previous + page.next:  # the masthead names no part authors
        v.by = []

    rows = {}
    for key, vals in data.items():
        if key.startswith("@") or key in NAV:
            continue
        ordered = key == "dcterms:hasPart"
        if key in ORDERED and isinstance(vals, list):
            sorted_vals = order_parts(vals)
            ordered = ordered or sorted_vals is not vals
            if sorted_vals is vals:
                sorted_vals = order_by_author(vals)
            vals = sorted_vals
        values = _values(vals, resource_href)
        for v in values:  # a part's author is worth showing only when it isn't the page's own
            if v.by and {a.href for a in v.by} <= own_authors:
                v.by = []
        if key == "dc:description":
            values = [v for v in values if v.label.strip() not in NO_DESCRIPTION]
        if values:
            rows[key] = Row(key, humanize(key), values, ordered=ordered)
    page.important = [rows.pop(k) for k in IMPORTANT if k in rows]
    page.other = sorted(rows.values(), key=lambda r: (r.label.lower(), r.key))
    return page


@dataclass
class Triple:
    key: str  # the compact predicate, as the API gives it ("rdf:type" for @type)
    predicate: str  # its full IRI
    object: str  # an IRI or a literal's text
    iri: bool
    href: str | None = None  # this app's data view of an SCTA object
    note: str | None = None  # a literal's language or datatype


def expand(key: str, context: dict) -> str:
    """'dc:title' -> 'http://purl.org/dc/elements/1.1/title', with the prefixes in the description's @context."""
    prefix, _, local = key.partition(":")
    ns = context.get(prefix)
    return ns + local if isinstance(ns, str) and not local.startswith("//") else key


def data_rows(data: dict, data_href) -> list[Triple]:
    """The concise description as one row per triple: predicates in order (rdf:type first), then objects.
    data_href(id) -> the data view of an SCTA id."""
    ctx = data.get("@context", {}) if isinstance(data.get("@context"), dict) else {}
    rdf_type = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
    out = []
    types = data.get("@type", [])
    for t in types if isinstance(types, list) else [types]:
        iri = expand(t, ctx)
        sid = scta_id(iri)
        out.append(Triple("rdf:type", rdf_type, iri, True, data_href(sid) if sid else None))
    for key in sorted(k for k in data if not k.startswith("@")):
        vals = data[key]
        for v in vals if isinstance(vals, list) else [vals]:
            if isinstance(v, dict) and "@id" in v:
                sid = scta_id(v["@id"])
                out.append(Triple(key, expand(key, ctx), v["@id"], True, data_href(sid) if sid else None))
            elif isinstance(v, dict):
                note = v.get("@language") or (v.get("@type") and expand(v["@type"], ctx))
                out.append(Triple(key, expand(key, ctx), str(v.get("@value", "")), False, note=note))
            else:
                out.append(Triple(key, expand(key, ctx), str(v), False))
    return out


def incoming_items(data: dict, resource_href) -> list[Value]:
    return _values(data.get("items", []), resource_href)


def alternate_formats(the_id: str, api_origin: str, concise: bool = False) -> list[tuple[str, str, str]]:
    """(media type, label, URL) for each RDF representation of the description (or of the concise one)."""
    base = f"{api_origin}/api/resource/v1/resources/{id_path(the_id)}"
    if concise:
        return [(m, label, url.replace("?format=", "?view=concise&format="))
                for m, label, url in alternate_formats(the_id, api_origin)]
    return [
        ("application/ld+json", "JSON-LD", f"{base}?format=jsonld"),
        ("text/turtle", "Turtle", f"{base}?format=ttl"),
        ("application/rdf+xml", "RDF/XML", f"{base}?format=rdf"),
        ("application/n-triples", "N-Triples", f"{base}?format=nt"),
    ]
