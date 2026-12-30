"""How two saved jobs are recognised as the same posting.

- Identical normalised links are the same posting (a definite duplicate).
- Without a link, the same company and role (ignoring case and extra spaces) is only a
  possible duplicate: the user decides whether it is the same opportunity.
"""

from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

TRACKING_PARAM_PREFIX = "utm_"


def normalise_url(url: str | None) -> str:
    """A comparable form of a posting link: no fragment, no tracking parameters, no trailing slash."""
    raw = (url or "").strip()
    if not raw:
        return ""
    parts = urlsplit(raw)
    if not parts.netloc:
        return raw
    query = urlencode(sorted(
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if not key.lower().startswith(TRACKING_PARAM_PREFIX)
    ))
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), query, ""))


def normalise_text(value: str | None) -> str:
    return " ".join((value or "").split()).lower()


def same_company_and_role(company_a: str, role_a: str, company_b: str, role_b: str) -> bool:
    return normalise_text(company_a) == normalise_text(company_b) and normalise_text(role_a) == normalise_text(role_b)
