#!/usr/bin/env python3
"""Run a builder agent on one task, outside the lead's session, and hand its work back on GitHub.

The builder (GLM today) runs in Claude Code, in a worktree of the target repository, with:
- a clean environment: none of the lead's Claude, GitHub or app variables;
- its own Claude Code config folder, so no Claude login, MCP server or skill of the owner's;
- an empty gh config and no git credential helper, so its tools cannot push or call GitHub;
- its own model key, read from the owner's user environment.
That holds for its tools only. Its code runs as the owner's Windows user: the tests it
writes and runs, and the check this launcher runs. That code reaches whatever the owner's
account can, the owner's GitHub login and the model key included. It is not a sandbox.

The launcher does everything that needs GitHub: it reads the task, checks the builder's
work, pushes it, opens the pull request and posts the builder's answers.

    run_builder.py --repo DIR --gh-user LOGIN --issue N      build a task
    run_builder.py --repo DIR --gh-user LOGIN --pr M         answer the review on a pull request
    run_builder.py --repo DIR --gh-user LOGIN --issue N --pr M
                                                             build the task on the pull request's branch
    --dry-run                                                check the set-up, then stop

The check is the one the task names under **Done when**, its first command in backticks;
--test gives it only for a task that names none. The task is the lead's, so the issue must
have been opened by --gh-user.

Exit codes: 0 done; 1 or 2 set-up, a failed dry run, or GitHub refused a push, a post or the
pull request; 3 the builder asked questions, and its work so far is pushed, or the post says why
not; 4 out of scope, or it rewrote commits already there; 5 the check fails or runs past its
time; 6 the builder failed, timed out or committed nothing; 7 isolation check failed; 8 the
model's server refused the key, or refused every retry of a 429.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

MARK = "<!-- builder-launcher -->"
# Only the post of a round that pushed its answers carries this one, with the time of the
# newest comment that round read, and the task that round was on. The next round on that task
# reads what came after that time: a round that failed leaves the review for the round after,
# and a comment posted while a round ran is read by the next. A post with no time or no task,
# from an older launcher, counts from its own time, for every task. A task built on a pull
# request's branch posts it too, with the pull request's time from before the builder ran.
# The launcher writes it on the first line of its own post, and only there is it read: the
# rest of the post can be the builder's text, where post() neutralises any marker.
LAUNCHER = "<!-- builder-launcher"
ANSWERED = "<!-- builder-launcher: answered -->"
ANSWERED_THROUGH = "<!-- builder-launcher: answered through {} for #{} -->"
THROUGH = re.compile(r"<!-- builder-launcher: answered(?: through (\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ))?(?: for #(\d+))? -->")
# How a post of the launcher's, from an earlier run that did not finish, is shown to the builder.
EARLIER = "posted by the launcher in an earlier run"

# What the builder keeps of the launcher's environment. Everything else is dropped.
KEEP = {
    "PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "TMPDIR", "HOME",
    "USERPROFILE", "HOMEDRIVE", "HOMEPATH", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA",
    "PROGRAMFILES", "USERNAME", "USER", "LOGNAME", "SHELL", "COMPUTERNAME", "OS",
    "PROCESSOR_ARCHITECTURE", "NUMBER_OF_PROCESSORS", "LANG", "LC_ALL", "TERM",
}

# Never pushed, even when a task names it: the rules the builder works under.
PROTECTED = (".github/", ".claude/", "AGENTS.md", "CLAUDE.md")

# The dry run's one request may wait out every one of Claude Code's retries of a 429:
# measured on 2026-12-13, they took about 210 seconds before the error result came (#96).
PROBE_TIMEOUT_S = 300

# The builder's notes, in its worktree and never committed: its questions, the pull
# request it built, and its answers to a review.
NOTES, QUESTIONS, SUMMARY, REPLIES = ".builder", "questions.md", "summary.md", "replies.md"

# GLM: docs.z.ai/devpack/tool/claude, manual configuration, read 2026-12-13.
BUILDERS = {
    "glm": {
        "key_var": "ZAI_API_KEY",
        "key_shape": r"[0-9a-f]{32}\.[A-Za-z0-9]{16}",
        "key_hint": "32 hex characters, a dot, then 16 letters or digits",
        "model": "glm-5.4",
        "env": {
            "ANTHROPIC_BASE_URL": "https://api.z.ai/api/anthropic",
            "ANTHROPIC_MODEL": "glm-5.4[1m]",
            "ANTHROPIC_DEFAULT_OPUS_MODEL": "glm-5.4[1m]",
            "ANTHROPIC_DEFAULT_SONNET_MODEL": "glm-5.4[1m]",
            "ANTHROPIC_DEFAULT_HAIKU_MODEL": "glm-5.3-flash[1m]",
            "CLAUDE_CODE_AUTO_COMPACT_WINDOW": "1000000",
            "CLAUDE_CODE_MAX_CONTEXT_TOKENS": "1000000",
            "API_TIMEOUT_MS": "3000000",
        },
    },
}

# Key-shaped text, masked wherever the launcher writes or posts output: each builder's key,
# by the very shape that accepts it, then GitHub's and Anthropic's tokens.
MASK = re.compile("|".join([b["key_shape"] for b in BUILDERS.values()] + [
    r"(?i:bearer\s+\S+)", r"sk-[A-Za-z0-9_-]{16,}", r"gh[pousr]_[A-Za-z0-9]{20,}", r"github_pat_[A-Za-z0-9_]{20,}"]))

ALLOW = [
    "Read", "Edit", "Write", "Glob", "Grep",
    "Bash(python -m pytest:*)", "Bash(git status:*)", "Bash(git diff:*)", "Bash(git add:*)",
    "Bash(git commit:*)", "Bash(git log:*)", "Bash(git show:*)", "Bash(ls:*)", "Bash(mkdir:*)",
]


def shell_of(allow: list[str]) -> str:
    """The commands a Bash(<command>:*) rule lets the builder's shell run, for its prompt:
    it learns them here, not by being refused (#104)."""
    return ", ".join(e[len("Bash("):-len(":*)")] for e in allow if e.startswith("Bash(") and e.endswith(":*)"))


SHELL = shell_of(ALLOW)

DENY = [
    "WebFetch", "WebSearch", "Bash(git push:*)", "Bash(gh:*)", "Bash(curl:*)",
    "Read(~/.claude/**)", "Read(~/.ssh/**)", "Read(~/.config/**)",
    "Read(~/AppData/Roaming/**)", "Read(~/AppData/Local/Claude-Data/**)",
]
SETTINGS = {
    # `default`, not `acceptEdits`: CLAUDE_CODE_SUBPROCESS_ENV_SCRUB forces it anyway (Claude Code
    # 2.1.345's own text), and edits come from ALLOW. Read-only commands run without asking.
    "permissions": {"allow": ALLOW, "deny": DENY, "defaultMode": "default"},
    # Claude Code signs commits as co-written by Claude unless told not to, and the builder
    # is not Claude: GLM's first commit carried that line (2026-12-13). `false` hides the
    # commit and PR attribution and the session link (Claude Code 2.1.345's own settings text).
    "attribution": False,
}


def run(cmd, *, cwd=None, env=None, input=None, check=True, timeout=None):
    p = subprocess.run([str(c) for c in cmd], cwd=cwd, env=env, input=input, capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=timeout)
    if check and p.returncode != 0:
        raise SystemExit(f"failed ({p.returncode}): {' '.join(map(str, cmd[:6]))} ...\n{p.stderr.strip()[-2000:]}")
    return p


def git(repo, *args, env=None, check=True, input=None):
    """git that ignores what the builder could leave in the clone's own config: hooks, an
    fsmonitor command, a proxy, a credential helper and replace refs. The builder works in a
    worktree of this clone, and its code runs here."""
    cmd = ["git", "-C", repo, "-c", f"core.hooksPath={os.devnull}", "-c", "core.fsmonitor=false",
           "-c", "http.proxy=", "-c", "http.sslVerify=true",
           # A stalled network ends the call instead of holding it forever.
           "-c", "http.lowSpeedLimit=1000", "-c", "http.lowSpeedTime=60",
           "-c", "credential.helper=", "-c", "credential.helper=!gh auth git-credential", *args]
    return run(cmd, env={**(env or os.environ), "GIT_NO_REPLACE_OBJECTS": "1", "GIT_TERMINAL_PROMPT": "0"},
               check=check, input=input)


def mask(text: str, secret: str = "") -> str:
    text = str(text)
    if secret:
        text = text.replace(secret, "<masked>")
    return MASK.sub("<masked>", text)


def user_env_value(name: str) -> str:
    """A variable from the owner's user environment: the registry on Windows, else this process."""
    if sys.platform == "win32":
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
                return str(winreg.QueryValueEx(k, name)[0])
        except OSError:
            pass
    return os.environ.get(name, "")


def find_claude() -> str:
    """Claude Code on PATH, else the copy inside the Claude app, newest version first."""
    on_path = shutil.which("claude")
    if on_path:
        return on_path
    root = Path(os.environ.get("LOCALAPPDATA", "")) / "Claude-Data"
    found = sorted(root.glob("*/claude-code/*/*/claude.exe"),
                   key=lambda p: tuple(int(x) for x in re.findall(r"\d+", p.parent.parent.name)))
    if not found:
        raise SystemExit("no Claude Code: not on PATH, and not inside the Claude app")
    return str(found[-1])


def slug(text: str) -> str:
    """Whole words of the title, up to 40 characters."""
    out = ""
    for word in re.sub(r"[^a-z0-9]+", " ", text.lower()).split():
        if len(out) + len(word) + 1 > 40:
            break
        out = f"{out}-{word}" if out else word
    return out or "task"


def files_of(task: str) -> list[str]:
    """The paths the task lists under **Files**; [] when it lists none."""
    m = re.search(r"\*\*Files\*\*(.*?)(?=\n\*\*|\Z)", task, re.S)
    return [f.strip() for f in re.findall(r"`([^`\n]+)`", m.group(1))] if m else []


def check_of(task: str) -> str:
    """The check the task names: the first command in backticks under **Done when**, as
    mbi-handoff's template writes it ("`<the check>` passes"). "" when it names none."""
    m = re.search(r"\*\*Done when\*\*(.*?)(?=\n\*\*|\Z)", task, re.S)
    found = re.search(r"`([^`\n]+)`", m.group(1)) if m else None
    return found.group(1).strip() if found else ""


def out_of_scope(changed: list[str], allowed: list[str]) -> list[str]:
    """Changed files the task does not name, and every protected one. A task that names no
    files allows none."""
    return [f for f in changed if f not in allowed or f.startswith(PROTECTED)]


def issue_of(branch: str, pr_body: str | None) -> int | None:
    """The issue a pull request builds: the number in its branch, task/<N>-..., the name both
    this launcher and mbi-handoff give it; else the first issue its body says it closes. The
    body is the builder's words before the launcher's Closes line, so the branch goes first."""
    m = (re.match(r"task/(\d+)-", branch or "")
         or re.search(r"(?i)\b(?:close[sd]?|fix(?:e[sd])?|resolve[sd]?)\s+#(\d+)\b", pr_body or ""))
    return int(m.group(1)) if m else None


class GitHub:
    def __init__(self, login: str, repo: str):
        self.repo, self.login = repo, login
        token = run(["gh", "auth", "token", "--user", login]).stdout.strip()
        self.env = {**os.environ, "GH_TOKEN": token}

    def gh(self, *args, input=None, check=True) -> str:
        # gh is one process, so a time limit on it holds when the network stalls.
        return run(["gh", *args], env=self.env, input=input, check=check, timeout=300).stdout

    def get(self, path: str):
        return json.loads(self.gh("api", path))

    def get_all(self, path: str) -> list:
        """Every page of a list. One page stops at 100, oldest first, and cuts the newest."""
        return json.loads(self.gh("api", "--paginate", path))

    def post(self, number: int, is_pr: bool, text: str, through: str | None = None,
             issue: int | None = None) -> None:
        """A comment, masked. `through` marks the post of a round that pushed its answers, with
        the time of the newest comment that round read, and the task it was a round on."""
        if through and issue is None:
            raise ValueError("a post marked answered through a time names its task too: issue=")
        head = ANSWERED_THROUGH.format(through, issue) if through else MARK
        # The text can hold the builder's own words: a marker there would be read as the
        # launcher's on the next round, so it is shown as text instead.
        text = mask(text).replace(LAUNCHER, "&lt;" + LAUNCHER[1:])
        self.gh("pr" if is_pr else "issue", "comment", str(number), "--repo", self.repo,
                "--body-file", "-", input=f"{head}\n{text}\n")


def launcher_s(gh, items: list) -> list:
    """Only what the launcher's own login wrote: anyone may comment on a public repository,
    and a comment reaches the builder as the lead's review."""
    return [c for c in items if ((c.get("user") or {}).get("login") or "").lower() == gh.login.lower()]


def answered(gh, pr: int, issue: int) -> bool:
    """Whether a post of the launcher's on the pull request already carries the answered marker
    for this task. A round on it writes it, and so does a build on its branch: after that, the
    same command is that task's round."""
    for c in launcher_s(gh, gh.get_all(f"repos/{gh.repo}/issues/{pr}/comments?per_page=100")):
        m = THROUGH.match((c["body"] or "").lstrip())
        if m and m.group(2) == str(issue):
            return True
    return False


def review_input(gh, pr: int, issue: int) -> list[dict]:
    """What a round on the pull request reads for its task, oldest first: each comment and
    review posted after the launcher's last answered round on that task. The launcher's own
    posts among them come from earlier runs that did not finish (they may have pushed
    unfinished work); they are kept as context, labelled, without the marker."""
    talk = launcher_s(gh, gh.get_all(f"repos/{gh.repo}/issues/{pr}/comments?per_page=100"))
    inline = launcher_s(gh, gh.get_all(f"repos/{gh.repo}/pulls/{pr}/comments?per_page=100"))
    reviews = launcher_s(gh, gh.get_all(f"repos/{gh.repo}/pulls/{pr}/reviews?per_page=100"))
    since = ""
    for c in talk:
        m = THROUGH.match((c["body"] or "").lstrip())
        # A post from an older launcher names no task: it counts for every one.
        if m and m.group(2) in (None, str(issue)):
            since = max(since, m.group(1) or c["created_at"])
    items = [{"id": c["id"], "at": c["created_at"], "where": "", "body": c["body"]} for c in talk]
    items += [{"id": c["id"], "at": c["created_at"],
               "where": f'{c["path"]}:{c.get("line") or c.get("original_line") or ""}', "body": c["body"]}
              for c in inline]
    items += [{"id": r["id"], "at": r.get("submitted_at") or "", "where": f'review, {r["state"].lower()}',
               "body": r["body"]} for r in reviews]
    keep = []
    for it in items:
        body = (it["body"] or "").strip()
        # An answered post holds the builder's own answers: the round after reads the lead's.
        if it["at"] <= since or THROUGH.match(body):
            continue
        if MARK in body:
            it, body = {**it, "where": EARLIER}, body.replace(MARK, "").strip()
        if body:
            keep.append({**it, "body": body})
    return sorted(keep, key=lambda x: x["at"])


RULES = f"""Rules:
- Change only the files the task lists under **Files**. Never touch {", ".join(PROTECTED[:-1])} or {PROTECTED[-1]}.
- If the task is unclear, or needs a file it does not list, write your questions to {NOTES}/{QUESTIONS} and stop.
  The launcher saves what you have done so far.
- Run the check the task names under **Done when** until it passes, then commit, with a message that says what changed.
- Your shell runs the task's check and only these commands: {SHELL}; and the read-only commands that need no
  approval, such as cat, grep and find. Anything else is refused, python -c and git config included. It starts in
  this folder: run one command at a time, with no cd and no && or ; chain. The commit identity is already set.
- Add new commits. Never amend, rebase or reset a commit that is already there: such a round is not pushed.
- Write an invisible character (a no-break space, a direction mark, a zero-width space) in code by its code point, as
  chr(0xA0) in Python, never as the character itself: an edit cannot tell it from a space or from nothing. Not as a
  backslash escape either: one typed into an edit can arrive as the character itself.
- The task's **How to deliver** steps are for builders that work on GitHub themselves. Skip them: you have no
  GitHub or network access, and the launcher pushes your commits and opens the pull request.
- If the repository has an AGENTS.md, follow it as well.
"""


def prompt_for(repo: str, number: int, title: str, task: str, pr: int | None, review: list[dict] | None) -> str:
    if pr is None:
        text = (f"You are the builder. Build issue #{number} of {repo}: {title}\n{RULES}"
                f"- When you are done, write {NOTES}/{SUMMARY}: its first line is the pull request's title, "
                "then what changed and the check's result.\n")
    else:
        text = (f"You are the builder. Pull request #{pr} builds issue #{number} of {repo}: {title}\n{RULES}"
                "- The lead reviewed it. Answer each comment below marked must fix or should fix: fix it, or say why not. "
                f"Leave anything marked optional alone. Then write {NOTES}/{REPLIES} with a `## <comment id>` section "
                "for each comment you answered, saying what you changed or why not.\n"
                f"- A comment {EARLIER} says what that run asked, or why it stopped. "
                "It is context: it needs no answer and no section.\n"
                "- Where an earlier run stopped with questions, the lead's comments after it answer them: "
                "follow the answers, and finish the task.\n")
    text += f"\nThe task, as the lead wrote it:\n\n<task>\n{task.strip()}\n</task>\n"
    if review:
        text += "\n<review>\n" + "\n\n".join(
            f"## comment {c['id']}" + (f" ({c['where']})" if c["where"] else "") + f"\n{c['body']}"
            for c in review) + "\n</review>\n"
    return text + "\nWork only in this folder.\n"


def builder_env(name: str, cfg: Path, key: str) -> dict:
    env = {k: v for k, v in os.environ.items() if k.upper() in KEEP}
    env.update(BUILDERS[name]["env"])
    who, email = f"{name.upper()} builder", f"{name}-builder@example.invalid"
    env.update({
        "ANTHROPIC_AUTH_TOKEN": key,
        "CLAUDE_CONFIG_DIR": str(cfg),
        "GH_CONFIG_DIR": str(cfg / "gh"),
        "DISABLE_AUTOUPDATER": "1",
        "DISABLE_TELEMETRY": "1",
        "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GCM_INTERACTIVE": "never",
        "GIT_CONFIG_COUNT": "1",
        "GIT_CONFIG_KEY_0": "credential.helper",
        "GIT_CONFIG_VALUE_0": "",
        "GIT_AUTHOR_NAME": who, "GIT_AUTHOR_EMAIL": email,
        "GIT_COMMITTER_NAME": who, "GIT_COMMITTER_EMAIL": email,
        "PYTHONUTF8": "1",
        # Claude Code keeps Anthropic credentials, the model key here, out of the commands it runs.
        "CLAUDE_CODE_SUBPROCESS_ENV_SCRUB": "1",
    })
    return env


def check_env(env: dict) -> dict:
    """The builder's environment without its model key or its Claude settings: what the
    check needs to run its code, and nothing that code could leak."""
    return {k: v for k, v in env.items() if not k.startswith(("ANTHROPIC_", "CLAUDE_", "API_TIMEOUT"))}



def exclude(clone: Path, *patterns: str) -> None:
    """Keep the worktrees and the builder's notes out of git, in every worktree of the clone."""
    common = Path(git(clone, "rev-parse", "--path-format=absolute", "--git-common-dir").stdout.strip())
    path = common / "info" / "exclude"
    path.parent.mkdir(parents=True, exist_ok=True)
    have = path.read_text(encoding="utf-8").splitlines() if path.exists() else []
    missing = [p for p in patterns if p not in have]
    if missing:
        # Many editors save the file with no final newline: start on a line of its own.
        ends = path.read_bytes().endswith(b"\n") if path.exists() and path.stat().st_size else True
        with path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(("" if ends else "\n") + "".join(f"{p}\n" for p in missing))


def remove_worktree(clone: Path, path: Path) -> bool:
    """Remove a worktree of the clone, its folder and its registration. False when the folder
    stays: on Windows a process the builder or the check started can hold a file in it."""
    git(clone, "worktree", "remove", "--force", path, check=False)
    if path.exists():
        shutil.rmtree(path, ignore_errors=True)
    git(clone, "worktree", "prune", check=False)
    return not path.exists()


def commit_left(wt: Path, allowed: list[str], env: dict, message: str) -> list[str]:
    """Commit what the builder left uncommitted when allowed by the task, leaving the rest
    out. Returns the files left out, sorted."""
    git(wt, "reset", "-q", env=env)
    changed = [f for f in git(wt, "diff", "--name-only", "--no-renames", "-z", env=env).stdout.split("\0") if f]
    untracked = [f for f in git(wt, "ls-files", "--others", "--exclude-standard", "-z", env=env).stdout.split("\0") if f]
    names = sorted(set(changed + untracked))
    outside = sorted(out_of_scope(names, allowed))
    keep = [f for f in names if f not in outside]
    if keep:
        git(wt, "--literal-pathspecs", "add", "-A", "--", *keep, env=env)
        if git(wt, "diff", "--cached", "--quiet", env=env, check=False).returncode != 0:
            git(wt, "-c", "commit.gpgsign=false", "commit", "-q", "-m", message, env=env)
    return outside


def kill_tree(p: subprocess.Popen) -> None:
    """Stop a process and every process it started."""
    if sys.platform == "win32":
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    else:
        try:
            os.killpg(p.pid, 9)
        except ProcessLookupError:
            pass  # it ended on its own first
    p.wait()


def run_check(command: str, cwd: Path, env: dict, out: Path, timeout_s: int) -> int | None:
    """Run the check with its output in a file, not a pipe: on Windows a shell's child keeps a
    pipe open after the shell is killed, and the wait never ends. Past its time the whole
    tree is stopped. Returns the exit code, or None when it was stopped."""
    with out.open("w", encoding="utf-8") as f:
        p = subprocess.Popen(command, shell=True, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT,
                             start_new_session=sys.platform != "win32")
        try:
            return p.wait(timeout=timeout_s)
        except subprocess.TimeoutExpired:
            kill_tree(p)
            return None


# Z.ai writes the time its 5-hour quota comes back in its own zone, UTC+8 (#143).
ZAI_TZ = timezone(timedelta(hours=8))


def quota_reset(text: str) -> float | None:
    """When a [1308] or [1310] answer says the plan's limit comes back, as a Unix time, or None."""
    m = re.search(r"\[13(?:08|10)\].*?reset at (\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})", text)
    if not m:
        return None
    return datetime.strptime(m[1], "%Y-%m-%d %H:%M:%S").replace(tzinfo=ZAI_TZ).timestamp()


def run_builder(cmd: list[str], cwd: Path, env: dict, prompt: str, log: Path, timeout_s: int,
                expect_model: str, secret: str) -> tuple[dict, dict, str | None, int]:
    """Run the builder and keep its stream, masked, through its last result. Stop it at once when its first line
    shows it is not isolated, and when the model's server refuses the key. A 429 is left to Claude Code's own
    retries, and named at the end when every retry failed. Returns (init, result, problem, exit code)."""
    # limited: a 429 came, and the builder has not answered since. Claude Code waits and retries
    # by itself, so the run reads on, and names the cause at the end when every retry failed.
    init, result, limited = {}, {}, False
    # The builder's running background tasks, as its last background_tasks_changed line lists
    # them. A result while one runs is not the builder's last: Claude Code starts another turn
    # when the task ends.
    running = []
    fired = threading.Event()
    with log.open("w", encoding="utf-8") as out:
        # Its own process group on POSIX, so that kill_tree stops what it started too: a test
        # it left running would hold the worktree, and its output would keep the stream open.
        p = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
                             start_new_session=sys.platform != "win32")

        def stop() -> None:
            fired.set()
            kill_tree(p)

        timer = threading.Timer(timeout_s, stop)
        timer.start()
        try:
            p.stdin.write(prompt)
            p.stdin.close()
            for line in p.stdout:
                out.write(mask(line, secret))
                try:
                    msg = json.loads(line)
                except ValueError:
                    continue
                kind = (msg.get("type"), msg.get("subtype"))
                if not init and msg.get("type") in ("assistant", "result"):
                    kill_tree(p)
                    return init, result, ("isolation check failed: no init line came before the builder's first "
                                          "reply, so its tools and its model went unchecked"), 7
                if kind == ("system", "init") and not init:
                    init = msg
                    bad = []
                    if msg.get("mcp_servers"):
                        bad.append(f"MCP servers loaded: {[s.get('name') for s in msg['mcp_servers']]}")
                    if expect_model not in str(msg.get("model", "")).lower():
                        bad.append(f"model is {msg.get('model')!r}")
                    if bad:
                        kill_tree(p)
                        return init, result, "isolation check failed: " + "; ".join(bad), 7
                # An assistant line is the builder's reply, so a retry got through. One with
                # is_api_error_message true is Claude Code's report of a failed request: it changes nothing.
                if msg.get("type") == "assistant" and msg.get("is_api_error_message") is not True:
                    limited = False
                if kind == ("system", "api_retry"):
                    status = msg.get("error_status")
                    if status in (401, 403):
                        kill_tree(p)
                        return init, result, (f"the model's server refused the request: {status} "
                                               f"{msg.get('error')} (the key is wrong)"), 8
                    if status == 429:
                        # Claude Code waits, and retries by itself: ten retries took about 210
                        # seconds on 2026-12-13 (#96). The cause is named at the end.
                        limited = True
                if kind == ("system", "background_tasks_changed"):
                    running = msg.get("tasks") or []
                if msg.get("type") == "result":
                    result = msg
                    if not running:
                        break
            # A result with no background task running is the builder's last line: stop reading there,
            # and stop its tree. When the builder ended on its own, a process it left running may
            # survive: on Windows the builder has usually exited before this line reaches it (#78).
            kill_tree(p)
        finally:
            timer.cancel()
            if p.poll() is None:
                kill_tree(p)
    if fired.is_set():
        return init, result, f"stopped after {timeout_s // 60} minutes without finishing", 6
    if not result:
        return init, result, f"the builder ended without a result (exit {p.returncode})", 6
    if result.get("is_error") and limited:
        # The [1308] is in the result's text only (measured on 2026-12-15, PR #153), so the cause
        # is read here, at the end, and nowhere earlier.
        text = mask(str(result.get("result") or ""), secret)[:300]
        if "[1113]" in text:
            why = "the key is not a Coding Plan key"
        elif "[1308]" in text or "[1310]" in text:
            why = ("the plan's 5-hour quota is used up" if "[1308]" in text
                   else "the plan's weekly or monthly limit is used up")
            reset = quota_reset(text)
            if reset is not None:
                when = datetime.fromtimestamp(reset, timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
                why = f"{why}, until {when} UTC"
        else:
            why = "too many builds at once, or the plan's quota is used up"
        return init, result, f"the model's server refused every retry: 429 ({why}): {text}", 8
    return init, result, None, 0


def try_lock(path: Path):
    """An open file holding an exclusive lock on path, or None while another holds it. The
    operating system drops the lock when the process ends, however it ends (#129)."""
    f = open(path, "a+b")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError:
        f.close()
        return None


def read_cap(path: Path) -> int:
    """How many runs of the builder may go at once, from the owner's file: 3, the owner's cap
    for GLM (#129), written there when the file is missing. take_slot reads it on every pass,
    so the owner changes it while runs wait. Anything but a whole number of 1 or more stops
    the launch."""
    if not path.exists():
        # LF on every system: the file is the owner's to read and to change.
        with path.open("w", encoding="utf-8", newline="\n") as f:
            f.write("3\n")
        return 3
    text = path.read_text(encoding="utf-8").strip()
    if text.isdecimal() and int(text) >= 1:
        return int(text)
    raise SystemExit(f"{path} must hold a whole number of 1 or more")


COOL_S = 600  # a 429 in any run's log holds every new run back this long (#129)


def last_429(runs: Path, now: float) -> float | None:
    """The time of the newest 429 in the builder's run logs within COOL_S of now, or None."""
    newest = None
    for f in runs.glob("*.jsonl"):
        if now - f.stat().st_mtime > COOL_S:
            continue  # not written in the window, so it holds no line from it
        with f.open(encoding="utf-8") as log:
            for line in log:
                # Not parsed unless it can be a 429: take_slot reads every recent log whole, on each pass.
                if "api_retry" not in line:
                    continue
                try:
                    msg = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(msg, dict) or (msg.get("type"), msg.get("subtype"),
                                                 msg.get("error_status")) != ("system", "api_retry", 429):
                    continue
                try:
                    at = datetime.fromisoformat(msg["written_at"].replace("Z", "+00:00")).timestamp()
                except (AttributeError, KeyError, ValueError):
                    continue
                if now - COOL_S <= at <= now:
                    newest = at if newest is None else max(newest, at)
    return newest


QUOTA_LOGS_S = 5 * 3600  # a 1308 names a time at most 5 hours on


def quota_until(runs: Path, now: float) -> float | None:
    """The latest time a run's log says the plan's 5-hour quota comes back, when it is after now, or None."""
    until = None
    for f in runs.glob("*.jsonl"):
        if now - f.stat().st_mtime > QUOTA_LOGS_S:
            continue  # not written in the window, so it holds no line from it
        with f.open(encoding="utf-8") as log:
            for line in log:
                # Not parsed unless it can hold a 1308: take_slot reads every recent log whole, on each pass.
                if "[1308]" not in line:
                    continue
                try:
                    msg = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(msg, dict) or msg.get("type") != "result" or not isinstance(msg.get("result"), str):
                    continue
                at = quota_reset(msg["result"])
                if at is not None and at > now:
                    until = at if until is None else max(until, at)
    return until


def take_slot(folder: Path, cap_file: Path, rank: int, poll_s: float = 10, say=print, runs: Path | None = None):
    """Wait for a free slot and return the open file that holds it, which the run keeps until
    it ends. No more runs than the cap go at once, across every session and repository.

    The line is kept in folder's lock files, and the operating system keeps them honest: a
    lock goes when the process holding it ends, however it ends, so nobody frees a slot by
    hand. Each launcher holds the lock on its own place, wait-<rank>-<time>-<pid>.lock, whose
    name sorts into the line's order: rank 0 (a review round) before rank 1 (a build), then
    the oldest. A place ahead whose lock is free belongs to a launcher that has ended: it is
    removed, and nobody waits behind it. The slots are the locks on slot-<i>.lock (#129).

    With runs, the folder of the run logs, a run also waits while any of them shows a 429 in
    the last COOL_S seconds, or a 5-hour quota that comes back after now. Its place in line
    is kept while it waits, as it is while it waits for the cap."""
    folder.mkdir(parents=True, exist_ok=True)
    place = folder / f"wait-{rank}-{time.time_ns():020d}-{os.getpid()}.lock"
    held = try_lock(place)
    try:
        last = None
        last_hold = (None, None)
        while True:
            quota = quota_until(runs, time.time()) if runs else None
            if quota is not None:
                if quota != last_hold[0]:
                    say(f"waiting for a builder slot: the plan's 5-hour quota is used up until "
                        f"{time.strftime('%H:%M:%S', time.gmtime(quota))} UTC")
                last_hold = (quota, None)
                time.sleep(poll_s)
                continue
            retry = last_429(runs, time.time()) if runs else None
            if retry is not None:
                if retry != last_hold[1]:
                    say(f"waiting for a builder slot: a 429 at "
                        f"{time.strftime('%H:%M:%S', time.localtime(retry))}, held back {COOL_S // 60} minutes")
                last_hold = (None, retry)
                time.sleep(poll_s)
                continue
            last_hold = (None, None)
            cap = read_cap(cap_file)
            ahead = 0
            for path in sorted(folder.glob("wait-*.lock"), key=lambda p: p.name):
                if path.name >= place.name:
                    break
                other = try_lock(path)
                if other is None:
                    ahead += 1
                else:
                    other.close()
                    try:
                        path.unlink()
                    except OSError:
                        pass
            running = 0
            for i in range(cap):
                count = try_lock(folder / f"slot-{i}.lock")
                if count is None:
                    running += 1
                else:
                    count.close()
            if not ahead:
                for i in range(cap):
                    slot = try_lock(folder / f"slot-{i}.lock")
                    if slot is not None:
                        return slot
            # Said when the line moves, not on every pass: a run can wait here for an hour.
            if (ahead, running) != last:
                say(f"waiting for a builder slot: {ahead} ahead in line, {running} of {cap} running")
                last = (ahead, running)
            time.sleep(poll_s)
    finally:
        held.close()
        try:
            place.unlink()
        except OSError:
            pass


def main() -> int:
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--repo", required=True, type=Path, help="a local clone of the target repository")
    a.add_argument("--gh-user", required=True, help="the GitHub login the launcher acts as")
    a.add_argument("--issue", type=int, help="build this task")
    a.add_argument("--pr", type=int, help="answer the review on this pull request")
    a.add_argument("--builder", default="glm", choices=sorted(BUILDERS))
    a.add_argument("--test", help="the check, only for a task that names none under **Done when**")
    a.add_argument("--max-turns", type=int, default=120)
    a.add_argument("--timeout-min", type=int, default=120, help="the builder's time limit")
    a.add_argument("--check-timeout-min", type=int, default=20, help="the check's own time limit")
    a.add_argument("--dry-run", action="store_true")
    a.add_argument("--keep", action="store_true", help="keep the worktree afterwards")
    args = a.parse_args()
    if not (args.issue or args.pr):
        a.error("give --issue, or --pr")
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

    clone = args.repo.resolve()
    url = git(clone, "remote", "get-url", "origin").stdout.strip()
    repo = re.search(r"github\.com[:/](.+?)(?:\.git)?$", url).group(1)
    gh = GitHub(args.gh_user, repo)
    issue_no, updated, mode = args.issue, None, "build"
    if args.pr:
        p = gh.get(f"repos/{repo}/pulls/{args.pr}")
        if p["state"] != "open":
            raise SystemExit(f"#{args.pr} is {'merged' if p.get('merged_at') else 'closed'}: nothing to answer")
        if (p["head"].get("repo") or {}).get("full_name") != repo:
            raise SystemExit(f"#{args.pr} comes from another repository; the builder works on this one's branches only")
        branch = p["head"]["ref"]
        # Kept from before the builder ran: a task built on this branch posts that it was
        # answered through this time, so the task's round after reads what was posted since.
        updated = p["updated_at"]
        own = issue_of(branch, p["body"])
        issue_no = issue_no or own
        if not issue_no:
            raise SystemExit(f"#{args.pr} names no issue it builds: to build a task on its branch,"
                             " pass --issue with that task")
        # A task given with --issue, that is not the pull request's own, is built on its branch
        # while no post there says it was answered: the builder reads the task only, and the
        # launcher pushes to that branch. Once a post does, the same command is that task's round.
        mode = "build" if args.issue and args.issue != own and not answered(gh, args.pr, args.issue) else "round"
    issue = gh.get(f"repos/{repo}/issues/{issue_no}")
    author = (issue.get("user") or {}).get("login") or ""
    if author.lower() != args.gh_user.lower():
        raise SystemExit(f"#{issue_no} was opened by {author}, not {args.gh_user}: the builder takes its tasks from the lead")
    task, title = issue["body"] or "", issue["title"]
    named = check_of(task)
    if args.test and named and args.test.strip() != named:
        raise SystemExit(f"--test is `{args.test}`, but #{issue_no} names `{named}` under **Done when**:"
                         " one check decides, so correct the task or leave --test out")
    check = (args.test or named).strip()
    if not check:
        raise SystemExit(f"#{issue_no} names no check under **Done when** (\"`<the check>` passes\"): add it, or pass --test")
    main_branch = gh.get(f"repos/{repo}")["default_branch"]

    git(clone, "fetch", "-q", "origin", env=gh.env)
    if not args.pr:
        branch = f"task/{issue_no}-{slug(title)}"
        if git(clone, "ls-remote", "--heads", "origin", branch, env=gh.env).stdout.strip():
            open_pr = gh.gh("pr", "list", "--repo", repo, "--head", branch, "--state", "open",
                            "--json", "number", "--jq", ".[].number").split()
            raise SystemExit(f"{branch} is already on GitHub: answer its pull request with --pr {open_pr[0]}" if open_pr else
                             f"{branch} is already on GitHub, with no open pull request: open it with"
                             f" `gh pr create --repo {repo} --head {branch} --base {main_branch}`, or delete the branch")
    base = git(clone, "rev-parse", "--verify", f"origin/{branch if args.pr else main_branch}^{{commit}}").stdout.strip()
    wt = clone / ".claude" / "worktrees" / f"builder-{issue_no}"
    if wt.exists():
        raise SystemExit(f"a worktree is already there: {wt}")
    exclude(clone, "/.claude/worktrees/", f"{NOTES}/")
    git(clone, "worktree", "add", "-q", "-B", branch, wt, base)

    def cleanup() -> None:
        if unsaved:
            print(f"Kept: {wt}. What the builder left there may not be on GitHub: save it, then remove"
                  " the worktree before the next run.", file=sys.stderr)
            return
        if not args.keep:
            if not remove_worktree(clone, wt):
                print(f"Left behind: {wt}. A process the builder started holds a file there: stop"
                      " the one whose command line names this folder, by its id, then delete the folder.", file=sys.stderr)
            git(clone, "branch", "-D", branch, check=False)

    slot, unsaved = None, False
    try:
        b = BUILDERS[args.builder]
        cfg = Path.home() / ".claude-builders" / args.builder
        (cfg / "gh").mkdir(parents=True, exist_ok=True)
        (cfg / "runs").mkdir(exist_ok=True)
        # A slot for as long as the run goes, a dry run's probe included. A review round goes
        # ahead of a new build: its pull request is waiting on it.
        slot = take_slot(cfg / "slots", cfg / "cap.txt", 0 if mode == "round" else 1,
                         say=lambda s: print(s, file=sys.stderr, flush=True), runs=cfg / "runs")
        # The shared settings hold what every run has. Written only when they differ, and whole,
        # so a run never reads half of them, and an older launcher's check rule does not stay.
        shared, every = cfg / "settings.json", json.dumps(SETTINGS, indent=2)
        if not shared.exists() or shared.read_text(encoding="utf-8") != every:
            part = shared.with_name(f"settings.{os.getpid()}.part")
            part.write_text(every, encoding="utf-8")
            os.replace(part, shared)
        key = user_env_value(b["key_var"]).strip()
        key_ok = bool(re.fullmatch(b["key_shape"], key))
        env = builder_env(args.builder, cfg, key or "not-set")
        # A round reads the pull request. A task built on its branch reads the task only.
        review = review_input(gh, args.pr, issue_no) if mode == "round" else None
        if mode == "round" and all(c["where"] == EARLIER for c in review):
            raise SystemExit(f"no review comments on #{args.pr} after the builder's last answer")
        prompt = prompt_for(repo, issue_no, title, task, args.pr if mode == "round" else None, review)
        claude = find_claude()
        expect = b["model"].split("-")[0]
        stamp = time.strftime("%Y%m%d-%H%M%S")
        log = cfg / "runs" / f"{stamp}-{repo.replace('/', '_')}-{issue_no}{f'-pr{args.pr}' if args.pr else ''}.jsonl"
        # The builder may run the task's check itself, whatever command it is. The rule is this
        # run's own: two runs on two issues at once must not trade checks.
        own = log.with_suffix(".settings.json")
        own.write_text(json.dumps({**SETTINGS, "permissions": {
            **SETTINGS["permissions"], "allow": ALLOW + [f"Bash({check}:*)"]}}, indent=2), encoding="utf-8")
        cmd = [claude, "-p", "--output-format", "stream-json", "--verbose", "--max-turns", str(args.max_turns),
               "--settings", str(own)]
        print(json.dumps({"repo": repo, "issue": issue_no, "pr": args.pr, "mode": mode, "branch": branch,
                          "base": base, "worktree": str(wt), "claude": claude, "task_files": files_of(task),
                          "builder_env": sorted(env)}, indent=1))

        if args.dry_run:
            print("\n--- prompt ---\n" + prompt)
            cred = run(["git", "-C", wt, "credential", "fill"], env=env, check=False,
                       input="protocol=https\nhost=github.com\n\n")
            fails, probe = [], 0
            reach = "password=" in cred.stdout
            print("git credentials reachable by the builder's tools:", "yes" if reach else "no")
            st = run(["gh", "auth", "status"], env=env, check=False)
            print("gh login reachable by the builder's tools:", "yes" if st.returncode == 0 else "no")
            print("(Its code is another matter: it runs as the owner, and reaches what the owner's account can.)")
            print("model key set:", "yes" if key else "no", "| looks right:", "yes" if key_ok else "no")
            fails += ["git credentials"] * reach + ["gh login"] * (st.returncode == 0) + ["key"] * (not key_ok)
            if key_ok:
                # One tiny request through Claude Code itself: the Coding Plan serves its supported
                # tools only, so the launcher never calls the model's API directly.
                _, res, why, probe = run_builder([claude, "-p", "--output-format", "stream-json", "--verbose",
                                              "--max-turns", "1", "--tools", ""], wt, env,
                                             "Reply with the single word OK.", log.with_suffix(".dry-run.jsonl"),
                                             PROBE_TIMEOUT_S, expect, key)
                why = why or (mask(str(res.get("result", "no answer")), key)[:300] if not res or res.get("is_error") else None)
                print("model server answers:", "yes" if why is None else f"no: {why}")
                fails += ["model"] * (why is not None)
            print("dry run:", "every check passed" if not fails else "failed: " + ", ".join(fails))
            return (probe or 2) if fails else 0

        if not key_ok:
            raise SystemExit(f"{b['key_var']} is {'not set' if not key else f'{len(key)} characters and not the right shape'}:"
                             f" a key is {b['key_hint']}. Copy it with the site's copy button and set it again.")
        t0 = time.time()
        init, result, problem, code = run_builder(cmd, wt, env, prompt, log, args.timeout_min * 60, expect, key)
        print(f"Log: {log}", file=sys.stderr)
        if problem:
            print(f"{problem}. Log: {log}", file=sys.stderr)
            return code
        minutes = round((time.time() - t0) / 60, 1)
        turns = result.get("num_turns", "?")
        # A round posts on the pull request. A build posts on its task, a build on a pull
        # request's branch included.
        where = (args.pr, True) if mode == "round" else (issue_no, False)
        who = f"**Builder: {args.builder.upper()}** ({init.get('model', b['model'])}, {turns} turns, {minutes} min)"
        notes = wt / NOTES

        def check_at(head: str) -> tuple[int | None, Path]:
            """The check's exit code, None past its time, and its output file. It runs on a clean checkout
            of exactly the commit that would be pushed, in the builder's environment minus its model key."""
            # A folder of its own each run: one an earlier check could not remove stops nothing.
            chk = clone / ".claude" / "worktrees" / f"check-{issue_no}-{stamp}"
            git(clone, "worktree", "add", "-q", "--detach", chk, head)
            out = log.with_suffix(".check.txt")
            try:
                status = run_check(check, chk, check_env(env), out, args.check_timeout_min * 60)
            finally:
                if not remove_worktree(clone, chk):
                    print(f"Left behind: {chk}. A process the check started holds a file there: stop"
                          " the one whose command line names this folder, by its id, then delete the folder.", file=sys.stderr)
            return status, out

        if (notes / QUESTIONS).exists():
            unsaved = True
            questions = (notes / QUESTIONS).read_text(encoding="utf-8").strip()
            left_out = commit_left(wt, files_of(task), check_env(env), f"Unfinished: {title}")
            head = git(wt, "rev-parse", "HEAD").stdout.strip()
            # Where the questions are, for the session that reads stdout: the draft's address comes later.
            pushed, link = False, f"https://github.com/{repo}/pull/{args.pr}" if args.pr else None
            if head == base and not left_out:
                gh.post(*where, f"{who} stopped with questions. Nothing was pushed.\n\n{questions}")
                unsaved = False
            else:
                reason, extra = None, ""
                if git(clone, "merge-base", "--is-ancestor", base, head, check=False).returncode != 0:
                    reason = "it rewrote commits that were already there (an amend, a rebase or a reset)"
                else:
                    changed = [f for f in git(clone, "diff", "--name-only", "--no-renames", "-z", base, head).stdout.split("\0") if f]
                    outside = out_of_scope(changed, files_of(task))
                    if outside:
                        reason = "it changed files outside the task: " + ", ".join(f"`{f}`" for f in outside)
                    elif head == base and left_out:
                        reason = "it changed files outside the task: " + ", ".join(f"`{f}`" for f in left_out)
                if reason is None:
                    status, _ = check_at(head)
                    res = git(clone, "push", "-q", "origin", f"{head}:refs/heads/{branch}", env=gh.env, check=False)
                    if res.returncode != 0:
                        refusal = mask(res.stderr.strip())[-800:]
                        reason = "GitHub refused the push"
                        extra = f"\n\n```\n{refusal}\n```"
                    else:
                        pushed = True
                if not pushed:
                    gh.post(*where, f"{who} stopped with questions. Nothing was pushed, because {reason}."
                            f" Its work is kept in `.claude/worktrees/{wt.name}` of the lead's clone.{extra}\n\n{questions}")
                else:
                    check_result = ("passes on" if status == 0
                                    else f"ran past {args.check_timeout_min} minutes on" if status is None
                                    else "fails on")
                    state = (f"Waits on {repo}#{where[0]}: the lead's answers to the builder's questions.\n\n"
                             "**Not done yet**\n"
                             "- The task: the builder stopped before the end.\n"
                             f"- The check: `{check}` {check_result} `{head[:7]}`.")
                    if left_out:
                        state += "\n- Left out, because the task does not list them: " + ", ".join(f"`{f}`" for f in left_out) + "."
                    if mode == "round":
                        gh.post(args.pr, True, f"{who} stopped with questions. Its work so far is pushed: `{head[:7]}`."
                                f" It is not finished.\n\n{questions}\n\n{state}")
                        unsaved = False
                    elif args.pr:
                        gh.post(issue_no, False, f"{who} stopped with questions. Its work so far is pushed: `{head[:7]}`."
                                f" It is not finished.\n\n{questions}\n\n{state}")
                        gh.post(args.pr, True, f"{who} stopped with questions while it built #{issue_no} on this branch."
                                f" Its work so far is pushed: `{head[:7]}`. It is not finished, so this pull request is"
                                f" not ready to merge. The questions are on #{issue_no}.")
                        unsaved = False
                    else:
                        body = mask(f"{who} stopped with questions. This draft holds its work so far, and the questions are in the"
                                    f" first comment.\n\n{state}\n\nCloses #{issue_no}\n\n{MARK}\n"
                                    "Opened by the builder launcher. The lead answers here, in a comment.\n\n"
                                    "🤖 Generated with [Claude Code](https://claude.com/claude-code)\n")
                        try:
                            link = gh.gh("pr", "create", "--draft", "--repo", repo, "--head", branch, "--base", main_branch,
                                         "--title", mask(title)[:120], "--body-file", "-", input=body).strip()
                        except SystemExit:
                            gh.post(issue_no, False, f"{who} stopped with questions. Its work so far is pushed to `{branch}` at"
                                    f" `{head[:7]}`, but GitHub refused to open the draft pull request. Open it with"
                                    f" `gh pr create --draft --repo {repo} --head {branch} --base {main_branch}`."
                                    f"\n\n{questions}\n\n{state}")
                            unsaved = False
                        else:
                            pr_no = int(link.rstrip("/").rsplit("/", 1)[-1])
                            gh.post(pr_no, True, f"{who} stopped with questions. Its work so far is pushed: `{head[:7]}`.\n\n{questions}")
                            unsaved = False
            print(json.dumps({"questions": link, "head": head, "pushed": pushed, "log": str(log)}))
            return 3
        head = git(wt, "rev-parse", "HEAD").stdout.strip()
        commits = git(clone, "rev-list", "--count", f"{base}..{head}").stdout.strip()
        if result.get("is_error") or commits == "0":
            # A run can end in error after it committed, at the turn limit for one, and its
            # commits are then unfinished work: nothing is pushed either way.
            why = (f"stopped before it finished ({result.get('subtype') or 'error'})" if result.get("is_error")
                   else "ended without a commit")
            detail = str(result.get("result") or "").strip()[:500]
            gh.post(*where, f"{who} {why}. Nothing was pushed." + (f"\n\n{detail}" if detail else ""))
            return 6
        # Its commits go on top of the branch as it was. An amend or a rebase would make the push
        # rewrite the pull request's history, and GitHub would refuse it after the whole round.
        if git(clone, "merge-base", "--is-ancestor", base, head, check=False).returncode != 0:
            gh.post(*where, f"{who} rewrote commits that were already there (an amend, a rebase or a reset)."
                    " Nothing was pushed.")
            return 4
        # From the commit resolved before the builder ran, which it cannot move. A rename counts
        # as a deletion and an addition, so a protected file cannot leave under a task's name.
        changed = [f for f in git(clone, "diff", "--name-only", "--no-renames", "-z", base, head).stdout.split("\0") if f]
        outside = out_of_scope(changed, files_of(task))
        if outside:
            gh.post(*where, f"{who} changed files outside the task: " + ", ".join(f"`{f}`" for f in outside)
                    + ". Nothing was pushed.")
            return 4
        left = git(wt, "status", "--porcelain").stdout.strip()

        status, out = check_at(head)
        if status != 0:
            why = f"ran past {args.check_timeout_min} minutes and was stopped" if status is None else "fails on its commit"
            gh.post(*where, f"{who} committed, but `{check}` {why}. Nothing was pushed.\n\n```\n"
                    + out.read_text(encoding="utf-8", errors="replace")[-1500:] + "\n```")
            return 5

        pushed = git(clone, "push", "-q", "origin", f"{head}:refs/heads/{branch}", env=gh.env, check=False)
        if pushed.returncode != 0:
            refusal = mask(pushed.stderr.strip())[-800:]
            gh.post(*where, f"{who} committed and the check passed, but GitHub refused the push, so nothing was"
                    f" pushed. Someone may have pushed to `{branch}` while the builder worked.\n\n```\n{refusal}\n```")
            raise SystemExit(f"GitHub refused the push to {branch}:\n{refusal}")
        unpushed = (f"\n\nThe builder left changes it did not commit, and they were not pushed:\n```\n{left}\n```"
                    if left else "")
        if mode == "round":
            replies = notes / REPLIES
            gh.post(args.pr, True, f"{who} answered the review and pushed `{head[:7]}`.\n\n"
                    + (replies.read_text(encoding="utf-8") if replies.exists() else "(It wrote no answers.)") + unpushed,
                    through=max(c["at"] for c in review), issue=issue_no)
            link = f"https://github.com/{repo}/pull/{args.pr}"
        elif args.pr:
            # A task built on the pull request's branch: no pull request is opened. The marker's
            # time is the pull request's from before the builder ran, so the task's round after
            # reads what was posted since then, which the builder could not have seen.
            summary = notes / SUMMARY
            text = summary.read_text(encoding="utf-8") if summary.exists() else f"Build #{issue_no}: {title}\n"
            gh.post(args.pr, True, f"{who} built #{issue_no} and pushed `{head[:7]}`.\n\n{text.strip()}{unpushed}",
                    through=updated, issue=issue_no)
            link = f"https://github.com/{repo}/pull/{args.pr}"
        else:
            summary = notes / SUMMARY
            text = summary.read_text(encoding="utf-8") if summary.exists() else f"Build #{issue_no}: {title}\n"
            head_line, _, body = text.strip().partition("\n")
            body = mask(f"{body.strip()}{unpushed}\n\nCloses #{issue_no}\n\n{MARK}\n{who}, through the builder "
                        "launcher. The lead reviews it.\n\n🤖 Generated with [Claude Code](https://claude.com/claude-code)\n")
            try:
                link = gh.gh("pr", "create", "--repo", repo, "--head", branch, "--base", main_branch,
                             "--title", mask(head_line.strip("# ").strip())[:120], "--body-file", "-", input=body).strip()
            except SystemExit as refused:
                why = (f"pushed `{branch}` at `{head[:7]}`, but GitHub refused to open the pull request. Open it with"
                       f" `gh pr create --repo {repo} --head {branch} --base {main_branch}`")
                try:
                    gh.post(issue_no, False, f"{who} {why}.\n\n```\n{mask(str(refused))[-800:]}\n```")
                except SystemExit:
                    pass
                raise SystemExit(f"{why}\n{mask(str(refused))}")
        print(json.dumps({"done": link, "turns": turns, "minutes": minutes, "log": str(log), "head": head}))
        return 0
    finally:
        if slot is not None:
            slot.close()
        cleanup()


if __name__ == "__main__":
    sys.exit(main())
