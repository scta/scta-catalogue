# scta-catalogue

The server-rendered HTML catalogue of SCTA resources. Read `README.md` first, and `../CLAUDE.md` for the
ecosystem map and `../archived/REDESIGN-2026-11.md` for the decisions behind it.

## Rules

- **Read only the scta-api resource API, over HTTP.** No SPARQL, and never import scta-api code. If a page
  needs data the API doesn't give, add it to "Asked by scta-catalogue" in `../scta-nomad/deploy/scta-api.md`; don't work around it. The one
  other request is the LombardPress Reader's sitemap (which Reader pages exist): viewer data, not SCTA data.
- **The contract is `../scta-api/docs/resource-api.md`.** Rely on its JSON-LD rules only: every value is
  an array; a linked resource is `{"@id", "dc:title"?, "sctap:totalOrderNumber"?, "sctap:sectionOrderNumber"?, "sctap:order"?, "role:AUT"?}`
  (`view=concise`: `{"@id"}` alone); a literal is a string or `{"@value", …}`; an
  SCTA id is the part after `/resource/`. Change the contract before relying on anything new.
- **Don't modify `../scta-api`.** That is another project.
- **Full HTML on the server.** No client-side fetching of the main content: crawlers must get the page.
- **Embed the API's JSON-LD unchanged** (only `<` escaped as `\u003c` so it can't close the script).
- **Links use the public origin** (`SCTA_PUBLIC_ORIGIN`, else `X-Forwarded-Proto`/`-Host`, else the
  request). scta-api proxies only `/resource/...` here, so resource pages use no static files: the theme
  is inlined and the mark is inline SVG. Only the landing page (`/`, served directly) uses `/assets/`.
- **No extra request per linked resource.** A page is one API call (two on a person page).
- **One look for scta.info.** Layout, header, footer and CSS come from the `../scta-theme` package
  (shared with scta-docs); read its README. Templates extend `base.html` → `scta_theme/layout.html`.
  Page CSS goes in a template's `style` block and uses the `--scta-*` tokens; shared components belong in
  the theme. No web fonts, no CSS framework, no client-side JS for content.
- **Viewers** are decided in `viewers.py` from the description alone (no extra API request).
- Keep it plain: FastAPI + Jinja2 + httpx.

Going live: `../scta-nomad/deploy/scta-catalogue.md` (checklist; reached through scta-api, so it goes live with scta-api's
`/resource/{id}` switch).

## Layout

- `src/scta_catalogue/api.py`: the API client (NotFound / Unreachable / ApiError).
- `src/scta_catalogue/view.py`: JSON-LD → what the template shows (property order, labels, links).
- `src/scta_catalogue/viewers.py`: which viewers can show a resource, and their URLs.
- `src/scta_catalogue/app.py`: routes, origin handling, error pages, the landing page.
- `src/scta_catalogue/assets/`: landing-page images.
- `src/scta_catalogue/templates/`: Jinja2. `data.html` is the data view (`/resource/{id}?view=concise`):
  the concise description as a predicate/object table, noindex, canonical to the catalogue page.
- `tests/`: pytest; scta-api is mocked with `httpx.MockTransport` serving `tests/fixtures/`.

Run on port 8020 (`scta-catalogue` in `../.claude/launch.json`); scta-api is on 8010. `.venv/bin/pytest` for tests.
Git: public at github.com/scta/scta-catalogue (since 2026-12-05).
