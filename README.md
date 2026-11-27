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
- on a person page, the expressions with that person as author, 50 per page (`?works=<offset>`).

## How it fits with scta-api

`scta.info/resource/{id}` is answered by scta-api, with content negotiation. RDF clients get RDF from
scta-api; a `text/html` request is proxied to this app (scta-api's `SCTA_HTML_ORIGIN`), with
`X-Forwarded-Proto`/`X-Forwarded-Host` set. Every link this app writes uses that public origin, so the
proxied page links back through scta.info. The contract between the two is
`../scta-api/docs/resource-api.md`. What this client would like the API to add is in
[NOTES-for-scta-api.md](NOTES-for-scta-api.md).

Only `/resource/...` is proxied, so a page can't load assets from this app: the CSS is inline.

## Run

```bash
python3.13 -m venv .venv
.venv/bin/pip install -e '.[dev]'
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
reading order of parts (needs the API, see the notes).
