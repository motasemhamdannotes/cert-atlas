# Cert Atlas

A public cybersecurity certification hub: every cert mapped by **track** (Offensive, Defensive, GRC, Leadership) and **level** (Entry → Expert), with target job title, prerequisites, recent exam changes, and study notes where they exist. Built by Motasem Hamdan; sibling project to Sigma Watch.

Stack: Python 3.12 · FastAPI · Jinja2 server-rendered pages · no database · no JavaScript · Docker.

## Pages

| Route | What it is |
|---|---|
| `/` | Landing: the level × track cert map, starting points, the three destinations, contact cards |
| `/certifications` | Catalog tables (same columns as the original spreadsheet), filter by track / level / notes, search |
| `/certifications/{slug}` | One cert: facts, study notes CTA, recent update + source, where it sits in its track |
| `/paths` | Entry → Expert ladder per track |
| `/resources` | Hub for prep resources, coaching, learning tracks |
| `/about` | How the catalog is built |
| `/api/certifications[/{slug}]` | JSON API (same filters as the catalog); docs at `/api/docs` |
| `/sitemap.xml`, `/robots.txt`, `/healthz` | SEO and ops |

## Why there is no database

The catalog is ~64 hand-curated records that change a few times a month. A JSON file loaded at startup is the whole data layer. This removes, by construction, the three things that broke the Sigma Watch deploy: a DB password that can drift between two places, a Docker volume that survives a re-upload with old state in it, and a migration step someone forgets. The container is stateless: rebuild it any time, nothing is lost.

The loader validates the file strictly at startup (empty fields, unknown level/track, duplicate slugs, non-https URLs, a researched cert without "Coming Soon" notes). A bad edit makes the container **fail to start** with a precise message, instead of serving a half-empty page with HTTP 200.

## Editing the catalog

Everything lives in `backend/app/data/certifications.json`. Per cert:

```json
{
  "slug": "oscp",                      // URL: /certifications/oscp. Lowercase-hyphenated, unique. Don't change once indexed.
  "name": "OSCP",
  "full_name": "OffSec Certified Professional (PEN-200)",
  "provider": "OffSec",
  "domain": "offensive",               // offensive | defensive | grc | leadership
  "job_title": "Penetration Tester",
  "level": "Intermediate",             // Entry | Intermediate | Advanced | Expert
  "prerequisites": "…",
  "study_notes": {"status": "available", "label": "OSCP Notes", "url": "https://buymeacoffee.com/notescatalog/e/165578"},
  "recent_update": "…",
  "update_source": "https://…",        // or null
  "official_url": "https://www.offsec.com",
  "origin": "sheet",                   // sheet (from your spreadsheet) | research (added later)
  "order": 1                           // sort order inside its level
}
```

- **Publishing notes for a "Coming Soon" cert:** set `study_notes` to `{"status": "available", "label": "X Notes", "url": "https://…"}` **and** change `origin` to `"sheet"` (the validator forbids notes on `research` rows, to enforce the "researched = Coming Soon" rule).
- **After a review pass,** bump the top-level `"reviewed"` date; it appears in the footer, every detail page and the sitemap `lastmod`.
- Validate before deploying: `cd backend && python -c "from app.catalog import load_catalog; print(len(load_catalog().certs))"`.

Then rebuild: `docker compose -f docker-compose.yml -f docker-compose.local-proxy.yml up -d --build`.

## Links and branding

- The three destinations (prep resources, coaching, membership) are in `backend/app/links.py`. Every template reads from there.
- Name, site URL, YouTube, website, store and GitHub come from `.env`. `GITHUB_URL` empty = the GitHub card is hidden; set it and restart to show it.
- Track colours and the whole design system are CSS variables at the top of `backend/app/static/style.css`.

## Deploy (VPS with Apache already on 80/443)

```bash
git clone <your repo> /var/www/html/certs.motasem-notes.net/cert-atlas
cd /var/www/html/certs.motasem-notes.net/cert-atlas
cp .env.example .env && nano .env            # set SITE_URL to the real https origin
docker compose -f docker-compose.yml -f docker-compose.local-proxy.yml config -q   # validate first
docker compose -f docker-compose.yml -f docker-compose.local-proxy.yml up -d --build
curl -s http://127.0.0.1:8020/healthz        # → ok
```

Then add the vhost from `deploy/apache.conf.example`, `a2ensite` it, and run `certbot --apache -d certs.motasem-notes.net`. Port 8020 avoids Sigma Watch's 8010; change `WEB_HOST_PORT` if needed.

## Updating the deployed app

1. Update files **in place** (`git pull` or `rsync`). Never delete the folder and re-upload it: that's how `.env` got merge-conflict markers last time.
2. `.env` is gitignored. If `git pull` complains about local changes in a tracked file (e.g. you hand-edited `base.html` on the server), run `git diff` first, then `git stash` → `git pull` → `git stash pop` to keep the edit, or `git checkout -- <file>` to drop it.
3. Validate with `docker compose … config -q`, then `up -d --build`.
4. After renaming the compose project or moving folders, run `docker ps -a` and remove orphaned containers from the old name. A forgotten parallel stack was the real cause of Sigma Watch's "impossible" DNS failures.

## Adding Google Analytics (or any third-party script)

The Content-Security-Policy only allows scripts from this site, so a pasted GA snippet will be silently blocked. GA4's snippet has two parts: an external loader and an **inline** config block, and inline scripts are blocked too. To make it work without weakening the policy to `'unsafe-inline'`:

1. Put the config block's JavaScript (the `window.dataLayer… gtag('config', 'G-XXXX')` lines, without `<script>` tags) in `backend/app/static/ga.js`.
2. In `base.html` before `</head>`: `<script async src="https://www.googletagmanager.com/gtag/js?id=G-XXXX"></script>` and `<script src="/static/ga.js"></script>`.
3. In `.env`: `CSP_EXTRA_SCRIPT_SRC=https://www.googletagmanager.com` and `CSP_EXTRA_CONNECT_SRC=https://www.google-analytics.com https://*.google-analytics.com https://*.analytics.google.com`.

Same caveat as Sigma Watch: a third-party analytics script on a security site is a trade-off worth making consciously.

## Tests

```bash
cd backend && pip install -r requirements-dev.txt && pytest -q
```

They validate the data file (all columns filled, researched certs are "Coming Soon", the 32 notes links from the original sheet are intact), make sure the loader rejects broken edits, and render every page asserting **counts of real content** (map chips, table rows, every detail page), so an empty table can't pass as HTTP 200.

## Fonts

Loaded from Google Fonts (Chakra Petch, Rajdhani, JetBrains Mono). If that request fails or you self-host later, the CSS falls back to condensed system fonts. To self-host, drop the `.woff2` files in `static/fonts/`, add `@font-face` rules, and remove the Google Fonts `<link>` and the two font origins from the CSP in `main.py`.
