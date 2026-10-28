"""A tailored CV, as the CV tailor writes it, and the fact check that keeps it honest.

Format (JSON, English only):
    {
      "summary": "...",
      "sections": [{"title": "...", "bullets": [{"text": "...", "fact_id": "job-1-1"}]}],
      "gaps": ["requirement with no matching fact", ...]
    }
"""

import json
from pathlib import Path


class TailoredCVError(Exception):
    """The file cannot be read as a tailored CV at all."""


def load(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise TailoredCVError(f"not valid JSON: {e}")


def verify(tailored, master_ids: set[str]) -> list[str]:
    """Reasons to reject the tailored CV; empty if every line is backed by a master CV fact."""
    if not isinstance(tailored, dict):
        return ["expected a JSON object with summary, sections and gaps"]
    problems = []
    if not _filled(tailored.get("summary")):
        problems.append("summary is missing")
    gaps = tailored.get("gaps", [])
    if not isinstance(gaps, list) or not all(isinstance(g, str) for g in gaps):
        problems.append("gaps should be a list of texts")

    sections = tailored.get("sections")
    if not isinstance(sections, list) or not sections:
        problems.append("sections should be a non-empty list")
        return problems
    for i, section in enumerate(sections, start=1):
        where = f"section #{i}"
        if not isinstance(section, dict):
            problems.append(f"{where}: should have a title and bullets")
            continue
        if not _filled(section.get("title")):
            problems.append(f"{where}: title is missing")
        bullets = section.get("bullets")
        if not isinstance(bullets, list) or not bullets:
            problems.append(f"{where}: bullets should be a non-empty list")
            continue
        for j, bullet in enumerate(bullets, start=1):
            problems += _check_bullet(bullet, f"{where} bullet #{j}", master_ids)
    return problems


def _check_bullet(bullet, where: str, master_ids: set[str]) -> list[str]:
    if not isinstance(bullet, dict):
        return [f"{where}: should have text and fact_id"]
    problems = []
    if not _filled(bullet.get("text")):
        problems.append(f"{where}: text is missing")
    fact_id = bullet.get("fact_id")
    if not _filled(fact_id):
        problems.append(f"{where}: fact_id is missing; every line must come from a fact in the master CV")
    elif fact_id not in master_ids:
        problems.append(f"{where}: fact_id '{fact_id}' is not in the master CV")
    return problems


def _filled(value) -> bool:
    return isinstance(value, str) and value.strip() != ""
