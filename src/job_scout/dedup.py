from urllib.parse import urlsplit, urlunsplit

from job_scout.models import Offer


def normalize_url(url: str) -> str:
    """Drop query, fragment and trailing slash; lowercase scheme and host."""
    parts = urlsplit(url.strip())
    path = parts.path.rstrip("/")
    return urlunsplit((parts.scheme.lower(), parts.netloc.lower(), path, "", ""))


def dedup_key(offer: Offer) -> str:
    """Same company + title + city means the same offer, even across boards."""
    fields = (offer.company, offer.title, offer.location or "")
    return "|".join(" ".join(f.casefold().split()) for f in fields)
