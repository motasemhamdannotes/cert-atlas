"""Route + render tests. They assert counts of real content, not just HTTP 200:
an empty table that returns 200 is exactly the bug class Sigma Watch shipped once."""
import re
import pytest
from fastapi.testclient import TestClient
from app.main import app, catalog
from app.links import DESTINATIONS

client = TestClient(app)
N = len(catalog.certs)

def test_home_renders_every_cert_on_the_map():
    html = client.get("/").text
    assert html.count('class="chip d-') == N
    for d in DESTINATIONS.values():
        assert d["url"] in html
    assert "youtube.com/@MotasemHamdan" in html and "themastermindnotes.com" in html

def test_github_card_hidden_until_configured():
    assert "contact-github" not in client.get("/").text

def test_catalog_lists_every_row():
    assert client.get("/certifications").text.count('class="cert-row') == N

def test_catalog_domain_filter_counts():
    html = client.get("/certifications?domain=grc").text
    assert html.count('class="cert-row') == len(catalog.by_domain("grc"))

def test_catalog_empty_state():
    r = client.get("/certifications?q=zzz-no-match")
    assert r.status_code == 200 and "No certification matches" in r.text
    assert 'name="robots" content="noindex' in r.text

@pytest.mark.parametrize("slug", [c.slug for c in catalog.certs])
def test_every_detail_page(slug):
    r = client.get(f"/certifications/{slug}")
    assert r.status_code == 200
    c = catalog.get(slug)
    assert c.job_title in r.text.replace("&amp;", "&").replace("&#39;", "'")
    if c.has_notes:
        assert c.notes_url in r.text
    else:
        assert "Coming soon." in r.text

def test_paths_and_static_pages():
    assert client.get("/paths").text.count('class="chip d-') == N
    for u in ("/resources", "/about"):
        assert client.get(u).status_code == 200

def test_404_is_html_for_pages_and_json_for_api():
    assert client.get("/nope").status_code == 404
    assert client.get("/certifications/nope").status_code == 404
    r = client.get("/api/certifications/nope")
    assert r.status_code == 404 and r.json()["detail"] == "not found"

def test_api():
    data = client.get("/api/certifications?domain=leadership").json()
    assert data["count"] == len(catalog.by_domain("leadership"))
    assert client.get("/api/certifications/oscp").json()["level"] == "Intermediate"

def test_sitemap_and_robots():
    xml = client.get("/sitemap.xml").text
    assert xml.count("<url>") == N + 5
    assert "Sitemap:" in client.get("/robots.txt").text

def test_security_headers_and_no_inline_styles():
    r = client.get("/")
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert not re.search(r'\sstyle="', r.text), "inline styles would be blocked by the CSP"

def test_mobile_table_cards_have_labels():
    html = client.get("/certifications").text
    assert html.count('data-label="Study notes"') == N
