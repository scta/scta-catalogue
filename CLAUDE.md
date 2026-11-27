# scta-catalogue

The server-rendered HTML catalogue of SCTA resources. Read `README.md` first, and `../CLAUDE.md` for the
ecosystem map and `../REDESIGN.md` for the decisions behind it.

## Rules

- **Read only the scta-api resource API, over HTTP.** No SPARQL, and never import scta-api code. If a page
  needs data the API doesn't give, write it in `NOTES-for-scta-api.md`; don't work around it.
- **The contract is `../scta-api/docs/resource-api.md`.** Rely on its JSON-LD rules only: every value is
  an array; a linked resource is `{"@id", "dc:title"?}`; a literal is a string or `{"@value", …}`; an
  SCTA id is the part after `/resource/`. Change the contract before relying on anything new.
- **Don't modify `../scta-api`.** That is another project.
- **Full HTML on the server.** No client-side fetching of the main content: crawlers must get the page.
- **Embed the API's JSON-LD unchanged** (only `<` escaped as `<` so it can't close the script).
- **Links use the public origin** (`SCTA_PUBLIC_ORIGIN`, else `X-Forwarded-Proto`/`-Host`, else the
  request). scta-api proxies only `/resource/...` here, so no static files: keep CSS inline.
- **No extra request per linked resource.** A page is one API call (two on a person page).
- Keep it plain: FastAPI + Jinja2 + httpx, minimal CSS.

## Layout

- `src/scta_catalogue/api.py`: the API client (NotFound / Unreachable / ApiError).
- `src/scta_catalogue/view.py`: JSON-LD → what the template shows (property order, labels, links).
- `src/scta_catalogue/app.py`: routes, origin handling, error pages.
- `src/scta_catalogue/templates/`: Jinja2.
- `tests/`: pytest; scta-api is mocked with `httpx.MockTransport` serving `tests/fixtures/`.

Run on port 8020 (`scta-catalogue` in `../.claude/launch.json`); scta-api is on 8010. `.venv/bin/pytest` for tests.
Git: local repo, no remote; don't push.
