"""The launcher's main(), end to end: what it pushes, what it posts, and what it leaves behind.

Each test runs main() on a real clone of a local bare repository whose path ends in
github.com/o/r.git, with GitHub, Claude Code, the model key and the builder replaced by
stand-ins. Nothing here reaches GitHub, a model, the registry or ~/.claude-builders.
The review gate's quality pass on PR #70 wrote the first of these (2026-12-14).
"""
from __future__ import annotations

import importlib.util
import json
import os
import pathlib
import shlex
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LAUNCHER = ROOT / "skills" / "mbi-delegate" / "run_builder.py"


def load():
    spec = importlib.util.spec_from_file_location("run_builder_main", LAUNCHER)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


rb = load()
KEY = "0123456789abcdef0123456789abcdef.ABCDEFGHijklmnop"
TITLE = "Add the rules page"
BRANCH = "task/1-add-the-rules-page"


def g(cwd, *args, check=True):
    p = subprocess.run(["git", "-C", str(cwd), "-c", "user.name=t", "-c", "user.email=t@example.invalid",
                        "-c", "commit.gpgsign=false", *map(str, args)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and p.returncode:
        raise RuntimeError(p.stderr)
    return p.stdout


def shell(*args):
    """A command line for the check's shell, on this system."""
    return subprocess.list2cmdline(args) if sys.platform == "win32" else shlex.join(args)


def task(*files, check="exit 0"):
    return ("**Goal**\nWrite it.\n\n**Files**\n" + "".join(f"- `{f}`\n" for f in files)
            + f"\n**Done when**\n- `{check}` passes.\n- Only the files under **Files** changed.\n")


class World:
    def __init__(self, tmp, monkeypatch):
        self.tmp, self.mp = tmp, monkeypatch
        self.origin = tmp / "github.com" / "o" / "r.git"
        self.origin.parent.mkdir(parents=True)
        g(tmp, "init", "-q", "--bare", "-b", "main", self.origin)
        self.clone = tmp / "clone"
        g(tmp, "init", "-q", "-b", "main", self.clone)
        (self.clone / "AGENTS.md").write_text("".join(f"Rule {i}: keep it.\n" for i in range(20)), encoding="utf-8")
        (self.clone / "units.py").write_text("X = 1\n", encoding="utf-8")
        g(self.clone, "add", "-A")
        g(self.clone, "commit", "-q", "-m", "base")
        g(self.clone, "remote", "add", "origin", self.origin.as_posix())
        g(self.clone, "push", "-q", "origin", "main")
        self.posts, self.calls, self.api = [], [], {"repos/o/r": {"default_branch": "main"}}
        self.pr_create_fails = False
        self.set_issue(task("units.py"))
        home = tmp / "home"
        home.mkdir()
        self.home = home
        world = self

        class FakeGitHub:
            def __init__(self, login, repo):
                assert repo == "o/r", repo
                self.repo, self.login, self.env = repo, login, dict(os.environ)

            def get(self, path):
                return world.api[path]

            def get_all(self, path):
                return world.api.get(path, [])

            def gh(self, *args, input=None, check=True):
                world.calls.append((args, input))
                if args[:2] == ("pr", "create"):
                    if world.pr_create_fails:
                        raise SystemExit("failed (1): gh pr create ...\nHTTP 502: Server Error")
                    return "https://github.com/o/r/pull/7\n"
                return ""

            def post(self, number, is_pr, text, through=None, issue=None):
                world.posts.append({"number": number, "is_pr": is_pr, "text": text,
                                    "through": through, "issue": issue})

        real_run = rb.run

        def run(cmd, **kw):
            # The dry run asks gh whether a login is reachable: here none is.
            if str(cmd[0]) == "gh":
                return subprocess.CompletedProcess(cmd, 1, "", "")
            return real_run(cmd, **kw)

        monkeypatch.setattr(rb, "GitHub", FakeGitHub)
        monkeypatch.setattr(rb, "run", run)
        monkeypatch.setattr(rb, "find_claude", lambda: "claude-stub")
        monkeypatch.setattr(rb, "user_env_value", lambda name: KEY)
        monkeypatch.setattr(rb.Path, "home", classmethod(lambda cls: home))

    def set_issue(self, body, author="lead"):
        self.api["repos/o/r/issues/1"] = {"title": TITLE, "body": body, "user": {"login": author}}

    def builder(self, action=lambda wt: None, *, error=None):
        def fake_run_builder(cmd, cwd, env, prompt, log, timeout_s, expect, secret):
            self.prompt, self.cmd, self.env = prompt, cmd, env
            self.timeout_s = timeout_s
            action(pathlib.Path(cwd))
            result = {"type": "result", "num_turns": 3, "is_error": bool(error), "subtype": error or "success"}
            return {"model": "glm-5.4[1m]"}, result, None, 0
        self.mp.setattr(rb, "run_builder", fake_run_builder)

    def launch(self, *extra):
        self.mp.setattr(sys, "argv", ["run_builder.py", "--repo", str(self.clone), "--gh-user", "lead", *extra])
        try:
            return rb.main()
        except SystemExit as e:
            return e

    def open_pr(self):
        """Pull request 7: BRANCH one commit ahead of main, and one line comment from the lead."""
        g(self.clone, "switch", "-q", "-c", BRANCH)
        (self.clone / "units.py").write_text("X = 10\n", encoding="utf-8")
        g(self.clone, "commit", "-q", "-am", "round one")
        g(self.clone, "push", "-q", "origin", BRANCH)
        g(self.clone, "switch", "-q", "main")
        g(self.clone, "branch", "-q", "-D", BRANCH)
        self.api["repos/o/r/pulls/7"] = {"state": "open", "body": "Closes #1", "updated_at": "2026-01-03T00:00:00Z",
                                         "head": {"ref": BRANCH, "repo": {"full_name": "o/r"}}}
        self.api["repos/o/r/pulls/7/comments?per_page=100"] = [
            {"id": 11, "created_at": "2026-01-02T00:00:00Z", "path": "units.py", "line": 1,
             "body": "must fix: 11", "user": {"login": "lead"}}]
        # A second task, by the lead too, and not the one the pull request builds.
        self.api["repos/o/r/issues/2"] = {"title": "Double the unit", "body": task("units.py"), "user": {"login": "lead"}}
        return self.remote(BRANCH)

    def remote(self, branch=BRANCH):
        return g(self.origin, "rev-parse", "--verify", "-q", f"refs/heads/{branch}", check=False).strip()

    @property
    def wt(self):
        return self.clone / ".claude" / "worktrees" / "builder-1"

    def left_behind(self):
        """What a run must not leave: its worktree, a check folder, or its local branch."""
        folders = sorted(p.name for p in (self.clone / ".claude" / "worktrees").iterdir())
        return folders, BRANCH in g(self.clone, "branch", "--format=%(refname:short)").split()


@pytest.fixture
def world(tmp_path, monkeypatch):
    return World(tmp_path, monkeypatch)


def commit(files: dict, *, amend=False):
    def act(wt):
        for name, text in files.items():
            (wt / name).parent.mkdir(parents=True, exist_ok=True)
            (wt / name).write_text(text, encoding="utf-8")
        g(wt, "add", "-A")
        g(wt, "commit", "-q", *(["--amend", "--no-edit"] if amend else ["-m", "change"]))
    return act


def write(files: dict):
    def act(wt):
        for name, text in files.items():
            (wt / name).parent.mkdir(parents=True, exist_ok=True)
            (wt / name).write_text(text, encoding="utf-8")
    return act


# --- a round that must push nothing: the post is unmarked, and nothing is left behind -------------

def unpushed(world, code, expected, words):
    assert code == expected, code
    assert world.remote() == "", "pushed"
    assert len(world.posts) == 1 and world.posts[0]["through"] is None
    assert words in world.posts[0]["text"] and "Nothing was pushed" in world.posts[0]["text"]
    assert world.left_behind() == ([], False)


def test_exit_3_questions_are_posted_and_nothing_is_pushed(world):
    world.builder(write({".builder/questions.md": "Which unit is the default?"}))
    unpushed(world, world.launch("--issue", "1"), 3, "Which unit is the default?")


def test_exit_4_a_file_outside_the_task_is_not_pushed(world):
    world.builder(commit({"units.py": "X = 2\n", "other.py": "Y = 1\n"}))
    unpushed(world, world.launch("--issue", "1"), 4, "`other.py`")


def test_exit_4_a_rename_cannot_carry_a_protected_file_away(world):
    """`git mv AGENTS.md docs/rules.md` under a task that lists docs/rules.md: a diff that
    follows renames names only the new path, and AGENTS.md would be deleted on GitHub."""
    world.set_issue(task("docs/rules.md"))

    def act(wt):
        (wt / "docs").mkdir()
        g(wt, "mv", "AGENTS.md", "docs/rules.md")
        with (wt / "docs" / "rules.md").open("a", encoding="utf-8") as f:
            f.write("Rule 20: and this one.\n")
        g(wt, "commit", "-q", "-am", "Add the rules page")
    world.builder(act)
    unpushed(world, world.launch("--issue", "1"), 4, "`AGENTS.md`")


def test_exit_5_a_failing_check_is_not_pushed_and_never_saw_the_key(world):
    """The check runs the builder's code, and its output is posted when it fails."""
    show = "import os; print('token:', os.environ.get('ANTHROPIC_AUTH_TOKEN')); raise SystemExit(1)"
    world.set_issue(task("units.py", check=shell(sys.executable, "-c", show)))
    world.builder(commit({"units.py": "X = 2\n"}))
    unpushed(world, world.launch("--issue", "1"), 5, "fails on its commit")
    assert "token: None" in world.posts[0]["text"] and KEY not in world.posts[0]["text"]


def test_neither_the_builder_nor_the_check_sees_the_launcher_s_environment(world, monkeypatch):
    """The launcher runs inside a Claude session, and its environment holds that session's
    tokens. The builder and the check get the short list builder_env() builds, and no more."""
    monkeypatch.setenv("LEAD_SESSION_TOKEN", "the-session-s")
    show = "import os; print('lead:', os.environ.get('LEAD_SESSION_TOKEN')); raise SystemExit(1)"
    world.set_issue(task("units.py", check=shell(sys.executable, "-c", show)))
    world.builder(commit({"units.py": "X = 2\n"}))
    unpushed(world, world.launch("--issue", "1"), 5, "fails on its commit")
    assert "LEAD_SESSION_TOKEN" not in world.env and world.env["CLAUDE_CODE_SUBPROCESS_ENV_SCRUB"] == "1"
    assert "lead: None" in world.posts[0]["text"]


def test_exit_5_a_check_past_its_time_is_stopped_and_not_pushed(world):
    world.set_issue(task("units.py", check=shell(sys.executable, "-c", "import time; time.sleep(60)")))
    world.builder(commit({"units.py": "X = 2\n"}))
    unpushed(world, world.launch("--issue", "1", "--check-timeout-min", "0"), 5, "ran past 0 minutes")


def test_exit_6_a_run_that_committed_nothing_pushes_nothing(world):
    world.builder()
    unpushed(world, world.launch("--issue", "1"), 6, "ended without a commit")


# The launcher holds a slot while its run goes, and gives it back before it cleans up, on every
# way out (#129).
def free(world):
    """Whether a launcher starting now can take slot 0: so while no run holds it."""
    slots = world.home / ".claude-builders" / "glm" / "slots"
    slot = rb.try_lock(slots / "slot-0.lock")
    if slot is not None:
        slot.close()
    return slot is not None


def freed_by_cleanup(world, monkeypatch):
    """Whether slot 0 is free each time the launcher removes a worktree. The run's own worktree
    is the last. main() runs inside this process, so a slot it never closed looks free once it
    has returned: only at its cleanup is the launcher's own close visible."""
    freed, real = [], rb.remove_worktree

    def remove_worktree(clone, path):
        freed.append(free(world))
        return real(clone, path)
    monkeypatch.setattr(rb, "remove_worktree", remove_worktree)
    return freed


def test_a_build_holds_a_slot_while_it_runs_and_frees_it_after(world, monkeypatch):
    freed = freed_by_cleanup(world, monkeypatch)

    def act(wt):
        assert not free(world), "no slot was held while the builder worked"
        commit({"units.py": "X = 2\n"})(wt)
    world.builder(act)
    assert world.launch("--issue", "1") == 0
    assert freed[-1], "the run kept its slot until its worktree was removed"
    assert free(world), "the run kept its slot after it ended"


def test_a_run_that_fails_frees_its_slot(world, monkeypatch):
    freed = freed_by_cleanup(world, monkeypatch)
    world.builder()
    unpushed(world, world.launch("--issue", "1"), 6, "ended without a commit")
    assert freed == [True] and free(world), "a run that failed kept its slot"


def test_an_error_after_the_slot_is_taken_frees_it(world, monkeypatch):
    freed = freed_by_cleanup(world, monkeypatch)

    def missing():
        raise SystemExit("no Claude Code: not on PATH, and not inside the Claude app")
    monkeypatch.setattr(rb, "find_claude", missing)
    for _ in range(2):
        assert "no Claude Code" in str(world.launch("--issue", "1"))
        assert free(world), "a run that stopped on an error kept its slot"
    assert freed == [True, True]
    assert world.left_behind() == ([], False)


def test_a_review_round_waits_with_rank_0_and_a_build_with_rank_1(world, monkeypatch):
    """A review round goes ahead of a new build in the line: its pull request is waiting on it."""
    ranks, real = [], rb.take_slot

    def take_slot(folder, cap_file, rank, **kw):
        ranks.append(rank)
        return real(folder, cap_file, rank, **kw)
    monkeypatch.setattr(rb, "take_slot", take_slot)
    world.builder()
    assert world.launch("--issue", "1") == 6
    world.open_pr()
    assert world.launch("--pr", "7") == 6
    assert ranks == [1, 0]


def test_main_passes_the_folder_of_the_run_logs_to_take_slot(world, monkeypatch):
    given, real = [], rb.take_slot

    def take_slot(folder, cap_file, rank, **kw):
        given.append(kw)
        return real(folder, cap_file, rank, **kw)
    monkeypatch.setattr(rb, "take_slot", take_slot)
    world.builder()
    assert world.launch("--issue", "1") == 6
    assert [kw.get("runs") for kw in given] == [world.home / ".claude-builders" / "glm" / "runs"]


def test_exit_6_a_run_stopped_at_its_turn_limit_pushes_what_it_committed_nowhere(world):
    world.builder(commit({"units.py": "X = 2\n"}), error="error_max_turns")
    unpushed(world, world.launch("--issue", "1"), 6, "error_max_turns")


# --- a round that pushes ---------------------------------------------------------------------

def test_the_builder_s_default_limits_are_120_turns_and_120_minutes(world):
    """The 60-minute default cut #98's finished build just before its commit (#114): a task
    inside `mbi-handoff`'s size rule must fit the defaults. Read from what the launcher hands
    the builder, not from the parser, so a default that changes fails here."""
    world.builder(commit({"units.py": "X = 2\n"}))
    assert world.launch("--issue", "1") == 0
    assert world.cmd[world.cmd.index("--max-turns") + 1] == "120"
    assert world.timeout_s == 120 * 60


def test_limits_given_on_the_command_line_replace_the_defaults(world):
    world.builder(commit({"units.py": "X = 2\n"}))
    assert world.launch("--issue", "1", "--max-turns", "7", "--timeout-min", "3") == 0
    assert world.cmd[world.cmd.index("--max-turns") + 1] == "7"
    assert world.timeout_s == 3 * 60


def test_exit_0_the_pushed_commit_is_the_one_the_check_ran_on(world):
    """The check records the commit it ran on, then moves the builder's branch on, as a
    process the builder left running could: the push is still the commit that was checked."""
    checked = world.tmp / "checked.txt"
    check = (f'git rev-parse HEAD > "{checked}" && git -C "{world.wt}" -c commit.gpgsign=false'
             ' commit -q --allow-empty -m later')
    world.set_issue(task("units.py", check=check))
    made = []

    def act(wt):
        commit({"units.py": "X = 2\n"})(wt)
        made.append(g(wt, "rev-parse", "HEAD").strip())
        (wt / ".builder").mkdir()
        (wt / ".builder" / "summary.md").write_text(f"Add the rules page\nIt leaked {KEY}.\n", encoding="utf-8")
    world.builder(act)
    assert world.launch("--issue", "1") == 0
    assert world.remote() == made[0] == checked.read_text(encoding="utf-8").strip()
    (args, body), = [c for c in world.calls if c[0][:2] == ("pr", "create")]
    assert "Closes #1" in body and rb.MARK in body and KEY not in body
    assert world.posts == [] and world.left_behind() == ([], False)
    # The builder's Claude Code read these: no attribution, and the task's check allowed.
    settings = json.loads(own_settings(world).read_text(encoding="utf-8"))
    assert settings["attribution"] is False and f"Bash({check}:*)" in settings["permissions"]["allow"]


def own_settings(world):
    """The settings file this run handed the builder."""
    return pathlib.Path(world.cmd[world.cmd.index("--settings") + 1])


def test_each_run_has_its_own_check_rule(world):
    """Two runs on two issues at once wrote one settings file, and each builder could find
    the other's check there (the architecture re-run, 2026-12-14)."""
    first, second = "exit 0", shell(sys.executable, "-c", "pass")
    world.set_issue(task("units.py", check=first))
    world.builder(commit({"units.py": "X = 2\n"}))
    assert world.launch("--issue", "1") == 0
    one = own_settings(world)
    world.api["repos/o/r/issues/2"] = {"title": TITLE, "body": task("units.py", check=second),
                                       "user": {"login": "lead"}}
    assert world.launch("--issue", "2") == 0
    two = own_settings(world)
    allowed = [json.loads(p.read_text(encoding="utf-8"))["permissions"]["allow"] for p in (one, two)]
    assert one != two and f"Bash({first}:*)" in allowed[0] and f"Bash({second}:*)" in allowed[1]
    assert f"Bash({second}:*)" not in allowed[0] and f"Bash({first}:*)" not in allowed[1]
    shared = json.loads((world.tmp / "home" / ".claude-builders" / "glm" / "settings.json").read_text(encoding="utf-8"))
    assert shared == json.loads(json.dumps(rb.SETTINGS)), "the shared file holds no run's check"


def test_a_key_of_the_wrong_shape_is_refused_before_the_builder_runs(world, monkeypatch):
    monkeypatch.setattr(rb, "user_env_value", lambda name: "sk-not-a-glm-key")
    world.builder(commit({"units.py": "X = 2\n"}))
    assert "not the right shape" in str(world.launch("--issue", "1"))
    assert world.remote() == "" and world.left_behind() == ([], False)


def test_files_with_a_space_or_an_arabic_name_can_be_built(world):
    names = ["docs/my notes.md", "docs/" + "".join(map(chr, (0x639, 0x631, 0x628, 0x64A))) + ".md"]
    world.set_issue(task(*names))
    world.builder(commit({n: "text\n" for n in names}))
    assert world.launch("--issue", "1") == 0, world.posts


def test_a_pr_round_that_pushed_marks_its_post_with_what_it_read_through(world):
    before = world.open_pr()

    def act(wt):
        commit({"units.py": "X = 11\n"})(wt)
        (wt / ".builder").mkdir()
        (wt / ".builder" / "replies.md").write_text("## 11\nFixed.\n", encoding="utf-8")
    world.builder(act)
    assert world.launch("--pr", "7") == 0
    assert world.remote() != before
    assert g(world.origin, "merge-base", "--is-ancestor", before, BRANCH, check=False) == ""
    (post,) = world.posts
    assert (post["number"], post["is_pr"], post["through"], post["issue"]) == (7, True, "2026-01-02T00:00:00Z", 1)
    assert "## comment 11 (units.py:1)\nmust fix: 11" in world.prompt and "## 11\nFixed." in post["text"]
    assert world.left_behind() == ([], False)


def test_a_pr_round_that_failed_leaves_its_post_unmarked(world):
    before = world.open_pr()
    world.builder()
    assert world.launch("--pr", "7") == 6
    assert world.remote() == before
    assert [p["through"] for p in world.posts] == [None]


def test_a_rewritten_history_is_not_pushed(world):
    """`git commit --amend` is a git commit, which the builder may run. Pushed, it would
    rewrite the pull request's branch, and GitHub refuses that after the whole round."""
    before = world.open_pr()
    world.builder(commit({"units.py": "X = 11\n"}, amend=True))
    assert world.launch("--pr", "7") == 4
    assert world.remote() == before
    assert "rewrote commits" in world.posts[0]["text"] and world.posts[0]["through"] is None
    assert world.left_behind() == ([], False)


def test_a_refused_push_is_told_on_the_pull_request(world):
    """Someone pushes to the branch while the builder works."""
    world.open_pr()

    def act(wt):
        commit({"units.py": "X = 11\n"})(wt)
        other = world.tmp / "other"
        g(world.tmp, "clone", "-q", "-b", BRANCH, world.origin.as_posix(), other)
        (other / "units.py").write_text("X = 12\n", encoding="utf-8")
        g(other, "commit", "-q", "-am", "the lead's own fix")
        g(other, "push", "-q", "origin", BRANCH)
    world.builder(act)
    code = world.launch("--pr", "7")
    assert isinstance(code, SystemExit) and "refused the push" in str(code)
    (post,) = world.posts
    assert "refused the push" in post["text"] and post["through"] is None
    assert world.left_behind() == ([], False)


def test_a_refused_pull_request_says_how_to_open_it_then_and_on_the_next_run(world):
    world.builder(commit({"units.py": "X = 2\n"}))
    world.pr_create_fails = True
    first = world.launch("--issue", "1")
    assert isinstance(first, SystemExit) and "gh pr create" in str(first)
    assert world.remote() != ""
    (post,) = world.posts
    assert (post["number"], post["is_pr"]) == (1, False) and "gh pr create" in post["text"]
    second = world.launch("--issue", "1")
    assert "no open pull request" in str(second) and "gh pr create" in str(second)


# --- a task built on an open pull request's branch -------------------------------------------

def started(out):
    """What main() prints at the start of a run: the first of the two JSON documents on stdout."""
    return json.JSONDecoder().raw_decode(out)[0]


def build_two(wt):
    """The builder's work on the second task: a commit, and its summary."""
    commit({"units.py": "X = 12\n"})(wt)
    (wt / ".builder").mkdir()
    (wt / ".builder" / "summary.md").write_text("Double the unit\nunits.py: X is 12.\n", encoding="utf-8")


def test_a_task_built_on_an_open_pull_request_s_branch_reads_the_task_only(world, capsys):
    """--issue 2 --pr 7: issue 2 is not the pull request's own, and no round on it has posted
    there. The builder gets the task, and none of the review on the pull request."""
    before = world.open_pr()
    made = []

    def act(wt):
        build_two(wt)
        made.append(g(wt, "rev-parse", "HEAD").strip())
    world.builder(act)
    assert world.launch("--issue", "2", "--pr", "7") == 0
    assert started(capsys.readouterr().out)["mode"] == "build"
    assert "Build issue #2 of o/r: Double the unit" in world.prompt
    assert "<review>" not in world.prompt and "must fix: 11" not in world.prompt
    assert world.remote() == made[0]
    assert g(world.origin, "merge-base", "--is-ancestor", before, BRANCH, check=False) == ""
    assert not [c for c in world.calls if c[0][:2] == ("pr", "create")]
    (post,) = world.posts
    assert (post["number"], post["is_pr"], post["through"], post["issue"]) == (7, True, "2026-01-03T00:00:00Z", 2)
    assert post["text"].startswith("**Builder: GLM**") and "built #2" in post["text"]
    assert "Double the unit\nunits.py: X is 12." in post["text"]
    assert world.left_behind() == ([], False)


def test_the_same_command_again_is_that_task_s_review_round(world):
    """The build posted on the pull request that it built #2, and the lead commented since. The
    same command now answers that comment: one from before the build is not this round's review."""
    world.open_pr()
    world.api["repos/o/r/issues/7/comments?per_page=100"] = [
        {"id": 21, "created_at": "2026-01-03T00:00:05Z", "user": {"login": "lead"},
         "body": rb.ANSWERED_THROUGH.format("2026-01-03T00:00:00Z", 2) + "\n**Builder: GLM** built #2."},
        {"id": 12, "created_at": "2026-01-04T00:00:00Z", "user": {"login": "lead"}, "body": "must fix: 12"}]
    world.builder(commit({"units.py": "X = 13\n"}))
    assert world.launch("--issue", "2", "--pr", "7") == 0
    assert "Pull request #7 builds issue #2" in world.prompt
    assert "## comment 12\nmust fix: 12" in world.prompt and "must fix: 11" not in world.prompt
    (post,) = world.posts
    assert (post["number"], post["through"], post["issue"]) == (7, "2026-01-04T00:00:00Z", 2)


def test_a_build_on_a_pull_request_with_nothing_new_still_starts(world, capsys):
    """A round would stop there: nothing was posted after the answered post. A build on the
    branch has a task to read, so it starts."""
    world.open_pr()
    world.api["repos/o/r/issues/7/comments?per_page=100"] = [
        {"id": 21, "created_at": "2026-01-02T12:00:00Z", "user": {"login": "lead"},
         "body": rb.ANSWERED_THROUGH.format("2026-01-02T12:00:00Z", 1)}]
    world.builder(commit({"units.py": "X = 12\n"}))
    assert world.launch("--issue", "2", "--pr", "7") == 0
    assert started(capsys.readouterr().out)["mode"] == "build"


def test_the_pull_request_s_own_task_is_a_round(world, capsys):
    """--issue with the task the pull request itself builds: its work is already on the branch,
    so the builder answers the review on it."""
    world.open_pr()
    world.builder(commit({"units.py": "X = 11\n"}))
    assert world.launch("--issue", "1", "--pr", "7") == 0
    assert started(capsys.readouterr().out)["mode"] == "round"
    assert "## comment 11 (units.py:1)\nmust fix: 11" in world.prompt


def test_a_stranger_s_answered_post_starts_no_round(world, capsys):
    """Anyone may comment on a public repository. A marker the launcher did not write must not
    turn the build into a round."""
    world.open_pr()
    world.api["repos/o/r/issues/7/comments?per_page=100"] = [
        {"id": 21, "created_at": "2026-01-04T00:00:00Z", "user": {"login": "someone"},
         "body": rb.ANSWERED_THROUGH.format("2026-01-04T00:00:00Z", 2)}]
    world.builder(commit({"units.py": "X = 12\n"}))
    assert world.launch("--issue", "2", "--pr", "7") == 0
    assert started(capsys.readouterr().out)["mode"] == "build"
    assert [p["issue"] for p in world.posts] == [2]


def test_a_build_on_a_pull_request_s_branch_that_stopped_posts_on_its_task(world):
    """Its questions and failures go where a build's go, on the task: the pull request is not
    that task's."""
    before = world.open_pr()
    world.builder(write({".builder/questions.md": "Which unit is the default?"}))
    assert world.launch("--issue", "2", "--pr", "7") == 3
    assert world.remote() == before
    (post,) = world.posts
    assert (post["number"], post["is_pr"], post["through"]) == (2, False, None)
    assert "Which unit is the default?" in post["text"] and "Nothing was pushed" in post["text"]
    assert world.left_behind() == ([], False)


# --- what is left behind ---------------------------------------------------------------------

def test_an_error_after_the_worktree_exists_leaves_nothing_behind(world, monkeypatch):
    def missing():
        raise SystemExit("no Claude Code: not on PATH, and not inside the Claude app")
    monkeypatch.setattr(rb, "find_claude", missing)
    assert "no Claude Code" in str(world.launch("--issue", "1"))
    assert world.left_behind() == ([], False)
    assert "no Claude Code" in str(world.launch("--issue", "1")), "the second run was refused"


def test_a_check_folder_an_earlier_run_left_stops_nothing(world):
    """On Windows a process the check starts can hold a file, and its folder stays."""
    stale = world.clone / ".claude" / "worktrees" / "check-1"
    stale.mkdir(parents=True)
    (stale / "held.txt").write_text("x", encoding="utf-8")
    world.builder(commit({"units.py": "X = 2\n"}))
    assert world.launch("--issue", "1") == 0
    assert world.left_behind() == (["check-1"], False)


def test_a_folder_that_will_not_go_is_reported(world, monkeypatch, capsys):
    monkeypatch.setattr(rb.shutil, "rmtree", lambda *a, **k: None)
    real_git = rb.git

    def git(repo, *args, **kw):
        if args[:2] == ("worktree", "remove"):
            return subprocess.CompletedProcess(args, 1, "", "Permission denied")
        return real_git(repo, *args, **kw)
    monkeypatch.setattr(rb, "git", git)
    world.builder(commit({"units.py": "X = 2\n"}))
    assert world.launch("--issue", "1") == 0
    err = capsys.readouterr().err
    assert "Left behind:" in err and "check-1-" in err and "builder-1" in err


# --- what is refused before anything runs ----------------------------------------------------

def test_a_task_opened_by_someone_else_is_refused(world):
    world.set_issue(task("units.py"), author="someone")
    world.builder(commit({"units.py": "X = 2\n"}))
    assert "opened by someone" in str(world.launch("--issue", "1"))
    assert world.remote() == "" and not world.posts


def test_the_check_is_decided_by_the_task(world):
    world.builder(commit({"units.py": "X = 2\n"}))
    assert "one check decides" in str(world.launch("--issue", "1", "--test", "exit 1"))
    world.set_issue("**Files**\n- `units.py`\n\n**Done when**\n- It works.\n")
    assert "names no check" in str(world.launch("--issue", "1"))
    assert world.launch("--issue", "1", "--test", "exit 0") == 0


def test_a_pull_request_that_names_no_issue_says_how_a_task_is_built_on_its_branch(world):
    world.open_pr()
    world.api["repos/o/r/pulls/7"].update(body="What changed.",
                                          head={"ref": "feature/units", "repo": {"full_name": "o/r"}})
    refused = str(world.launch("--pr", "7"))
    assert "names no issue it builds: to build a task on its branch, pass --issue with that task" in refused
    assert not world.posts


def test_a_dry_run_exits_0_only_when_every_check_passed(world, monkeypatch):
    world.builder()
    assert world.launch("--issue", "1", "--dry-run") == 0
    monkeypatch.setattr(rb, "run_builder", lambda *a, **k: ({}, {}, "isolation check failed: MCP servers loaded", 7))
    assert world.launch("--issue", "1", "--dry-run") == 7
    assert world.remote() == "" and not world.posts and world.left_behind() == ([], False)


def test_the_dry_run_waits_out_claude_code_s_retries(world, monkeypatch):
    limits = []

    def probe(cmd, cwd, env, prompt, log, timeout_s, expect, secret):
        limits.append(timeout_s)
        return {}, {"result": "OK"}, None, 0
    monkeypatch.setattr(rb, "run_builder", probe)
    assert world.launch("--issue", "1", "--dry-run") == 0
    assert limits == [rb.PROBE_TIMEOUT_S] and rb.PROBE_TIMEOUT_S >= 240
