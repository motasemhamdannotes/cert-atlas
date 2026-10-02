"""The certification catalog: loading, validation and queries.

The catalog is a curated JSON file (app/data/certifications.json), loaded once
at startup and held in memory. There is no database on purpose: ~60-100
hand-curated records change a few times a month at most, so Postgres would
only add a password to drift, a volume to orphan and a migration step to
forget. Editing the JSON and restarting the container is the whole update
workflow.

Validation is strict and runs at import time, so a malformed edit fails the
container start (and the test suite) loudly instead of rendering a half-empty
page with HTTP 200.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

DATA_FILE = Path(__file__).parent / "data" / "certifications.json"

# Display order and copy for the four domains. One dict drives badges, colours
# (via CSS class `d-<key>`), filters, headings and the landing-page matrix.
DOMAIN_META: dict[str, dict[str, str]] = {
    "offensive": {
        "label": "Offensive Security",
        "short": "Offensive",
        "blurb": "Pentesting, red teaming, web exploitation, exploit development and AI red teaming.",
    },
    "defensive": {
        "label": "Defensive Security",
        "short": "Defensive",
        "blurb": "SOC analysis, incident response, threat hunting, DFIR and detection engineering.",
    },
    "grc": {
        "label": "GRC",
        "short": "GRC",
        "blurb": "Governance, risk, compliance, audit, privacy and AI governance.",
    },
    "leadership": {
        "label": "Leadership",
        "short": "Leadership",
        "blurb": "Security management, architecture and executive leadership.",
    },
}
DOMAINS = list(DOMAIN_META)

LEVELS = ["Entry", "Intermediate", "Advanced", "Expert"]
LEVEL_META: dict[str, str] = {
    "Entry": "No experience needed, or the first cert after the basics.",
    "Intermediate": "Assumes fundamentals and some hands-on time; typical first-job or first-promotion certs.",
    "Advanced": "Built for practitioners with real experience; often hard experience gates.",
    "Expert": "Specialist or executive credentials at the top of a track.",
}

NOTES_AVAILABLE = "available"
NOTES_COMING_SOON = "coming_soon"
COMING_SOON_LABEL = "Coming Soon"

_SLUG_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


class CatalogError(ValueError):
    """Raised when certifications.json is malformed."""


@dataclass(frozen=True)
class Cert:
    slug: str
    name: str
    full_name: str
    provider: str
    domain: str
    job_title: str
    level: str
    prerequisites: str
    notes_status: str
    notes_label: str
    notes_url: str | None
    recent_update: str
    update_source: str | None
    official_url: str
    origin: str  # "sheet" (from the original spreadsheet) or "research"
    order: int

    @property
    def has_notes(self) -> bool:
        return self.notes_status == NOTES_AVAILABLE

    @property
    def level_index(self) -> int:
        return LEVELS.index(self.level)

    @property
    def domain_label(self) -> str:
        return DOMAIN_META[self.domain]["label"]


@dataclass(frozen=True)
class Catalog:
    reviewed: str
    certs: tuple[Cert, ...]

    # ---- lookups -------------------------------------------------------
    def get(self, slug: str) -> Cert | None:
        return next((c for c in self.certs if c.slug == slug), None)

    def by_domain(self, domain: str) -> list[Cert]:
        return [c for c in self.certs if c.domain == domain]

    def filter(
        self,
        domain: str | None = None,
        level: str | None = None,
        notes: str | None = None,
        q: str | None = None,
    ) -> list[Cert]:
        out = list(self.certs)
        if domain in DOMAIN_META:
            out = [c for c in out if c.domain == domain]
        if level in LEVELS:
            out = [c for c in out if c.level == level]
        if notes == NOTES_AVAILABLE:
            out = [c for c in out if c.has_notes]
        elif notes == NOTES_COMING_SOON:
            out = [c for c in out if not c.has_notes]
        if q:
            needle = q.strip().lower()
            out = [
                c for c in out
                if needle in " ".join(
                    (c.name, c.full_name, c.provider, c.job_title, c.prerequisites)
                ).lower()
            ]
        return out

    def matrix(self) -> dict[str, dict[str, list[Cert]]]:
        """{level: {domain: [certs]}} with every cell present (possibly empty)."""
        grid = {lvl: {d: [] for d in DOMAINS} for lvl in LEVELS}
        for c in self.certs:
            grid[c.level][c.domain].append(c)
        return grid

    def ladder(self, domain: str) -> list[tuple[str, list[Cert]]]:
        """[(level, certs)] for one domain, entry → expert, empty levels dropped."""
        certs = self.by_domain(domain)
        return [(lvl, [c for c in certs if c.level == lvl]) for lvl in LEVELS if any(c.level == lvl for c in certs)]

    def next_steps(self, cert: Cert, limit: int = 4) -> list[Cert]:
        """Same-domain certs one level up (or the same level when already at Expert)."""
        same = [c for c in self.by_domain(cert.domain) if c.slug != cert.slug]
        target = min(cert.level_index + 1, len(LEVELS) - 1)
        ups = [c for c in same if c.level_index == target]
        if not ups and target != cert.level_index:
            ups = [c for c in same if c.level_index > cert.level_index]
        ups.sort(key=lambda c: (c.level_index, not c.has_notes, c.order))
        return ups[:limit]

    def stats(self) -> dict[str, int]:
        return {
            "total": len(self.certs),
            "with_notes": sum(c.has_notes for c in self.certs),
            "providers": len({c.provider for c in self.certs}),
            **{f"domain_{d}": len(self.by_domain(d)) for d in DOMAINS},
        }


# ---- loading & validation --------------------------------------------------
_REQUIRED = (
    "slug", "name", "full_name", "provider", "domain", "job_title", "level",
    "prerequisites", "study_notes", "recent_update", "official_url", "origin", "order",
)


def _parse(raw: dict) -> Catalog:
    if not isinstance(raw, dict) or "certifications" not in raw:
        raise CatalogError("top-level object must contain 'certifications'")
    certs: list[Cert] = []
    seen: set[str] = set()
    for i, r in enumerate(raw["certifications"]):
        where = f"certifications[{i}] ({r.get('slug', '?')})"
        for k in _REQUIRED:
            v = r.get(k)
            if v is None or (isinstance(v, str) and not v.strip()):
                raise CatalogError(f"{where}: '{k}' is missing or empty")
        if not _SLUG_RE.match(r["slug"]):
            raise CatalogError(f"{where}: slug must be lowercase-hyphenated")
        if r["slug"] in seen:
            raise CatalogError(f"{where}: duplicate slug")
        seen.add(r["slug"])
        if r["domain"] not in DOMAIN_META:
            raise CatalogError(f"{where}: unknown domain {r['domain']!r}")
        if r["level"] not in LEVELS:
            raise CatalogError(f"{where}: unknown level {r['level']!r}")
        if r["origin"] not in ("sheet", "research"):
            raise CatalogError(f"{where}: origin must be 'sheet' or 'research'")
        notes = r["study_notes"]
        status = notes.get("status")
        if status == NOTES_AVAILABLE:
            if not str(notes.get("url") or "").startswith("https://"):
                raise CatalogError(f"{where}: available study notes need an https url")
        elif status == NOTES_COMING_SOON:
            if notes.get("label") != COMING_SOON_LABEL:
                raise CatalogError(f"{where}: coming-soon notes must be labelled {COMING_SOON_LABEL!r}")
        else:
            raise CatalogError(f"{where}: unknown study_notes.status {status!r}")
        # House rule from the brief: anything added through research has no
        # notes yet and must say so.
        if r["origin"] == "research" and status != NOTES_COMING_SOON:
            raise CatalogError(f"{where}: researched certs must have 'Coming Soon' study notes")
        for k in ("official_url", "update_source"):
            u = r.get(k)
            if u and not u.startswith("https://"):
                raise CatalogError(f"{where}: {k} must be https")
        certs.append(Cert(
            slug=r["slug"], name=r["name"], full_name=r["full_name"], provider=r["provider"],
            domain=r["domain"], job_title=r["job_title"], level=r["level"],
            prerequisites=r["prerequisites"], notes_status=status,
            notes_label=notes.get("label") or COMING_SOON_LABEL, notes_url=notes.get("url"),
            recent_update=r["recent_update"], update_source=r.get("update_source"),
            official_url=r["official_url"], origin=r["origin"], order=int(r["order"]),
        ))
    certs.sort(key=lambda c: (DOMAINS.index(c.domain), c.level_index, c.order))
    return Catalog(reviewed=str(raw.get("reviewed", "")), certs=tuple(certs))


def load_catalog(path: Path = DATA_FILE) -> Catalog:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise CatalogError(f"{path.name} is not valid JSON: {e}") from e
    return _parse(raw)


@lru_cache(maxsize=1)
def get_catalog() -> Catalog:
    return load_catalog()
