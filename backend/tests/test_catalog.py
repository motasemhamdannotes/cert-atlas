"""Validates the curated data file itself, plus the loader's guard rails."""
import copy, json
import pytest
from app.catalog import (CatalogError, DATA_FILE, DOMAINS, LEVELS, _parse, load_catalog)

RAW = json.loads(DATA_FILE.read_text(encoding="utf-8"))
CAT = load_catalog()

def test_loads_and_covers_all_four_tracks():
    assert len(CAT.certs) >= 60
    for d in DOMAINS:
        assert CAT.by_domain(d), f"track {d} is empty"

def test_researched_certs_are_coming_soon():
    researched = [c for c in CAT.certs if c.origin == "research"]
    assert researched
    assert all(c.notes_label == "Coming Soon" and c.notes_url is None for c in researched)

def test_every_column_is_filled():
    for c in CAT.certs:
        for field in ("job_title", "level", "prerequisites", "recent_update", "notes_label"):
            assert getattr(c, field).strip(), (c.slug, field)

def test_sheet_study_note_links_are_preserved():
    linked = [c for c in CAT.certs if c.origin == "sheet" and c.has_notes]
    assert len(linked) == 32
    assert all(c.notes_url.startswith("https://buymeacoffee.com/notescatalog/e/") for c in linked)

def test_slugs_unique():
    slugs = [c.slug for c in CAT.certs]
    assert len(slugs) == len(set(slugs))

def test_matrix_places_every_cert_exactly_once():
    grid = CAT.matrix()
    assert sum(len(grid[l][d]) for l in LEVELS for d in DOMAINS) == len(CAT.certs)

def test_next_steps_climb_within_the_track():
    c = CAT.get("ejpt")
    nxt = CAT.next_steps(c)
    assert nxt and all(n.domain == c.domain and n.level_index > c.level_index for n in nxt)

def test_filters():
    assert all(c.domain == "grc" for c in CAT.filter(domain="grc"))
    assert all(c.has_notes for c in CAT.filter(notes="available"))
    assert CAT.get("oscp") in CAT.filter(q="offsec")
    assert CAT.filter(q="zzz-no-match") == []

def _broken(mutator):
    raw = copy.deepcopy(RAW); mutator(raw["certifications"]); return raw

@pytest.mark.parametrize("mutator", [
    lambda cs: cs[0].update(job_title=""),
    lambda cs: cs[0].update(level="Godlike"),
    lambda cs: cs[0].update(domain="purple"),
    lambda cs: cs[1].update(slug=cs[0]["slug"]),
    lambda cs: cs[0].update(official_url="http://insecure.example"),
    lambda cs: next(c for c in cs if c["origin"] == "research")["study_notes"].update(
        status="available", url="https://example.com"),
])
def test_loader_rejects_bad_edits(mutator):
    with pytest.raises(CatalogError):
        _parse(_broken(mutator))
