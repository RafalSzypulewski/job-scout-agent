import json

import pytest

from job_scout import master_cv, tailor
from job_scout.tailor import TailorError

from conftest import FIXTURES
from test_master_cv import EXAMPLE

CV = master_cv.load(EXAMPLE)
IDS = set(master_cv.check(CV).ids)
TAILORED = (FIXTURES / "tailored_example.json").read_text(encoding="utf-8")
REQUIREMENTS = {"must_have": ["Playwright", "Python"], "nice_to_have": ["Kubernetes"], "keywords": ["QA"], "seniority": "mid"}


class FakeAI:
    """Returns prepared replies in order and keeps the prompts it was sent."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.prompts = []

    def __call__(self, prompt):
        self.prompts.append(prompt)
        return self.replies.pop(0)


def test_requirements_are_read_from_a_fenced_reply():
    ai = FakeAI("Here you go:\n```json\n" + json.dumps(REQUIREMENTS) + "\n```")
    assert tailor.extract_requirements("We need a QA with Playwright.", ai) == REQUIREMENTS
    assert "We need a QA with Playwright." in ai.prompts[0]


@pytest.mark.parametrize("reply", ['{"must_have": "Playwright"}', '{"keywords": [1, 2]}', "no JSON here", "[1, 2]"])
def test_unusable_requirements(reply):
    with pytest.raises(TailorError):
        tailor.extract_requirements("ad", FakeAI(reply))


def test_tailored_cv_on_first_try():
    ai = FakeAI(TAILORED)
    assert tailor.write_tailored(CV, REQUIREMENTS, IDS, ai) == json.loads(TAILORED)
    assert len(ai.prompts) == 1


def test_prompt_has_facts_and_requirements_but_no_contact_details():
    ai = FakeAI(TAILORED)
    tailor.write_tailored(CV, REQUIREMENTS, IDS, ai)
    prompt = ai.prompts[0]
    assert '"id": "job-1-1"' in prompt
    assert "Kubernetes" in prompt
    for private in (CV["person"]["name"], CV["person"]["email"], CV["person"]["phone"]):
        assert private not in prompt


def test_invented_fact_goes_back_with_the_problem():
    invented = TAILORED.replace('"fact_id": "job-1-2"', '"fact_id": "job-1-9"')
    ai = FakeAI(invented, TAILORED)
    assert tailor.write_tailored(CV, REQUIREMENTS, IDS, ai) == json.loads(TAILORED)
    assert len(ai.prompts) == 2
    assert "Your previous answer was rejected:\n- section #1 bullet #2: fact_id 'job-1-9' is not in the master CV" in ai.prompts[1]


def test_reply_that_is_not_json_is_retried():
    ai = FakeAI("Sorry, I cannot do that.", TAILORED)
    assert tailor.write_tailored(CV, REQUIREMENTS, IDS, ai) == json.loads(TAILORED)
    assert "- the reply was not a JSON object" in ai.prompts[1]


def test_gives_up_after_max_attempts():
    invented = TAILORED.replace('"fact_id": "job-1-2"', '"fact_id": "job-1-9"')
    ai = FakeAI(*[invented] * tailor.MAX_ATTEMPTS)
    with pytest.raises(TailorError, match="no CV passed the fact check in 3 attempts") as e:
        tailor.write_tailored(CV, REQUIREMENTS, IDS, ai)
    assert "job-1-9" in str(e.value)
    assert len(ai.prompts) == tailor.MAX_ATTEMPTS
