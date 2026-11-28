# Deploying scta-catalogue: checklist

What remains before (and after) the catalogue goes live. Written 2026-11-28; tick items as they are done.
The catalogue is reached through scta-api: Traefik sends `scta.info/resource/{id}` to scta-api, which proxies
browser (text/html) requests here. So it goes live with scta-api's `/resource/{id}` switch; the overall order
and the API's steps are in `../scta-api/DEPLOYMENT.md`.

## Where things stand (2026-11-28)

Local git, no remote; 38 tests pass; not deployed. Built only from the resource API (`/api/resource/v1`), with
the API's JSON-LD embedded; parts in reading order, work-group parts by author; viewer links; a data view
(`?view=concise`); the landing page at `/`. Look and layout from the scta-theme package.

## 1. Before going live

- [ ] **Remotes for this repo and for scta-theme** (`../ISSUES.md` #1). The catalogue installs scta-theme with
  pip, so the theme needs a git URL (or a published package) before an image can be built.
- [ ] **Container image.** A Dockerfile that installs scta-theme and this package; build and push like
  scta-interpretation.
- [ ] **Nomad job** `../scta-nomad/jobs/scta-catalogue.nomad`. Environment:
  - `SCTA_API_ORIGIN`: scta-api's internal address (the only data source).
  - `SCTA_PUBLIC_ORIGIN=https://scta.info`, or rely on the `X-Forwarded-Proto/Host` scta-api sends.
  - `SCTA_READER_SITEMAP` (default the LombardPress Reader's sitemap): the one outside request; the job needs
    outbound access to reader.lombardpress.org, or set it empty to skip the check.
  - `SCTA_API_TIMEOUT`, `SCTA_WORKS_PAGE_SIZE` if the defaults (30 s, 50) don't suit.
- [ ] **Routing.** No public Traefik rule is needed for resource pages: scta-api proxies them
  (`SCTA_HTML_ORIGIN` in scta-api's job points here). Only the landing page and `/assets/` need a route of their
  own, and only if the landing page goes live (section 2).
- [ ] **Caching.** Every page is one or two API requests; the API's build-keyed cache (scta-api checklist) covers
  most of the cost. Decide whether pages also get `Cache-Control`/ETag here.

## 2. Before the `/resource/{id}` switch

- [ ] Compare catalogue pages with scta-site's resource pages for each kind of resource (work group, work, item,
  paragraph, manifestation, transcription, person, codex, surface): anything readers rely on that is missing?
- [ ] Check the viewer links from live pages (Reading Room, Mirador, Reader, print).
- [ ] Check error pages through the proxy: 404, and what readers see if scta-api or this app is down (scta-api
  answers 502 when the catalogue is unreachable).
- [ ] Decide whether the catalogue's landing page replaces scta.info's home page (a separate switch, with its own
  Traefik rule for `/` and `/assets/`).

## 3. After launch (not blocking)

- [ ] SEO: pre-build or pre-warm the top tier (work groups, authors, top-level works), a sitemap, noindex the
  long tail.
- [ ] Person pages: list an author's top-level works, not every part (needs the API; `NOTES-for-scta-api.md` #3).
- [ ] Property labels from scta-rdf-schema instead of the hard-coded list (`NOTES-for-scta-api.md` #5).
- [ ] Assets for resource pages, if ever needed, need a route through scta-api or Traefik (today the CSS is inlined).
- [ ] Vocabulary terms will become links once the graph describes them (a data fix; nothing to change here).
