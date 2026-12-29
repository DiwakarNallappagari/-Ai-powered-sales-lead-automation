import re
from urllib.parse import urlparse

_EMAIL_REGEX = re.compile(r"^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$")

FREE_EMAIL_DOMAINS = frozenset(
    {
        "gmail.com",
        "googlemail.com",
        "yahoo.com",
        "outlook.com",
        "hotmail.com",
        "live.com",
        "icloud.com",
        "protonmail.com",
        "proton.me",
        "aol.com",
    }
)


def clean_optional_text(value: str | None) -> str | None:
    """Trim whitespace and convert empty/blank strings to None."""
    if value is None:
        return None
    cleaned = " ".join(value.strip().split())
    return cleaned or None


def normalize_email(email: str) -> str:
    """Normalize an email address for deduplication and uniqueness checks."""
    return email.strip().lower()


def is_valid_email(email: str) -> bool:
    """Validate basic RFC-style email format without external DNS checks."""
    return bool(_EMAIL_REGEX.match(email.strip()))


def normalize_domain(value: str | None) -> str | None:
    """Normalize a URL or hostname into a canonical lowercase domain."""
    if not value:
        return None
    raw = value.strip().lower()
    if not raw:
        return None

    candidate = raw if "://" in raw else f"https://{raw}"
    parsed = urlparse(candidate)
    host = (parsed.hostname or "").strip().strip(".")
    if host.startswith("www."):
        host = host[4:]
    if not host or "." not in host:
        return None
    return host


def extract_company_domain_from_email(email: str) -> str | None:
    """Extract a corporate domain from email, returning None for free-mail providers."""
    normalized = normalize_email(email)
    if "@" not in normalized:
        return None
    domain = normalized.split("@", 1)[1].strip(".")
    if not domain or domain in FREE_EMAIL_DOMAINS:
        return None
    return domain
