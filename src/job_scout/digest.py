from datetime import date

from job_scout.models import Offer
from job_scout.scoring import Rules, score


def render_digest(offers: list[tuple[int, Offer]], rules: Rules, day: date) -> str:
    """Markdown table of (offer id, offer) pairs, best score first."""
    scored = sorted(((score(o, rules), offer_id, o) for offer_id, o in offers), key=lambda row: -row[0])
    count = f"{len(offers)} new offer{'' if len(offers) == 1 else 's'}"
    lines = [
        f"# Job digest — {day.isoformat()}",
        "",
        f"{count}, best match first. Track one with `scout track add <#>`.",
        "",
        "| # | Score | Offer | Company | Location | Salary |",
        "|---:|---:|---|---|---|---|",
    ]
    for points, offer_id, o in scored:
        cells = [
            str(offer_id),
            str(points),
            f"[{_cell(o.title)}]({o.url})",
            _cell(o.company),
            _cell(o.location or "-"),
            _cell(o.salary or "-"),
        ]
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines) + "\n"


def _cell(text: str) -> str:
    """A '|' inside a cell would end it early, so escape it."""
    return text.replace("|", "\\|")
