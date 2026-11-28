# What scta-catalogue would like from the resource API

Found while building the v1 catalogue pages against `docs/resource-api.md` (2026-11-27). None of these
block v1: the pages render, with the workarounds noted.

## 1. Reading order of linked parts (most wanted) — DONE 2026-11-28

The API now gives each linked resource its order numbers (`totalOrderNumber`, `sectionOrderNumber`, `order`)
and its `role:AUT` with the author's title; the catalogue sorts parts, structure items and blocks, and surfaces,
and shows a part's author when it isn't the page's own. Work-group parts carry no order number, so they stay
in API order (by IRI); sorting them by author or title would be a catalogue choice. The original note:

`dcterms:hasPart` (and `sctap:hasStructureItem`, `sctap:hasSurface`, `sctap:hasExpression`) give each
linked resource only `{"@id", "dc:title"}`, sorted by IRI. So the parts of `plaoulcommentary` show as
`deIncarnatione, pp-deCaritate, pp-deFide, …`, and a codex's surfaces as `100r, 100v, 101r, …` before `1r`.
That isn't reading order, and the client can't fix it without a request per part.

**Ask:** add the order number of each linked resource next to its title, as extra triples like the
titles: `sctap:totalOrderNumber` / `sctap:sectionOrderNumber` for expression parts, `sctap:order` for
surfaces. scta-catalogue already sorts by `totalOrderNumber`/`sectionOrderNumber` when every part carries one
(`view.order_parts`). Add `sctap:order` to that when the API adds it.

## 2. Vocabulary terms answer 404

Values such as `sctap:structureType` → `http://scta.info/resource/structureItem`, `structureBlock`,
`sctap:expressionType` → `lectio`, `paragraph`, `sctap:codexType` → `codexTypeManuscript` are SCTA IRIs
with no triples as subject. The API returns 404 for them, and they have no `dc:title`.

**Workaround:** scta-catalogue links an SCTA IRI only when the API gave it a `dc:title` (the contract
promises one whenever the graph has one); the others are shown as plain ids.
**Ask:** describe these terms in the graph (at least `dc:title`/`rdfs:label`, ideally a page), or say in
the contract how a client can tell a term from a resource.

## 3. An author's works, not every part

`/incoming/peter-plaoul?property=role:AUT&type=sctar:expression` returns every expression with that
author, so every lectio and paragraph-level part too, alphabetically. The person page shows that list,
paged ("parts of works included"), but what a reader wants is the top-level works.

**Ask:** a filter for top-level expressions (e.g. `level=1`, or a "has no `isPartOf` an expression"
flag), or a dedicated endpoint (the contract's "Open" section already expects this). A total count would
also help the pager, if it can be made cheap.

## 4. Data errors seen (scta-rdf build, not the API)

- `l1-cpspfs`: `sctap:previous` is the bare namespace `http://scta.info/resource/` (with `dc:title`
  "Liber 1"). scta-catalogue shows it as text, unlinked.
- `reims/1r`: the linked `reims/1r/item1` has `dc:title` `[""]`. scta-catalogue falls back to the id. The API
  could leave out empty literals, or keep passing them through as now (the client copes).

## 5. Smaller things

- **Labels for properties and types.** scta-catalogue hardcodes a few labels (`role:AUT` → "Author") and
  humanizes the rest from the compact IRI. If `scta-rdf-schema` labels were available (in the API's
  description of the API, or a `/vocab` endpoint), clients wouldn't need their own list.
- **Assets through the proxy.** scta-api proxies only `/resource/{id}` to the HTML client, so the page
  can't load its own CSS/JS/images; scta-catalogue inlines its CSS. If the site later needs assets, scta-api
  (or Traefik) should route a prefix such as `/site/` to it.
- The proxy forwards query parameters (scta-catalogue uses `?works=<offset>` for paging on person pages);
  please keep doing that.
