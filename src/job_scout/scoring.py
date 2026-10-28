import re
import tomllib
from pathlib import Path

from job_scout.models import Offer

Rules = dict[str, dict[str, int]]


def load_rules(path: Path) -> Rules:
    with path.open("rb") as f:
        return tomllib.load(f)


def score(offer: Offer, rules: Rules) -> int:
    """Sum the points of every keyword found in the title and the location."""
    return _points(offer.title, rules.get("title", {})) + _points(
        offer.location or "", rules.get("location", {})
    )


def _points(text: str, keywords: dict[str, int]) -> int:
    return sum(
        points
        for keyword, points in keywords.items()
        if re.search(rf"\b{re.escape(keyword)}\b", text, re.IGNORECASE)
    )
