from email import message_from_binary_file, policy
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"
NFJ_ALERT = FIXTURES / "nofluffjobs_alert_STANDIN.eml"


@pytest.fixture
def nfj_alert():
    with NFJ_ALERT.open("rb") as f:
        return message_from_binary_file(f, policy=policy.default)
