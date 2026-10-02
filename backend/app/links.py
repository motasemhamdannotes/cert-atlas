"""The three outbound destinations and the author/contact cards.

Every template reads these dicts; nothing hardcodes a URL. Change a link here
and it updates the nav, landing page, resources hub, cert pages and footer.
"""
from __future__ import annotations

from .config import Settings

DESTINATIONS: dict[str, dict[str, str]] = {
    "resources": {
        "title": "Prep resources & cheat sheets",
        "url": "https://buymeacoffee.com/notescatalog/extras",
        "cta": "Browse prep resources",
        "body": (
            "Cheat sheets, command references and exam-day extras for when you "
            "already know the material and need it fast and in one place."
        ),
        "for": "Mid-prep and the final week before an exam.",
    },
    "coaching": {
        "title": "Coaching & cert roadmaps",
        "url": "https://shop.motasem-notes.net/collections/coaching-and-mentoring-programs",
        "cta": "See coaching programs",
        "body": (
            "One-to-one guidance and a roadmap built around your background, "
            "target role and timeline, so you stop guessing which cert comes next."
        ),
        "for": "Career switchers and anyone stuck choosing between paths.",
    },
    "membership": {
        "title": "Structured learning tracks",
        "url": "https://buymeacoffee.com/notescatalog/membership",
        "cta": "Join the learning tracks",
        "body": (
            "Membership with role- and cert-based learning tracks: roadmaps, "
            "cheat sheets, assessments, exclusive writeups and member pricing on notes."
        ),
        "for": "Learners who want a sequenced plan and steady progress.",
    },
}


def author_links(s: Settings) -> list[dict[str, str]]:
    links = [
        {"key": "youtube", "label": "YouTube", "handle": "@MotasemHamdan", "url": s.youtube_url,
         "body": "Walkthroughs, exam-prep breakdowns and cert reviews."},
        {"key": "website", "label": "Website", "handle": "motasem-notes.net", "url": s.website_url,
         "body": "Articles, writeups and the full study-notes catalog."},
        {"key": "store", "label": "Store", "handle": "themastermindnotes.com", "url": s.store_url,
         "body": "Study notes and prep material in one shop."},
    ]
    if s.github_url:
        handle = s.github_url.rstrip("/").rsplit("/", 1)[-1]
        links.append({"key": "github", "label": "GitHub", "handle": handle, "url": s.github_url,
                      "body": "Tools, scripts and open-source projects."})
    return links
