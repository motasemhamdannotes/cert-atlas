"""Runtime settings, read from environment variables (see .env.example).

Deliberately plain os.environ instead of a settings framework: there are only
a handful of values and no secrets. The site name lives here rather than in
templates so a rebrand is a one-line .env change, not a grep-and-replace
across templates (a lesson from Sigma Watch's rename).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


@dataclass(frozen=True)
class Settings:
    site_name: str = field(default_factory=lambda: _env("SITE_NAME", "Cert Atlas"))
    # MUST be the real public origin in production: canonical tags, Open Graph,
    # JSON-LD and sitemap.xml are all built from it.
    site_url: str = field(default_factory=lambda: _env("SITE_URL", "http://localhost:8020").rstrip("/"))
    author_name: str = field(default_factory=lambda: _env("AUTHOR_NAME", "Motasem Hamdan"))
    youtube_url: str = field(default_factory=lambda: _env("YOUTUBE_URL", "https://www.youtube.com/@MotasemHamdan"))
    website_url: str = field(default_factory=lambda: _env("WEBSITE_URL", "https://motasem-notes.net"))
    store_url: str = field(default_factory=lambda: _env("STORE_URL", "https://themastermindnotes.com"))
    # Empty = the GitHub card is simply not rendered. Set it when ready.
    github_url: str = field(default_factory=lambda: _env("GITHUB_URL", ""))
    # Extra script origins for the Content-Security-Policy, space-separated
    # (e.g. "https://www.googletagmanager.com" if you add Google Analytics).
    csp_extra_script_src: str = field(default_factory=lambda: _env("CSP_EXTRA_SCRIPT_SRC", ""))
    csp_extra_connect_src: str = field(default_factory=lambda: _env("CSP_EXTRA_CONNECT_SRC", ""))


def get_settings() -> Settings:
    return Settings()
