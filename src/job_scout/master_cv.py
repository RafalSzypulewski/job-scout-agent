"""Load the master CV (master_cv.yaml) and check it for mistakes."""

import re
from dataclasses import dataclass, field
from pathlib import Path

from ruamel.yaml import YAML
from ruamel.yaml.error import YAMLError

# Sections holding a list of entries, and the fields each entry needs.
REQUIRED_FIELDS = {
    "about": ["text"],
    "experience": ["title", "company", "start"],
    "projects": ["name"],
    "education": ["school"],
    "courses": ["name"],
    "skills": ["name", "level"],
    "languages": ["language", "level"],
    "interests": ["text"],
}
SECTIONS_WITH_FACTS = {"experience", "projects", "education"}
DATE_FIELDS = ("start", "end", "date")

SKILL_LEVELS = {"basic", "working", "strong"}
LANGUAGE_LEVELS = {"native", "C2", "C1", "B2", "B1", "A2", "A1"}

ID_PATTERN = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
MONTH_PATTERN = re.compile(r"\d{4}-(0[1-9]|1[0-2])")

# Text left over from master_cv.example.yaml.
PLACEHOLDERS = [
    "First Last",
    "you@example.com",
    "+48 000 000 000",
    "your-login",
    "Company Name",
    "<domain>",
    "Strength with proof",
    "What you did, with what tools",
    "Another achievement",
    "Previous role (also non-IT",
    "University / school name",
    "Degree, field of study",
]


class CVError(Exception):
    """The file cannot be read as a master CV at all."""


@dataclass
class Report:
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    ids: dict[str, str] = field(default_factory=dict)  # id -> where it is defined


def load(path: Path) -> dict:
    try:
        data = YAML(typ="safe").load(path.read_text(encoding="utf-8"))
    except YAMLError as e:
        raise CVError(f"not valid YAML:\n{e}")
    if not isinstance(data, dict):
        raise CVError("expected sections such as 'person:' and 'experience:' at the top level")
    return data


def check(cv: dict) -> Report:
    report = Report()

    person = cv.get("person")
    if not isinstance(person, dict) or not _filled(person.get("name")):
        report.errors.append("person: name is missing")

    for section, required in REQUIRED_FIELDS.items():
        entries = cv.get(section)
        if entries is None:
            continue
        if not isinstance(entries, list):
            report.errors.append(f"{section}: should be a list of entries, each starting with '- '")
            continue
        for i, entry in enumerate(entries, start=1):
            where = f"{section} #{i}"
            if not _entry(entry, where, required, report):
                continue
            _check_dates(entry, where, report)
            level = entry.get("level")
            if section == "skills" and _filled(level) and level not in SKILL_LEVELS:
                report.errors.append(f"{where}: level '{level}' should be one of: basic, working, strong")
            if section == "languages" and _filled(level) and level not in LANGUAGE_LEVELS:
                report.errors.append(f"{where}: level '{level}' should be native or one of C2, C1, B2, B1, A2, A1")
            if section in SECTIONS_WITH_FACTS:
                _check_facts(entry.get("facts"), where, report)

    _check_evidence(cv.get("skills"), report)

    if "consent_clause" in cv and not isinstance(cv["consent_clause"], str):
        report.errors.append("consent_clause: should be a single English text (CVs are English only)")

    for where, name, text in _texts(cv):
        if text.strip() == "..." or any(p in text for p in PLACEHOLDERS):
            field_name = f"{name} " if name else ""
            report.warnings.append(f"{where}: {field_name}still has placeholder text from the template")
    return report


def _entry(entry, where: str, required: list[str], report: Report) -> bool:
    """Check id and required fields; False if the entry is not a mapping at all."""
    if not isinstance(entry, dict):
        report.errors.append(f"{where}: should have fields such as 'id:'")
        return False
    _check_id(entry, where, report)
    for name in required:
        if not _filled(entry.get(name)):
            report.errors.append(f"{where}: {name} is missing")
    return True


def _check_id(entry: dict, where: str, report: Report) -> None:
    if not _filled(entry.get("id")):
        report.errors.append(f"{where}: id is missing")
        return
    id_ = str(entry["id"])
    if not ID_PATTERN.fullmatch(id_):
        report.errors.append(f"{where}: id '{id_}' should use only lowercase letters, digits and dashes")
    if id_ in report.ids:
        report.errors.append(f"{where}: id '{id_}' is already used by {report.ids[id_]}")
    else:
        report.ids[id_] = where


def _check_facts(facts, where: str, report: Report) -> None:
    if facts is None:
        return
    if not isinstance(facts, list):
        report.errors.append(f"{where}: facts should be a list of entries, each starting with '- '")
        return
    for j, fact in enumerate(facts, start=1):
        _entry(fact, f"{where} fact #{j}", ["text"], report)


def _check_dates(entry: dict, where: str, report: Report) -> None:
    for name in DATE_FIELDS:
        if name not in entry:
            continue
        value = entry[name]
        if name == "end" and value == "present":
            continue
        # A full date (2024-03-15) or a bare year (2024) is read as a date or a number, not text.
        if not isinstance(value, str) or not MONTH_PATTERN.fullmatch(value):
            report.errors.append(f"{where}: {name} '{value}' should be YYYY-MM, e.g. 2024-03")
    start, end = entry.get("start"), entry.get("end")
    if all(isinstance(v, str) and MONTH_PATTERN.fullmatch(v) for v in (start, end)) and start > end:
        report.errors.append(f"{where}: start {start} is after end {end}")


def _check_evidence(skills, report: Report) -> None:
    if not isinstance(skills, list):
        return
    for i, skill in enumerate(skills, start=1):
        if not isinstance(skill, dict):
            continue
        for ref in skill.get("evidence") or []:
            if str(ref) not in report.ids:
                report.errors.append(f"skills #{i}: evidence '{ref}' is not an id in this file")


def _filled(value) -> bool:
    return value is not None and str(value).strip() != ""


def _texts(value, where: str = "", name: str = ""):
    """Every text value as (where, field name, text), with `where` written as in errors."""
    if isinstance(value, str):
        yield where, name, value
    elif isinstance(value, dict):
        for key, child in value.items():
            if _is_entry_list(child):
                label = "fact" if key == "facts" else key
                for i, entry in enumerate(child, start=1):
                    yield from _texts(entry, f"{where} {label} #{i}".strip())
            elif where:
                yield from _texts(child, where, str(key))
            else:
                yield from _texts(child, str(key))
    elif isinstance(value, list):
        for child in value:
            yield from _texts(child, where, name)


def _is_entry_list(value) -> bool:
    return isinstance(value, list) and bool(value) and all(isinstance(v, dict) for v in value)
