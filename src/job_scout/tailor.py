"""The CV tailor's AI steps: read the requirements of a job ad, then write a tailored CV
from master CV facts. Every reply is checked; a CV that fails the fact check goes back
to the AI with the problems, up to MAX_ATTEMPTS times.
"""

import json
from typing import Callable

from job_scout import tailored_cv

Ask = Callable[[str], str]

MAX_ATTEMPTS = 3

# Only these master CV sections are sent to the AI; contact details stay local.
FACT_SECTIONS = ("target", "about", "experience", "projects", "education", "courses", "skills", "languages", "interests")

REQUIREMENTS_PROMPT = """Read the job ad below and list what it asks for.
Reply with JSON only, no other text, in this shape:
{"must_have": ["..."], "nice_to_have": ["..."], "keywords": ["..."], "seniority": "junior | mid | senior | unknown"}

- must_have: requirements the ad states as required.
- nice_to_have: requirements the ad marks as a plus or optional.
- keywords: tools, technologies and terms from the ad.
- Write everything in English, even if the ad is in Polish.

<job_ad>
<<AD>>
</job_ad>"""

WRITE_PROMPT = """You are tailoring a CV to one job ad. Use ONLY facts from <master_cv>.

Rules:
- Every bullet comes from one fact and cites its id in "fact_id". Ids are the "id" fields in <master_cv>.
- You may select, reorder and rephrase facts, and use the ad's keywords where they are true for the fact.
  Never add a skill, tool, number or responsibility that the fact does not state.
- Do not write dates or periods in bullets (no "from March 2025 to ..."); the CV prints dates next to each job.
- Facts in "about" are for the summary only; do not turn them into bullets.
- Skills: add a bullet for each skill in <master_cv> that the ad asks for. Its fact_id is the skill's id
  and its text is the skill's name only, without the level.
- The CV titles and orders its sections itself; just group the bullets in sections.
- Put the most relevant facts first and leave out facts that do not help for this ad.
- summary: 2-3 sentences aimed at this role, based only on the facts.
- gaps: requirements from <requirements> that no fact supports.
- Write everything in English.

Reply with JSON only, no other text, in this shape:
{"summary": "...", "sections": [{"bullets": [{"text": "...", "fact_id": "..."}]}], "gaps": ["..."]}

<requirements>
<<REQUIREMENTS>>
</requirements>

<master_cv>
<<CV>>
</master_cv>"""


class TailorError(Exception):
    pass


def extract_requirements(ad: str, ask: Ask) -> dict:
    requirements = _json_reply(ask(REQUIREMENTS_PROMPT.replace("<<AD>>", ad)))
    for name in ("must_have", "nice_to_have", "keywords"):
        value = requirements.get(name, [])
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise TailorError(f"the requirements reply has no usable '{name}' list")
    return requirements


def write_tailored(cv: dict, requirements: dict, master_ids: set[str], ask: Ask) -> dict:
    facts = {name: cv[name] for name in FACT_SECTIONS if name in cv}
    prompt = (
        WRITE_PROMPT.replace("<<REQUIREMENTS>>", json.dumps(requirements, ensure_ascii=False, indent=1))
        .replace("<<CV>>", json.dumps(facts, ensure_ascii=False, indent=1))
    )
    feedback = ""
    for _ in range(MAX_ATTEMPTS):
        try:
            tailored = _json_reply(ask(prompt + feedback))
            problems = tailored_cv.verify(tailored, master_ids)
        except TailorError as e:
            problems = [str(e)]
        if not problems:
            return tailored
        feedback = (
            "\n\nYour previous answer was rejected:\n"
            + "\n".join(f"- {p}" for p in problems)
            + "\nWrite the whole CV again and fix these problems."
        )
    raise TailorError(
        f"no CV passed the fact check in {MAX_ATTEMPTS} attempts; last problems:\n"
        + "\n".join(f"- {p}" for p in problems)
    )


def _json_reply(text: str) -> dict:
    """The JSON object in a reply, ignoring code fences or text around it."""
    start, end = text.find("{"), text.rfind("}")
    try:
        data = json.loads(text[start : end + 1]) if start != -1 else None
    except json.JSONDecodeError:
        data = None
    if not isinstance(data, dict):
        raise TailorError("the reply was not a JSON object")
    return data
