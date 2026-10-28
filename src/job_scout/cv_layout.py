"""Turn a tailored CV plus the master CV into a list of blocks that DOCX and PDF both draw.

Job titles, companies and dates come from the master CV, never from the
tailored text: a bullet citing job-1-2 is placed under job-1's heading.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Block:
    kind: str  # name, headline, contact, heading, entry, paragraph, bullet, note
    text: str


def build(tailored: dict, cv: dict) -> list[Block]:
    person = cv["person"]
    blocks = [Block("name", person["name"])]
    if person.get("headline"):
        blocks.append(Block("headline", person["headline"]))
    contact = [person.get(key) for key in ("location", "email", "phone")]
    contact += [link.get("url") for link in person.get("links") or []]
    blocks.append(Block("contact", " | ".join(c for c in contact if c)))
    blocks += [Block("heading", "Summary"), Block("paragraph", tailored["summary"])]

    entry_of = _entry_headings(cv)
    for section in tailored["sections"]:
        blocks.append(Block("heading", section["title"]))
        current = None
        for bullet in section["bullets"]:
            entry = entry_of.get(bullet["fact_id"])
            if entry and entry != current:
                blocks.append(Block("entry", entry))
            current = entry
            blocks.append(Block("bullet", bullet["text"]))

    clause = cv.get("consent_clause")
    if clause:
        blocks.append(Block("note", " ".join(clause.split())))
    return blocks


def _entry_headings(cv: dict) -> dict[str, str]:
    """Fact id (and entry id) -> heading of the job, project or school it belongs to."""
    headings = {}
    for section in ("experience", "projects", "education"):
        for entry in cv.get(section) or []:
            heading = _heading(section, entry)
            headings[entry["id"]] = heading
            for fact in entry.get("facts") or []:
                headings[fact["id"]] = heading
    return headings


def _heading(section: str, entry: dict) -> str:
    if section == "experience":
        name = f"{entry['title']} — {entry['company']}"
    elif section == "education":
        name = f"{entry['degree']} — {entry['school']}" if entry.get("degree") else entry["school"]
    else:
        name = entry["name"]
    start, end = entry.get("start"), entry.get("end")
    if not start:
        return name
    return f"{name} | {start} – {end}" if end else f"{name} | {start}"
