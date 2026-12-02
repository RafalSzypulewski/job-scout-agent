"""Turn a tailored CV plus the master CV into a list of blocks that DOCX and PDF both draw.

Job titles, companies and dates come from the master CV, never from the
tailored text: a bullet citing job-1-2 is placed under job-1's heading.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Block:
    kind: str  # name, headline, contact, heading, entry, paragraph, bullet, note
    text: str


# Master CV section -> printed title, in print order. Titles and order are fixed here,
# not left to the AI: the section a bullet's fact comes from decides where it goes.
SECTION_TITLES = {
    "skills": "Skills",
    "experience": "Experience",
    "projects": "Personal Projects",
    "education": "Education",
    "courses": "Courses",
    "languages": "Languages",
    "interests": "Interests",
}


def build(tailored: dict, cv: dict) -> list[Block]:
    person = cv["person"]
    blocks = [Block("name", person["name"])]
    if person.get("headline"):
        blocks.append(Block("headline", person["headline"]))
    contact = [person.get(key) for key in ("location", "email", "phone")]
    contact += [link.get("url") for link in person.get("links") or []]
    blocks.append(Block("contact", " | ".join(c for c in contact if c)))
    blocks += [Block("heading", "Summary"), Block("paragraph", tailored["summary"])]

    # section -> entry heading (None for sections without entries) -> bullet texts, in the AI's order
    grouped: dict[str, dict[str | None, list[str]]] = {}
    where = _locations(cv)
    skill_names = {skill["id"]: skill["name"] for skill in cv.get("skills") or []}
    for tailored_section in tailored["sections"]:
        for bullet in tailored_section["bullets"]:
            section, heading = where[bullet["fact_id"]]
            # A skill is printed as its master CV name, whatever the AI wrote.
            text = skill_names[bullet["fact_id"]] if section == "skills" else bullet["text"]
            grouped.setdefault(section, {}).setdefault(heading, []).append(text)

    if "experience" in grouped:  # newest job first, whatever order the AI cited them in
        newest_first = sorted(cv["experience"], key=lambda job: job.get("start") or "", reverse=True)
        order = [_heading("experience", job) for job in newest_first]
        grouped["experience"] = {h: grouped["experience"][h] for h in order if h in grouped["experience"]}

    grouped.pop("about", None)  # facts about the person feed the summary; they are not printed as bullets
    for section, title in SECTION_TITLES.items():
        if section not in grouped:
            continue
        blocks.append(Block("heading", title))
        if section == "skills":  # one line, as ATS keyword matching reads it best
            names = list(dict.fromkeys(grouped[section][None]))
            blocks.append(Block("paragraph", ", ".join(names)))
            continue
        for heading, texts in grouped[section].items():
            if heading:
                blocks.append(Block("entry", heading))
            blocks += [Block("bullet", text) for text in texts]

    clause = cv.get("consent_clause")
    if clause:
        blocks.append(Block("note", " ".join(clause.split())))
    return blocks


def _locations(cv: dict) -> dict[str, tuple[str, str | None]]:
    """Fact id (and entry id) -> its master CV section and the heading of the job,
    project or school it belongs to (None for sections whose items have no entry)."""
    locations = {}
    for section in ("about", "experience", "projects", "education", "courses", "skills", "languages", "interests"):
        for entry in cv.get(section) or []:
            heading = _heading(section, entry) if section in ("experience", "projects", "education") else None
            locations[entry["id"]] = (section, heading)
            for fact in entry.get("facts") or []:
                locations[fact["id"]] = (section, heading)
    return locations


def _heading(section: str, entry: dict) -> str:
    if section == "experience":
        name = f"{entry['title']} — {entry['company']}"
    elif section == "education":
        name = f"{entry['degree']} — {entry['school']}" if entry.get("degree") else entry["school"]
    else:
        name = entry["name"]
    start, end = entry.get("start"), entry.get("end")
    if section == "projects":  # no dates for personal projects; the link goes where dates would
        return f"{name} | {entry['url']}" if entry.get("url") else name
    if not start:
        return name
    return f"{name} | {_month(start)} – {_month(end)}" if end else f"{name} | {_month(start)}"


def _month(value: str) -> str:
    """'2021-08' -> '08/2021' (the Europass style); 'present' -> 'Present'."""
    if value == "present":
        return "Present"
    year, month = value.split("-")
    return f"{month}/{year}"
