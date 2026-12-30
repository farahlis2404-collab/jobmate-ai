"""Build job-board search links for a role. The app does not scrape these sites."""

import re
from urllib.parse import quote_plus

LINKEDIN_SEARCH_URL = "https://www.linkedin.com/jobs/search/?keywords={keywords}&location={location}"
JOBSTREET_SEARCH_URL = "https://my.jobstreet.com/{slug}-jobs"

DEFAULT_LOCATION = "Malaysia"
UNKNOWN_ROLE = "not specified"


def _role_slug(role: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", role.lower()).strip("-")


def build_job_search_links(role: str, location: str = DEFAULT_LOCATION) -> list[tuple[str, str]]:
    """Return (label, url) pairs that open each board's search for the role.

    Returns an empty list when the role is unknown, so no broken links are shown.
    """
    cleaned_role = role.strip()
    if not cleaned_role or cleaned_role.lower() == UNKNOWN_ROLE:
        return []

    slug = _role_slug(cleaned_role)
    return [
        (
            "Search LinkedIn",
            LINKEDIN_SEARCH_URL.format(
                keywords=quote_plus(cleaned_role),
                location=quote_plus(location),
            ),
        ),
        ("Search JobStreet", JOBSTREET_SEARCH_URL.format(slug=slug)),
    ]
