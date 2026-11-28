# The scta.info theme

scta.info is built from several apps behind Traefik (the catalogue, scta-api, later the docs at
`/docs`). To look like one site, they share two files kept here:

| File | What |
| --- | --- |
| `scta-theme.css` | Design tokens (CSS custom properties) and the shared components: header, footer, buttons, cards, sections, property tables, panels. |
| `site.json` | The site's name, tagline, header navigation and footer columns. Paths starting with `/` are on the public origin. |

The catalogue serves both at `/theme/scta-theme.css` and `/theme/site.json`.

## Rules

- **Change tokens, not app CSS.** Colours, fonts, widths and radii are `--scta-*` variables. App CSS
  may lay out its own pages but uses the tokens and the `scta-` components rather than new colours.
- **No web fonts, no images in the theme.** Pages proxied through scta-api (`/resource/...`) can't load
  this app's assets, so the theme must look complete when inlined. The mark is inline SVG
  (`templates/_mark.html`).
- **Header and footer come from `site.json`.** Change a nav link there and every app picks it up.
- **Keep the original identity:** ink and charcoal (from the first scta.info), wide-spaced uppercase
  labels (`.scta-eyebrow`, `.scta-band`), serif reading text, and the manuscript's rubric red and lapis
  blue as the only accents.

## Using it in another app (docs)

For now, copy `scta-theme.css`, `site.json` and `_mark.html`, and render the same header and footer
markup as `templates/base.html` (`.scta-header`, `.scta-nav`, `.scta-footer`). A static-site generator
can inline the CSS the same way. When the docs app exists, move these files to a small shared repo (or
serve them from one path, such as `scta.info/theme/`, through Traefik) so there is one copy.

## Tokens

| Token | Use |
| --- | --- |
| `--scta-ink` `#121417` | header, headings, the caption band |
| `--scta-charcoal` `#282e34` | footer, dark sections (the old site's slate) |
| `--scta-paper` / `--scta-parchment` | page background / quiet bands (mastheads, alternating sections) |
| `--scta-rubric` `#9e3128` | the accent: eyebrows, primary buttons, the header rule |
| `--scta-lapis` `#2b4c80` | links |
| `--scta-serif` / `--scta-sans` / `--scta-mono` | reading text / UI labels and navigation / ids and code |
