"""The one place that talks to the AI: Claude Code's non-interactive mode (`claude -p`).

It uses your Claude subscription when the `claude` command is logged in. Everything
else calls ask(), so switching to the Anthropic API later only changes this file.
"""

import json
import shutil
import subprocess
import tempfile

TIMEOUT_SECONDS = 300


class LLMError(Exception):
    pass


def ask(prompt: str) -> str:
    """Send one prompt and return the reply text."""
    claude = shutil.which("claude")
    if claude is None:
        raise LLMError(
            "The `claude` command was not found. Install it with "
            "`npm install -g @anthropic-ai/claude-code` and run `claude` once to log in."
        )
    # The prompt goes in on stdin: a job ad plus a CV is too long for a command line.
    # An empty working folder keeps this project's files and CLAUDE.md out of the prompt.
    with tempfile.TemporaryDirectory() as workdir:
        try:
            done = subprocess.run(
                [claude, "-p", "--output-format", "json"],
                input=prompt,
                capture_output=True,
                encoding="utf-8",
                cwd=workdir,
                timeout=TIMEOUT_SECONDS,
            )
        except subprocess.TimeoutExpired:
            raise LLMError(f"`claude -p` did not answer within {TIMEOUT_SECONDS} seconds.")
    try:
        reply = json.loads(done.stdout)
    except json.JSONDecodeError:
        output = (done.stderr or done.stdout).strip()[:500]
        raise LLMError(f"`claude -p` failed (exit code {done.returncode}): {output}")
    if done.returncode != 0 or reply.get("is_error"):
        raise LLMError(f"`claude -p` reported an error: {str(reply.get('result', ''))[:500]}")
    return reply["result"]
