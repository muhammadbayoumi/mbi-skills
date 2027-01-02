"""When a builder stops with questions, what it has done so far is saved on GitHub instead
of deleted, with what it waits on and what is not done. Part of #222.
"""
from __future__ import annotations

import json
import sys

import pytest

from test_run_builder_main import BRANCH, World, commit, g, rb, shell, task, world, write

Q = "Which unit is the default?"


def ask(action=lambda wt: None):
    def act(wt):
        action(wt)
        write({".builder/questions.md": Q})(wt)
    return act


def pr_creates(world: World):
    return [c for c in world.calls if c[0][:2] == ("pr", "create")]


def test_committed_work_opens_a_draft_pr_and_posts_the_questions(world, capsys):
    made = []

    def act(wt):
        commit({"units.py": "X = 2\n"})(wt)
        made.append(g(wt, "rev-parse", "HEAD").strip())
    world.builder(ask(act))
    assert world.launch("--issue", "1") == 3
    assert world.remote() == made[0]
    (args, body), = pr_creates(world)
    assert "--draft" in args
    for part in ("Waits on o/r#1: ", "**Not done yet**", "passes on", "Closes #1"):
        assert part in body
    assert Q not in body and str(world.wt) not in body and world.wt.as_posix() not in body
    (post,) = world.posts
    assert (post["number"], post["is_pr"], post["through"]) == (7, True, None)
    assert Q in post["text"] and str(world.wt) not in post["text"] and world.wt.as_posix() not in post["text"]
    assert world.left_behind() == ([], False)
    last = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert last["questions"] == "https://github.com/o/r/pull/7" and last["pushed"] is True


@pytest.mark.parametrize("kind", ["changed", "new", "deleted", "git_rm"])
def test_uncommitted_work_in_scope_is_committed_and_pushed(world, kind):
    if kind == "new":
        world.set_issue(task("new.py"))
        act = write({"new.py": "N = 1\n"})
    elif kind == "changed":
        act = write({"units.py": "X = 2\n"})
    elif kind == "deleted":
        act = lambda wt: (wt / "units.py").unlink()
    else:
        act = lambda wt: g(wt, "rm", "-q", "units.py")
    world.builder(ask(act))
    assert world.launch("--issue", "1") == 3
    assert world.remote() != ""
    files = g(world.origin, "ls-tree", "--name-only", BRANCH).splitlines()
    if kind == "new":
        assert "new.py" in files and g(world.origin, "show", f"{BRANCH}:new.py").strip() == "N = 1"
    elif kind == "changed":
        assert g(world.origin, "show", f"{BRANCH}:units.py").strip() == "X = 2"
    else:
        assert "units.py" not in files
    assert g(world.origin, "log", "-1", "--format=%an", BRANCH).strip() == "GLM builder"
    assert world.left_behind() == ([], False)


def test_what_saves_the_work_never_holds_the_model_key(world, monkeypatch):
    """git runs what the clone's own config names, such as a filter, and the builder's code can
    write there: so the commands that commit its files get the environment without the key."""
    envs, real = [], rb.git

    def git(repo, *args, env=None, **kw):
        if env is not None and {"reset", "add", "commit"} & set(args):
            envs.append(env)
        return real(repo, *args, env=env, **kw)
    monkeypatch.setattr(rb, "git", git)
    world.builder(ask(write({"units.py": "X = 2\n"})))
    assert world.launch("--issue", "1") == 3
    assert len(envs) == 3 and not [e for e in envs if rb.user_env_value("ZAI_API_KEY") in e.values()]


def test_staged_unlisted_file_is_left_out_and_named(world):
    def act(wt):
        write({"units.py": "X = 2\n", "other.py": "Y = 1\n"})(wt)
        g(wt, "add", "other.py")
    world.builder(ask(act))
    assert world.launch("--issue", "1") == 3
    files = g(world.origin, "ls-tree", "--name-only", BRANCH).splitlines()
    assert "units.py" in files and "other.py" not in files
    assert g(world.origin, "show", f"{BRANCH}:units.py").strip() == "X = 2"
    (_, body), = pr_creates(world)
    assert "Left out" in body and "`other.py`" in body.split("Left out", 1)[1]


def test_protected_file_is_left_out_even_when_listed(world):
    world.set_issue(task("units.py", "AGENTS.md"))

    def act(wt):
        write({"units.py": "X = 2\n", "AGENTS.md": "changed\n"})(wt)
        g(wt, "add", "AGENTS.md")
    world.builder(ask(act))
    assert world.launch("--issue", "1") == 3
    assert g(world.origin, "show", f"{BRANCH}:units.py").strip() == "X = 2"
    assert g(world.origin, "show", f"{BRANCH}:AGENTS.md").strip() != "changed"
    (_, body), = pr_creates(world)
    assert "Left out" in body and "`AGENTS.md`" in body.split("Left out", 1)[1]


def test_only_unlisted_file_is_not_pushed_and_keeps_the_worktree(world, capsys):
    world.builder(ask(write({"other.py": "Y = 1\n"})))
    assert world.launch("--issue", "1") == 3
    assert world.remote() == ""
    assert world.wt.exists() and world.left_behind() == (["builder-1"], True)
    (post,) = world.posts
    assert (post["number"], post["is_pr"], post["through"]) == (1, False, None)
    assert "Nothing was pushed, because" in post["text"] and "`other.py`" in post["text"]
    assert Q in post["text"] and str(world.wt) not in post["text"] and world.wt.as_posix() not in post["text"]
    assert ".claude/worktrees/builder-1" in post["text"]
    out = capsys.readouterr()
    assert "Kept:" in out.err
    last = json.loads(out.out.strip().splitlines()[-1])
    assert last["questions"] is None and last["pushed"] is False


def test_committed_unlisted_file_is_not_pushed_and_keeps_the_worktree(world):
    world.builder(ask(commit({"other.py": "Y = 1\n"})))
    assert world.launch("--issue", "1") == 3
    assert world.remote() == ""
    assert world.wt.exists() and world.left_behind() == (["builder-1"], True)
    (post,) = world.posts
    assert (post["number"], post["is_pr"], post["through"]) == (1, False, None)
    assert "Nothing was pushed, because" in post["text"] and "`other.py`" in post["text"]
    assert Q in post["text"] and str(world.wt) not in post["text"] and world.wt.as_posix() not in post["text"]


def test_review_round_that_amended_is_not_pushed_and_keeps_the_worktree(world, capsys):
    before = world.open_pr()
    world.builder(ask(commit({"units.py": "X = 11\n"}, amend=True)))
    assert world.launch("--pr", "7") == 3
    assert world.remote() == before
    assert world.wt.exists() and world.left_behind() == (["builder-1"], True)
    (post,) = world.posts
    assert (post["number"], post["is_pr"], post["through"]) == (7, True, None)
    assert "rewrote commits" in post["text"] and "Nothing was pushed, because" in post["text"]
    last = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert last["questions"] == "https://github.com/o/r/pull/7" and last["pushed"] is False
    assert Q in post["text"] and str(world.wt) not in post["text"] and world.wt.as_posix() not in post["text"]


def test_failing_check_is_still_pushed_with_questions(world):
    world.set_issue(task("units.py", check=shell(sys.executable, "-c", "raise SystemExit(1)")))
    world.builder(ask(commit({"units.py": "X = 2\n"})))
    assert world.launch("--issue", "1") == 3
    assert world.remote() != ""
    (_, body), = pr_creates(world)
    assert "fails on" in body
    assert world.left_behind() == ([], False)


def test_check_past_its_time_is_still_pushed_with_questions(world):
    world.set_issue(task("units.py", check=shell(sys.executable, "-c", "import time; time.sleep(60)")))
    world.builder(ask(commit({"units.py": "X = 2\n"})))
    assert world.launch("--issue", "1", "--check-timeout-min", "0") == 3
    assert world.remote() != ""
    (_, body), = pr_creates(world)
    assert "ran past 0 minutes on" in body
    assert world.left_behind() == ([], False)


def test_refused_push_keeps_the_worktree_and_posts_the_reason(world):
    world.open_pr()
    pushed_by_other = []

    def act(wt):
        commit({"units.py": "X = 11\n"})(wt)
        other = world.tmp / "other"
        g(world.tmp, "clone", "-q", "-b", BRANCH, world.origin.as_posix(), other)
        (other / "units.py").write_text("X = 12\n", encoding="utf-8")
        g(other, "commit", "-q", "-am", "the lead's own fix")
        g(other, "push", "-q", "origin", BRANCH)
        pushed_by_other.append(g(other, "rev-parse", "HEAD").strip())
    world.builder(ask(act))
    assert world.launch("--pr", "7") == 3
    assert world.remote() == pushed_by_other[0]
    assert world.wt.exists() and world.left_behind() == (["builder-1"], True)
    (post,) = world.posts
    assert (post["number"], post["is_pr"], post["through"]) == (7, True, None)
    assert "GitHub refused the push" in post["text"] and "```" in post["text"]
    assert Q in post["text"] and str(world.wt) not in post["text"] and world.wt.as_posix() not in post["text"]


def test_refused_draft_pr_create_posts_on_the_issue(world, capsys):
    world.pr_create_fails = True
    world.builder(ask(commit({"units.py": "X = 2\n"})))
    assert world.launch("--issue", "1") == 3
    assert world.remote() != ""
    (post,) = world.posts
    assert (post["number"], post["is_pr"], post["through"]) == (1, False, None)
    assert Q in post["text"] and "gh pr create --draft" in post["text"] and "**Not done yet**" in post["text"]
    assert world.left_behind() == ([], False)
    last = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert last["questions"] is None and last["pushed"] is True


def test_review_round_with_work_pushes_and_posts_on_the_pr(world, capsys):
    before = world.open_pr()
    world.builder(ask(commit({"units.py": "X = 11\n"})))
    assert world.launch("--pr", "7") == 3
    assert world.remote() != before
    assert g(world.origin, "merge-base", before, BRANCH).strip() == before, "the branch was rewritten"
    assert pr_creates(world) == []
    (post,) = world.posts
    assert (post["number"], post["is_pr"], post["through"]) == (7, True, None)
    assert Q in post["text"] and "It is not finished." in post["text"] and "**Not done yet**" in post["text"]
    assert world.left_behind() == ([], False)
    last = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert last["questions"] == "https://github.com/o/r/pull/7" and last["pushed"] is True


def test_the_round_after_questions_reads_the_review_the_question_and_the_answer(world):
    world.open_pr()
    world.api["repos/o/r/issues/7/comments?per_page=100"] = [
        {"id": 21, "created_at": "2026-01-03T00:00:00Z", "user": {"login": "lead"},
         "body": f"{rb.MARK}\n**Builder: GLM** stopped with questions.\n\n{Q}"},
        {"id": 22, "created_at": "2026-01-04T00:00:00Z", "user": {"login": "lead"},
         "body": "Use meters as the default."}]
    world.builder(commit({"units.py": "X = 11\n"}))
    assert world.launch("--pr", "7") == 0
    for part in ("must fix: 11", Q, "Use meters as the default."):
        assert part in world.prompt


def test_task_built_on_a_pr_branch_with_work_posts_on_both(world, capsys):
    before = world.open_pr()
    world.builder(ask(commit({"units.py": "X = 12\n"})))
    assert world.launch("--issue", "2", "--pr", "7") == 3
    assert world.remote() != before
    assert g(world.origin, "merge-base", before, BRANCH).strip() == before, "the branch was rewritten"
    assert pr_creates(world) == []
    issue_post, pr_post = world.posts
    assert (issue_post["number"], issue_post["is_pr"], issue_post["through"]) == (2, False, None)
    assert Q in issue_post["text"] and "**Not done yet**" in issue_post["text"] and "Waits on o/r#2: " in issue_post["text"]
    assert (pr_post["number"], pr_post["is_pr"], pr_post["through"]) == (7, True, None)
    assert "not ready to merge" in pr_post["text"] and "built #2" in pr_post["text"] and "#2" in pr_post["text"]
    assert world.left_behind() == ([], False)
    last = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert last["questions"] == "https://github.com/o/r/pull/7" and last["pushed"] is True


def test_error_while_saving_keeps_the_worktree(world, monkeypatch, capsys):
    def boom(*a, **k):
        raise SystemExit("git failed")
    monkeypatch.setattr(rb, "commit_left", boom)
    world.builder(ask(write({"units.py": "X = 2\n"})))
    got = world.launch("--issue", "1")
    assert isinstance(got, SystemExit) and "git failed" in str(got)
    assert world.wt.exists() and world.left_behind() == (["builder-1"], True)
    assert "Kept:" in capsys.readouterr().err


def test_error_while_posting_after_push_keeps_the_worktree(world, monkeypatch, capsys):
    world.builder(ask(commit({"units.py": "X = 2\n"})))
    real_github = rb.GitHub

    class FailingPostGitHub(real_github):
        def post(self, *a, **k):
            raise SystemExit("HTTP 500")
    monkeypatch.setattr(rb, "GitHub", FailingPostGitHub)
    got = world.launch("--issue", "1")
    assert isinstance(got, SystemExit) and "HTTP 500" in str(got)
    assert world.remote() != ""
    assert world.wt.exists() and world.left_behind() == (["builder-1"], True)
    assert "Kept:" in capsys.readouterr().err


def test_the_prompt_says_work_is_saved_and_earlier_answers_are_followed():
    build = rb.prompt_for("o/r", 1, "Title", task("units.py"), None, None)
    round_ = rb.prompt_for("o/r", 1, "Title", task("units.py"), 7, [])
    assert "The launcher saves what you have done so far." in build
    assert "follow the answers, and finish the task" in round_
    assert "pushed nothing" not in build and "pushed nothing" not in round_
