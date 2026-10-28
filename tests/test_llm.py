import json
import subprocess
from pathlib import Path

import pytest

from job_scout import llm
from job_scout.llm import LLMError


@pytest.fixture
def fake_claude(monkeypatch):
    """Pretend `claude` is installed; record the call and return a prepared result."""
    calls = []
    result = {"stdout": json.dumps({"type": "result", "is_error": False, "result": "hello"}), "stderr": "", "code": 0}

    def run(args, **kwargs):
        calls.append({"args": args, **kwargs})
        if "raise" in result:
            raise result["raise"]
        return subprocess.CompletedProcess(args, result["code"], result["stdout"], result["stderr"])

    monkeypatch.setattr(llm.shutil, "which", lambda name: "/bin/claude")
    monkeypatch.setattr(llm.subprocess, "run", run)
    return calls, result


def test_returns_reply_text(fake_claude):
    calls, _ = fake_claude
    assert llm.ask("Say hello") == "hello"
    [call] = calls
    assert call["args"] == ["/bin/claude", "-p", "--output-format", "json"]
    assert call["input"] == "Say hello"  # on stdin, not the command line
    assert call["encoding"] == "utf-8"


def test_runs_outside_the_project(fake_claude):
    calls, _ = fake_claude
    llm.ask("x")
    workdir = Path(calls[0]["cwd"])
    assert Path.cwd() not in [workdir, *workdir.parents]
    assert not workdir.exists()  # temporary folder is removed afterwards


def test_claude_not_installed(monkeypatch):
    monkeypatch.setattr(llm.shutil, "which", lambda name: None)
    with pytest.raises(LLMError, match="`claude` command was not found"):
        llm.ask("x")


def test_error_reported_by_claude(fake_claude):
    _, result = fake_claude
    result["stdout"] = json.dumps({"is_error": True, "result": "Usage limit reached"})
    result["code"] = 1
    with pytest.raises(LLMError, match="reported an error: Usage limit reached"):
        llm.ask("x")


def test_output_that_is_not_json(fake_claude):
    _, result = fake_claude
    result["stdout"], result["stderr"], result["code"] = "", "Not logged in", 1
    with pytest.raises(LLMError, match=r"failed \(exit code 1\): Not logged in"):
        llm.ask("x")


def test_timeout(fake_claude):
    _, result = fake_claude
    result["raise"] = subprocess.TimeoutExpired("claude", 300)
    with pytest.raises(LLMError, match="did not answer within 300 seconds"):
        llm.ask("x")
