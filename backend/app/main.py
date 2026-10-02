"""Cert Atlas: FastAPI app, server-rendered with Jinja2. No database, no JS."""
from __future__ import annotations

from datetime import date
from pathlib import Path
from xml.sax.saxutils import escape

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.exceptions import HTTPException as StarletteHTTPException

from .catalog import (
    DOMAIN_META, DOMAINS, LEVEL_META, LEVELS, NOTES_AVAILABLE, NOTES_COMING_SOON, get_catalog,
)
from .config import get_settings
from .links import DESTINATIONS, author_links

BASE = Path(__file__).parent
settings = get_settings()
catalog = get_catalog()  # validated at import: a bad JSON edit fails startup

app = FastAPI(
    title=f"{settings.site_name} API",
    description="Cybersecurity certification catalog: job roles, levels, prerequisites and study notes.",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)
app.mount("/static", StaticFiles(directory=BASE / "static"), name="static")


def build_templates() -> Jinja2Templates:
    t = Jinja2Templates(directory=str(BASE / "templates"))
    g = t.env.globals
    g["S"] = settings
    g["DOMAIN_META"] = DOMAIN_META
    g["DOMAINS"] = DOMAINS
    g["LEVELS"] = LEVELS
    g["LEVEL_META"] = LEVEL_META
    g["DEST"] = DESTINATIONS
    g["AUTHOR_LINKS"] = author_links(settings)
    g["REVIEWED"] = catalog.reviewed
    g["STATS"] = catalog.stats()
    g["YEAR"] = date.today().year
    return t


templates = build_templates()


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    script_src = " ".join(filter(None, ["'self'", settings.csp_extra_script_src]))
    connect_src = " ".join(filter(None, ["'self'", settings.csp_extra_connect_src]))
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        f"script-src {script_src}; connect-src {connect_src}; "
        "style-src 'self' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    )
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    resp.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return resp


def render(request: Request, name: str, status_code: int = 200, **ctx) -> HTMLResponse:
    ctx.setdefault("path", request.url.path)
    return templates.TemplateResponse(request, name, ctx, status_code=status_code)


# ---- pages -----------------------------------------------------------------
@app.get("/", response_class=HTMLResponse)
def home(request: Request):
    return render(request, "index.html", matrix=catalog.matrix())


@app.get("/certifications", response_class=HTMLResponse)
def certifications(request: Request, domain: str = "", level: str = "", notes: str = "", q: str = ""):
    rows = catalog.filter(domain=domain or None, level=level or None, notes=notes or None, q=q or None)
    return render(
        request, "catalog.html",
        certs=rows,
        f={"domain": domain if domain in DOMAIN_META else "",
           "level": level if level in LEVELS else "",
           "notes": notes if notes in (NOTES_AVAILABLE, NOTES_COMING_SOON) else "",
           "q": q.strip()},
        filtered=bool(domain or level or notes or q),
    )


@app.get("/certifications/{slug}", response_class=HTMLResponse)
def cert_detail(request: Request, slug: str):
    cert = catalog.get(slug)
    if cert is None:
        raise HTTPException(status_code=404)
    return render(request, "cert_detail.html", cert=cert, next_steps=catalog.next_steps(cert),
                  ladder=catalog.ladder(cert.domain))


@app.get("/paths", response_class=HTMLResponse)
def paths(request: Request):
    return render(request, "paths.html", ladders={d: catalog.ladder(d) for d in DOMAINS})


@app.get("/resources", response_class=HTMLResponse)
def resources(request: Request):
    return render(request, "resources.html")


@app.get("/about", response_class=HTMLResponse)
def about(request: Request):
    return render(request, "about.html")


# ---- JSON API --------------------------------------------------------------
def _cert_json(c) -> dict:
    return {
        "slug": c.slug, "name": c.name, "full_name": c.full_name, "provider": c.provider,
        "domain": c.domain, "level": c.level, "job_title": c.job_title,
        "prerequisites": c.prerequisites,
        "study_notes": {"status": c.notes_status, "label": c.notes_label, "url": c.notes_url},
        "recent_update": c.recent_update, "update_source": c.update_source,
        "official_url": c.official_url,
        "url": f"{settings.site_url}/certifications/{c.slug}",
    }


@app.get("/api/certifications")
def api_list(domain: str = "", level: str = "", notes: str = "", q: str = ""):
    rows = catalog.filter(domain=domain or None, level=level or None, notes=notes or None, q=q or None)
    return {"reviewed": catalog.reviewed, "count": len(rows), "certifications": [_cert_json(c) for c in rows]}


@app.get("/api/certifications/{slug}")
def api_get(slug: str):
    c = catalog.get(slug)
    if c is None:
        return JSONResponse({"detail": "not found"}, status_code=404)
    return _cert_json(c)


# ---- SEO & ops -------------------------------------------------------------
@app.get("/robots.txt", response_class=PlainTextResponse)
def robots():
    return (
        "User-agent: *\nAllow: /\nDisallow: /api/\n"
        f"Sitemap: {settings.site_url}/sitemap.xml\n"
    )


@app.get("/sitemap.xml")
def sitemap():
    lastmod = catalog.reviewed or date.today().isoformat()
    urls = ["/", "/certifications", "/paths", "/resources", "/about"]
    urls += [f"/certifications/{c.slug}" for c in catalog.certs]
    body = "".join(
        f"<url><loc>{escape(settings.site_url + u)}</loc><lastmod>{lastmod}</lastmod></url>" for u in urls
    )
    xml = ('<?xml version="1.0" encoding="UTF-8"?>'
           f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{body}</urlset>')
    return Response(xml, media_type="application/xml")


@app.get("/healthz", response_class=PlainTextResponse)
def healthz():
    return "ok"


@app.exception_handler(StarletteHTTPException)
async def not_found(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404 and not request.url.path.startswith("/api/"):
        return render(request, "404.html", status_code=404)
    return JSONResponse({"detail": exc.detail}, status_code=exc.status_code)
