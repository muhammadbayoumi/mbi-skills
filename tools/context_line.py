"""Hook: tell the session its context once it is past the ~300k line, so its record is
current before the app compacts.

WHY. mbi-record's "The session's own size" asks a session to make its record current at the
first stopping point after about 300k, then to go on: the app's automatic compaction carries
it, and it hands over only when its piece is done. The owner chose that on 2026-12-22
(muhammadbayoumi/mbi-skills#220). A session cannot see its context grow inside a turn: on
2026-12-18 and 12-19, before this hook, none stopped at 300k (#198). This hook is that line.

THE LINE SITS BELOW THE COMPACTION, or it speaks too late. The app compacts about 33k under
the session's window: near 367k for a window of 400k, and at 267k, before this line, for one
of 300k (measured 2027-01-02). `MBI_CONTEXT_LINE` moves the line.

HOW. It is installed in the user's settings on PostToolUse and UserPromptSubmit. Claude
Code passes the hook payload on stdin, `transcript_path` included. The hook reads only the
tail of the transcript, finds the last main-session model call, and counts its context:
input plus cache writes plus cache reads. Below the line it prints nothing. At or past the
line it tells the session once, then again every STEP tokens of growth, through
`additionalContext`, and shows the owner one line through `systemMessage`. What it has
already said is kept per session in the temp folder.

A subagent's call is never counted. Reviewers start near 50k and end near 110k, and the
line is the lead session's.

It never blocks and never fails a tool call. Anything it cannot read makes it print
nothing and exit 0: a hook that stops work is worse than one that misses a warning.

    MBI_CONTEXT_LINE   the line in tokens (default 300000)
    MBI_CONTEXT_STEP   tokens of growth between two warnings (default 25000)
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile

LINE = int(os.environ.get("MBI_CONTEXT_LINE", "300000"))
STEP = int(os.environ.get("MBI_CONTEXT_STEP", "25000"))
TAIL = 1 << 20  # the last MiB of the transcript holds the last call many times over
STATE_DIR = os.path.join(tempfile.gettempdir(), "mbi-context-line")


def last_context(path: str) -> int | None:
    """The context of the last main-session model call in the transcript, or None."""
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        f.seek(max(0, size - TAIL))
        lines = f.read().decode("utf-8", errors="replace").splitlines()
    for line in reversed(lines):
        if '"usage"' not in line:
            continue
        try:
            o = json.loads(line)
        except ValueError:
            continue  # the first line of the tail may be cut
        if not isinstance(o, dict) or o.get("type") != "assistant" or o.get("isSidechain"):
            continue
        m = o.get("message")
        u = m.get("usage") if isinstance(m, dict) else None
        if not isinstance(u, dict):
            continue
        try:
            ctx = (int(u.get("input_tokens") or 0) + int(u.get("cache_creation_input_tokens") or 0)
                   + int(u.get("cache_read_input_tokens") or 0))
        except (TypeError, ValueError):
            continue
        if ctx:  # an interrupt or API error writes a "<synthetic>" call with all-zero usage
            return ctx
    return None


def state_file(session_id: str) -> str:
    return os.path.join(STATE_DIR, re.sub(r"[^A-Za-z0-9_-]", "_", session_id) + ".json")


def forget(session_id: str) -> None:
    try:
        os.remove(state_file(session_id))
    except OSError:
        pass


def should_warn(session_id: str, ctx: int) -> bool:
    """True the first time past the line, then every STEP of growth. A drop below the
    last warning starts the count again; a drop below the line clears it (main)."""
    path = state_file(session_id)
    last = None
    try:
        with open(path, encoding="utf-8") as f:
            last = int(json.load(f)["warned_at"])
    except (OSError, ValueError, KeyError, TypeError):
        pass
    if last is not None and last <= ctx < last + STEP:
        return False
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"warned_at": ctx}, f)
    return True


def message(ctx: int) -> tuple[str, str]:
    k, line_k = round(ctx / 1000), round(LINE / 1000)
    to_model = (
        f"Context is {k}k, past the ~{line_k}k line (mbi-record, \"The session's own size\"; "
        "the owner's choice of 2026-12-22 on muhammadbayoumi/mbi-skills#220). The app "
        "compacts this session on its own when its window fills. At your next stopping point (a step ended, a "
        "push, a posted review), bring the record up to date: every decision word for word, "
        "the exact next step, and the branch pushed. Then go on with the piece you are in. "
        "Do not hand it over unfinished, and start no new piece of work here.")
    to_owner = f"Context {k}k: past the {line_k}k line; the session updates its record, then goes on."
    return to_model, to_owner


def main() -> int:
    try:
        payload = json.load(sys.stdin)
    except ValueError:
        return 0
    if not isinstance(payload, dict) or payload.get("agent_id"):
        return 0
    path, session = payload.get("transcript_path"), payload.get("session_id")
    if not path or not session or not os.path.isfile(path):
        return 0
    ctx = last_context(path)
    if ctx is None:
        return 0
    if ctx < LINE:
        forget(str(session))  # below the line again (a compaction): the next crossing warns
        return 0
    if not should_warn(str(session), ctx):
        return 0
    to_model, to_owner = message(ctx)
    print(json.dumps({
        "systemMessage": to_owner,
        "hookSpecificOutput": {"hookEventName": payload.get("hook_event_name") or "PostToolUse",
                               "additionalContext": to_model},
    }))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:  # never fail the tool call the hook runs after
        sys.exit(0)
