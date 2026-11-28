# scta-catalogue

(Started as scta-site2; renamed 2026-11-27: this app is the human-facing catalogue, while "the site" is scta.info as a whole, assembled from several apps by Traefik routes.)

The server-rendered HTML catalogue of SCTA resources: one page per resource at `/resource/{id}`
(`lectio1`, `lectio1/critical/transcription`, `peter-plaoul`, `reims/1r`, …).

It is a **client of the scta-api resource API** and nothing else. Every page comes from
`GET {SCTA_API_ORIGIN}/api/resource/v1/resources/{id}` (plus, on a person page,
`/api/resource/v1/incoming/{id}?property=role:AUT&type=sctar:expression`). No SPARQL, no shared code
with scta-api. That makes it a real test of the API: if the page needs something, the API has to give it.

Pages are full HTML for crawlers (no client-side fetching). Each page has:

- the title, the type(s), the SCTA URI;
- previous/next links; a table with the important properties first (title, author, part of, parts,
  manifestations, transcriptions, structure type, level), then all the others;
- linked SCTA resources as links to their pages, labelled with their `dc:title`; external IRIs
  (Wikidata, DBpedia, GitHub) as external links; untitled SCTA IRIs (vocabulary terms such as
  `structureItem`) as plain ids, because the API has no description for them;
- the API's JSON-LD, unchanged, in `<script type="application/ld+json">`;
- `<link rel="alternate">` for JSON-LD, Turtle, RDF/XML and N-Triples (the API's `?format=` URLs);
- on a person page, the expressions with that person as author, 50 per page (`?works=<offset>`);
- **viewer links**: the applications that can display this resource (see below).

The app also serves the scta.info **landing page** at `/` (the old scta.info front page, rewritten),
with its images under `/assets/`.

## Viewers

The SCTA is the data; viewers display it. Viewers are a display concern, so the catalogue decides
them (`src/scta_catalogue/viewers.py`), from the resource description alone:

| Viewer | For | URL |
| --- | --- | --- |
| LombardPress Reader | top-level expressions, items, paragraphs (anchor on the item page) | `reader.lombardpress.org/text/{top}[/{item}][#{paragraph}]` |
| SCTA Reading Room | expressions, manifestations, transcriptions, persons, work groups, codices, surfaces, articles | `scta.lombardpress.org/res?resourceid={IRI}` |
| Mirador | expressions and work groups with a one-segment id (it loads `scta.info/iiif/{id}/collection`) | `mirador.scta.info/?resourceid={id}` |

The Reader has built only some texts, so its sitemap (`SCTA_READER_SITEMAP`) is fetched once a day and
a Reader link is shown only for pages in it. If the sitemap can't be fetched, the link is shown anyway.
This is the app's only request that doesn't go to scta-api; it concerns the viewer, not SCTA data.

To add a viewer: a `Viewer` in `viewers.py`, a rule in `links()`, a test.

## Theme

The look, header and footer are shared with the other scta.info apps (scta-docs for `/docs` and
`/community`) through the [scta-theme](../scta-theme/README.md) package: templates extend
`scta_theme/layout.html`. Locally, `SCTA_SITE_ROUTES` sends `/docs` and `/community` links to
scta-docs's port (set in the launch configuration).

## How it fits with scta-api

`scta.info/resource/{id}` is answered by scta-api, with content negotiation. RDF clients get RDF from
scta-api; a `text/html` request is proxied to this app (scta-api's `SCTA_HTML_ORIGIN`), with
`X-Forwarded-Proto`/`X-Forwarded-Host` set. Every link this app writes uses that public origin, so the
proxied page links back through scta.info. The contract between the two is
`../scta-api/docs/resource-api.md`. What this client would like the API to add is in
[NOTES-for-scta-api.md](NOTES-for-scta-api.md).

Only `/resource/...` is proxied, so a resource page can't load assets from this app: the theme CSS is
inlined, and the logo is inline SVG. Only the landing page uses `/assets/` (it is served directly).

## Run

```bash
python3.13 -m venv .venv
.venv/bin/pip install -e ../scta-theme -e '.[dev]'
.venv/bin/uvicorn scta_catalogue.app:app --app-dir src --reload --port 8020
```

Or the `scta-catalogue` configuration in `../.claude/launch.json`. Then open http://localhost:8020/resource/lectio1.

Settings (environment):

| Variable | Default | |
| --- | --- | --- |
| `SCTA_API_ORIGIN` | `http://localhost:8010` | where scta-api runs |
| `SCTA_PUBLIC_ORIGIN` | (from the request) | origin for every link; otherwise the request's, honouring `X-Forwarded-*` |
| `SCTA_API_TIMEOUT` | `30` | seconds |
| `SCTA_WORKS_PAGE_SIZE` | `50` | works per page on a person page |
| `SCTA_SITE_ROUTES` | (none) | local only: other apps' origins by path prefix, e.g. `/docs=http://localhost:8030,/community=http://localhost:8030` |
| `SCTA_READER_SITEMAP` | `https://reader.lombardpress.org/sitemap.txt` | which Reader pages exist; empty to skip the check |

Visited directly (no forwarded headers, no `SCTA_PUBLIC_ORIGIN`), resource links point to this app
and the RDF links to `SCTA_API_ORIGIN`.

Behind scta-api, end to end:

```bash
cd ../scta-api && SCTA_HTML_ORIGIN=http://localhost:8020 .venv/bin/uvicorn scta_api.app:app --port 8010
```

```bash
curl -H 'Accept: text/html' http://localhost:8010/resource/lectio1
```

## Tests

```bash
.venv/bin/pytest
```

The tests mock scta-api with `httpx.MockTransport`, serving the contract's example responses
(copied from `../scta-api/docs/examples/resource/` into `tests/fixtures/`).

## Errors

API 404 (or 400) → 404 page. API unreachable → 503 page. Any other API error → 502 page.

## Later

Caching per nightly build; pre-building the top tier (work groups, authors, expressions) with a sitemap;
an author's top-level works on person pages (needs the API, see the notes).

Parts are shown in reading order and with their authors (from the facts the API adds to linked resources),
and `/resource/{id}?view=concise` is the data view: the resource's own predicates and objects as a table.
