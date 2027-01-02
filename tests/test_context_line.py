"""The ~300k context-line hook (#198).

WHY IT IS TESTED. The hook runs after every tool call of every session on the machine.
A hook that fails, prints on every call, or counts a subagent's context would cost more
than the overshoot it exists to stop. Each test runs the script as Claude Code does: a
payload on stdin, a transcript file on disk, and a temp folder of its own for the state.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools" / "context_line.py"


def call(ctx, sidechain=False):
    usage = {"input_tokens": 10, "cache_creation_input_tokens": 1000, "cache_read_input_tokens": ctx - 1010}
    line = {"type": "assistant", "isSidechain": sidechain, "message": {"id": "m", "usage": usage}}
    return json.dumps(line)


def transcript(tmp_path, *lines):
    p = tmp_path / "t.jsonl"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return p


def run(tmp_path, path, session="s1", event="PostToolUse", **extra):
    payload = {"session_id": session, "transcript_path": str(path), "hook_event_name": event, **extra}
    env = dict(os.environ, TMP=str(tmp_path), TEMP=str(tmp_path), TMPDIR=str(tmp_path))
    env.pop("MBI_CONTEXT_LINE", None)
    env.pop("MBI_CONTEXT_STEP", None)
    r = subprocess.run([sys.executable, str(SCRIPT)], input=json.dumps(payload).encode(),
                       capture_output=True, env=env)
    assert r.returncode == 0, r.stderr
    out = r.stdout.decode().strip()
    return json.loads(out) if out else None


def test_below_the_line_prints_nothing(tmp_path):
    assert run(tmp_path, transcript(tmp_path, call(299_999))) is None


def test_past_the_line_tells_the_session_and_the_owner(tmp_path):
    out = run(tmp_path, transcript(tmp_path, call(312_000)), event="UserPromptSubmit")
    assert out["hookSpecificOutput"]["hookEventName"] == "UserPromptSubmit"
    assert "312k" in out["hookSpecificOutput"]["additionalContext"]
    assert "312k" in out["systemMessage"]


def test_the_message_is_the_owner_s_choice_of_auto_compact(tmp_path):
    # #220: make the record current and go on. The #198 message told it to hand over or stop.
    said = run(tmp_path, transcript(tmp_path, call(312_000)))["hookSpecificOutput"]["additionalContext"]
    assert "bring the record up to date" in said
    assert "Then go on with the piece you are in" in said
    assert "Do not hand it over unfinished" in said
    assert "/compact" not in said


def test_once_then_every_step(tmp_path):
    assert run(tmp_path, transcript(tmp_path, call(301_000))) is not None
    assert run(tmp_path, transcript(tmp_path, call(320_000))) is None
    assert run(tmp_path, transcript(tmp_path, call(326_000))) is not None
    assert run(tmp_path, transcript(tmp_path, call(330_000))) is None


def test_a_compaction_starts_the_count_again(tmp_path):
    assert run(tmp_path, transcript(tmp_path, call(360_000))) is not None
    assert run(tmp_path, transcript(tmp_path, call(40_000))) is None
    assert run(tmp_path, transcript(tmp_path, call(305_000))) is not None


def test_a_compaction_from_a_low_warning_warns_again(tmp_path):
    # warned at 301k, compacted to 40k, back to 310k: under 301k + STEP, yet a new crossing
    assert run(tmp_path, transcript(tmp_path, call(301_000))) is not None
    assert run(tmp_path, transcript(tmp_path, call(40_000))) is None
    assert run(tmp_path, transcript(tmp_path, call(310_000))) is not None


def test_the_same_reading_twice_warns_once(tmp_path):
    # parallel tool calls at the crossing all read the same last call
    p = transcript(tmp_path, call(310_000))
    assert run(tmp_path, p) is not None
    assert run(tmp_path, p) is None


def test_a_synthetic_zero_call_is_skipped(tmp_path):
    # an interrupt writes an assistant line with all-zero usage; it must not clear the state
    zero = json.dumps({"type": "assistant", "message": {"model": "<synthetic>", "usage": {
        "input_tokens": 0, "cache_creation_input_tokens": 0, "cache_read_input_tokens": 0}}})
    assert run(tmp_path, transcript(tmp_path, call(350_000))) is not None
    assert run(tmp_path, transcript(tmp_path, call(350_000), zero)) is None
    assert run(tmp_path, transcript(tmp_path, call(355_000))) is None


def test_malformed_lines_and_payloads_print_nothing(tmp_path):
    bad = [
        '{"type":"assistant","message":"usage"}',
        '{"type":"assistant","message":{"usage":{"input_tokens":"n/a"}}}',
        '["usage"]',
    ]
    for line in bad:
        assert run(tmp_path, transcript(tmp_path, line)) is None
    # a bad line after a good one: the good one still counts
    assert run(tmp_path, transcript(tmp_path, call(340_000), bad[1]), session="g") is not None
    env = dict(os.environ, TMP=str(tmp_path), TEMP=str(tmp_path))
    r = subprocess.run([sys.executable, str(SCRIPT)], input=b"[1]", capture_output=True, env=env)
    assert r.returncode == 0 and not r.stdout.strip()


def test_sessions_are_counted_apart(tmp_path):
    p = transcript(tmp_path, call(310_000))
    assert run(tmp_path, p, session="a") is not None
    assert run(tmp_path, p, session="b") is not None


def test_a_subagent_is_never_counted(tmp_path):
    assert run(tmp_path, transcript(tmp_path, call(350_000)), agent_id="agent-1") is None
    # the main session's last call decides, not a sidechain line after it
    assert run(tmp_path, transcript(tmp_path, call(100_000), call(350_000, sidechain=True))) is None


def test_the_last_call_decides(tmp_path):
    assert run(tmp_path, transcript(tmp_path, call(350_000), call(120_000))) is None


def test_anything_unreadable_prints_nothing(tmp_path):
    assert run(tmp_path, tmp_path / "missing.jsonl") is None
    assert run(tmp_path, transcript(tmp_path, '{"usage": not json', '{"type":"user"}')) is None
    env = dict(os.environ, TMP=str(tmp_path), TEMP=str(tmp_path))
    r = subprocess.run([sys.executable, str(SCRIPT)], input=b"garbage", capture_output=True, env=env)
    assert r.returncode == 0 and not r.stdout.strip()
