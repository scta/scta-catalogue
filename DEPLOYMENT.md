# Deploying scta-catalogue: checklist

What remains before (and after) the catalogue goes live. Written 2026-11-28; tick items as they are done.
The catalogue is reached through scta-api: Traefik sends `scta.info/resource/{id}` to scta-api, which proxies
browser (text/html) requests here. So it goes live with scta-api's `/resource/{id}` switch; the overall order
and the API's steps are in `../scta-api/DEPLOYMENT.md`.

## Where things stand (2026-11-28)

Local git, no remote; 39 tests pass. **Trial takeover on scta.info since 2026-11-28** (Nomad `scta-catalogue`, image
`cc11d14`): the landing page and `/resource/{id}` (through scta-api). Stop it with `nomad job stop scta-catalogue`:
its job carries all three routes, so scta.info goes back to sctasite. Built only from the resource API (`/api/resource/v1`), with
the API's JSON-LD embedded; parts in reading order, work-group parts by author; viewer links; a data view
(`?view=concise`); the landing page at `/`. Look and layout from the scta-theme package.

## 1. Before going live

- [ ] **Remotes for this repo and for scta-theme** (`../ISSUES.md` #1). No longer blocks the image (below).
- [x] **Container image** (2026-11-28). `scripts/build-image.sh` packs scta-theme's last commit into a wheel in
  `vendor/` (gitignored; nothing written into ../scta-theme) and builds for linux/amd64; `--push` pushes
  `docker.io/jeffreycwitt/scta-catalogue:<commit>` and `:latest`, and refuses with uncommitted changes in either
  repo. Python 3.13 slim, ordinary user, port 8000, `/health` (doesn't call the API). ~70 MB of memory.
  Pushed: `cc11d14` (scta-theme `0c94dbb`).
- [x] **Nomad job** `../scta-nomad/jobs/scta-catalogue.nomad` (deployed 2026-11-28): 2 instances, 128 MB
  reserved / 256 MB cap, `SCTA_API_ORIGIN=https://scta.info` (scta-api's public address; no internal address
  needed). scta-api reaches this service at `SCTA_HTML_ORIGIN=https://scta.info/_catalogue`, the job's
  `cat-internal` Traefik route (prefix stripped, cluster addresses only; 403 from anywhere else, the VPN
  included), balanced over the healthy instances. Since 2026-11-29; before, a Consul template in scta-api's job
  used the first instance only and restarted scta-api whenever the catalogue moved. Planned environment, for reference:
  - `SCTA_API_ORIGIN`: scta-api's internal address (the only data source).
  - `SCTA_PUBLIC_ORIGIN=https://scta.info`, or rely on the `X-Forwarded-Proto/Host` scta-api sends.
  - `SCTA_READER_SITEMAP` (default the LombardPress Reader's sitemap): the one outside request; the job needs
    outbound access to reader.lombardpress.org, or set it empty to skip the check.
  - `SCTA_API_TIMEOUT`, `SCTA_WORKS_PAGE_SIZE` if the defaults (30 s, 50) don't suit.
- [x] **Routing, as a trial** (2026-11-28): the catalogue job's tags route `/` and `/assets/` here and
  `/resource/` to scta-api, priority 100 over sctasite. Checked on scta.info: landing page, item, work, work
  group, data view and 404 pages for browsers; the four RDF formats for RDF clients; `/iiif/`, `/docs/`,
  `/api/interpretation/` unchanged. For the real switch, decide whether these rules stay in this job (one stop
  undoes everything) or move `/resource/` to scta-api's job. Originally: no public Traefik rule is needed for resource pages: scta-api proxies them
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
