"""The script mbi-record ships for keeping artifact pages on a docs branch (#41).

WHY IT IS TESTED. Made by hand, the same commit once pushed a file emptied by a command
that had failed, and it could as easily have landed on a session's own branch. Each test
builds a bare remote in a temporary folder with two clones of it: `caller`, a session's
repository in the middle of its own work, and `other`, a second session pushing to the
same branch. Git runs on a configuration of its own, so nothing set on this machine (a
signing key, a hooks path, an identity) decides what passes.
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "mbi-record" / "commit_to_branch.py"
BRANCH = "docs/pages"
DEST = "docs/area/pages/2026-12-09-page"


def git(repo, *args, data=None):
    result = subprocess.run(["git", "-C", str(repo), *args], input=data, capture_output=True)
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    return result.stdout.decode().strip()


def head(repo, branch=BRANCH):
    """The branch's commit in `repo`, or None when it has no such branch."""
    result = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", "--quiet",
                             f"refs/heads/{branch}"], capture_output=True, text=True)
    return result.stdout.strip() or None


def blob(repo, rev, path):
    return subprocess.run(["git", "-C", str(repo), "cat-file", "blob", f"{rev}:{path}"],
                          capture_output=True, check=True).stdout


def tree(repo, rev):
    return git(repo, "ls-tree", "-r", "--name-only", rev).splitlines()


@pytest.fixture
def world(tmp_path, monkeypatch):
    config = tmp_path / "gitconfig"
    config.write_text("[user]\n\tname = test\n\temail = test@invalid\n"
                      "[init]\n\tdefaultBranch = main\n", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(config))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    for name in ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE"):
        monkeypatch.delenv(name, raising=False)

    remote = tmp_path / "remote.git"
    git(tmp_path, "init", "--quiet", "--bare", str(remote))
    other = tmp_path / "other"
    git(tmp_path, "clone", "--quiet", str(remote), str(other))
    (other / "README.md").write_bytes(b"base\n")
    # As in most repositories, this one has git convert line endings on the way in. A page
    # is evidence and goes in byte for byte, so its CRLF must come through untouched.
    (other / ".gitattributes").write_bytes(b"* text=auto\n")
    git(other, "add", "README.md", ".gitattributes")
    git(other, "commit", "--quiet", "-m", "base")
    git(other, "push", "--quiet", "origin", "main")

    # A session's repository mid-work: on a code branch, with a change staged, another
    # change on top of it unstaged, and a file git does not track.
    caller = tmp_path / "caller"
    git(tmp_path, "clone", "--quiet", str(remote), str(caller))
    git(caller, "switch", "--quiet", "-c", "code")
    (caller / "README.md").write_bytes(b"base\nstaged\n")
    git(caller, "add", "README.md")
    (caller / "README.md").write_bytes(b"base\nstaged\nunstaged\n")
    (caller / "notes.txt").write_bytes(b"untracked\n")

    page = tmp_path / "page"
    page.mkdir()
    (page / "index.html").write_bytes(b"<!DOCTYPE html>\r\n<p>page</p>\r\n")
    (page / "build.py").write_bytes(b"print('page')\n")
    (page / "shot.png").write_bytes(bytes(range(256)) * 8)
    return SimpleNamespace(tmp=tmp_path, remote=remote, other=other, caller=caller,
                           page=page)


def commit(world, *files, dest=DEST, more=(), branch=BRANCH, env=None):
    """The script as a session runs it, from outside the repository."""
    return subprocess.run(
        [sys.executable, str(SCRIPT), "--repo", str(world.caller), "--branch", branch,
         "--dest", dest, "--message", "pages: a test page", *more, *map(str, files)],
        cwd=world.tmp, capture_output=True, encoding="utf-8", errors="replace", env=env)


def printed(result):
    """The commit and the URL paths a run that succeeded prints."""
    assert result.returncode == 0, result.stderr
    lines = result.stdout.splitlines()
    sha = next(line.split()[1] for line in lines if line.startswith("commit "))
    return sha, [line.split()[1] for line in lines if line.startswith("file ")]


def test_a_new_branch_is_created_from_the_base(world):
    sha, files = printed(commit(world, world.page / "index.html", world.page / "build.py"))
    assert head(world.remote) == sha
    assert git(world.remote, "rev-parse", f"{sha}^") == head(world.remote, "main")
    assert tree(world.remote, sha) == [
        ".gitattributes", "README.md", f"{DEST}/build.py", f"{DEST}/index.html"]
    for name in ("index.html", "build.py"):
        assert blob(world.remote, sha, f"{DEST}/{name}") == (world.page / name).read_bytes()
    assert files == [f"blob/{sha}/{DEST}/index.html", f"blob/{sha}/{DEST}/build.py"]


def test_a_second_run_adds_to_that_branch(world):
    first, _ = printed(commit(world, world.page / "index.html"))
    later = "docs/area/pages/2026-12-10-page"
    second, _ = printed(commit(world, world.page / "shot.png", dest=later))
    assert head(world.remote) == second
    assert git(world.remote, "rev-parse", f"{second}^") == first
    assert tree(world.remote, second) == [
        ".gitattributes", "README.md", f"{DEST}/index.html", f"{later}/shot.png"]
    assert blob(world.remote, second, f"{later}/shot.png") == (
        world.page / "shot.png").read_bytes()


def test_an_empty_file_is_refused_before_anything_is_written(world):
    (world.page / "empty.png").write_bytes(b"")
    refs = git(world.caller, "for-each-ref")
    objects = git(world.caller, "count-objects", "-v")
    result = commit(world, world.page / "index.html", world.page / "empty.png")
    assert result.returncode != 0 and "empty" in result.stderr
    assert head(world.remote) is None
    # Not even the blob of the file that was fine, and no fetch either.
    page = git(world.caller, "hash-object", "--stdin",
               data=(world.page / "index.html").read_bytes())
    assert subprocess.run(["git", "-C", str(world.caller), "cat-file", "-e", page],
                          capture_output=True).returncode != 0
    assert git(world.caller, "for-each-ref") == refs
    assert git(world.caller, "count-objects", "-v") == objects


def load_script(monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)  # no __pycache__ beside the skill
    spec = importlib.util.spec_from_file_location("commit_to_branch", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("exists", [True, False],
                         ids=["the branch exists", "the branch is new"])
def test_a_lease_conflict_is_refused(world, monkeypatch, exists):
    """Another session pushes to the branch after this run has read its head, and before
    this run pushes. Its commit stands, and this run stops."""
    if exists:
        printed(commit(world, world.page / "index.html"))
    script = load_script(monkeypatch)
    theirs = []
    push = script.push

    def another_session_pushes_first(*args):
        git(world.other, "fetch", "--quiet", "origin")
        start = head(world.remote) or head(world.remote, "main")
        sha = git(world.other, "commit-tree", f"{start}^{{tree}}", "-p", start, "-m", "theirs")
        git(world.other, "push", "--quiet", "origin", f"{sha}:refs/heads/{BRANCH}")
        theirs.append(sha)
        push(*args)

    monkeypatch.setattr(script, "push", another_session_pushes_first)
    with pytest.raises(SystemExit) as refused:
        script.main(["--repo", str(world.caller), "--branch", BRANCH, "--dest", DEST,
                     "--message", "pages: late", str(world.page / "build.py")])
    # In parentheses, git's own words for a lease that failed. The script's hint quotes
    # them on every failed push, and a push with no lease fails here too, as "fetch first".
    assert "(stale info)" in str(refused.value.code)
    assert theirs and head(world.remote) == theirs[0]


@pytest.mark.parametrize("what", ["rewinds", "deletes"])
def test_a_branch_rewound_or_deleted_meanwhile_stands(world, monkeypatch, what):
    """Only the lease refuses this: to a plain push, the page commit is a fast-forward of a
    rewound branch, and makes a deleted one again."""
    printed(commit(world, world.page / "index.html"))
    main = head(world.remote, "main")
    script = load_script(monkeypatch)
    push = script.push

    def another_session_rewrites_the_branch(*args):
        git(world.other, "fetch", "--quiet", "origin")
        if what == "rewinds":
            git(world.other, "push", "--quiet", "--force", "origin",
                f"{main}:refs/heads/{BRANCH}")
        else:
            git(world.other, "push", "--quiet", "origin", f":refs/heads/{BRANCH}")
        push(*args)

    monkeypatch.setattr(script, "push", another_session_rewrites_the_branch)
    with pytest.raises(SystemExit):
        script.main(["--repo", str(world.caller), "--branch", BRANCH, "--dest", DEST,
                     "--message", "pages: late", str(world.page / "build.py")])
    assert head(world.remote) == (main if what == "rewinds" else None)


def test_a_blob_that_does_not_hold_its_file_is_refused(world, monkeypatch):
    """#41 itself: the command that should have fed git the file fed it nothing."""
    script = load_script(monkeypatch)
    real = script.git

    def hash_object_gets_nothing(repo, *args, data=None, index=None):
        if args and args[0] == "hash-object":
            data = b""
        return real(repo, *args, data=data, index=index)

    monkeypatch.setattr(script, "git", hash_object_gets_nothing)
    with pytest.raises(SystemExit) as refused:
        script.main(["--repo", str(world.caller), "--branch", BRANCH, "--dest", DEST,
                     "--message", "pages: emptied", str(world.page / "build.py")])
    assert "Nothing was committed" in str(refused.value.code)
    assert head(world.remote) is None


def test_the_base_itself_is_refused(world):
    """A branch origin has, given as its own base: the page would land on it."""
    git(world.other, "push", "--quiet", "origin", "main:refs/heads/release")
    before = head(world.remote, "release")
    result = commit(world, world.page / "index.html", branch="release",
                    more=["--base", "origin/release"])
    assert result.returncode != 0 and "is the --base itself" in result.stderr, result.stderr
    assert head(world.remote, "release") == before


@pytest.mark.parametrize("name, more, refusal", [
    ("main", [], "is the --base itself"),
    ("main", ["--base", "refs/remotes/origin/main"], "origin's default branch"),
    ("master", [], "origin's default branch"),
], ids=["main", "main, with --base spelled otherwise", "a trunk named master"])
def test_the_trunk_is_refused_whatever_it_is_called(world, name, more, refusal):
    if name != "main":
        git(world.other, "push", "--quiet", "origin", f"main:refs/heads/{name}")
        git(world.remote, "symbolic-ref", "HEAD", f"refs/heads/{name}")
    before = head(world.remote, name)
    result = commit(world, world.page / "index.html", branch=name, more=more)
    assert result.returncode != 0 and refusal in result.stderr, result.stdout + result.stderr
    assert head(world.remote, name) == before


def test_a_base_holding_unpushed_work_is_refused(world):
    """`--base HEAD` from a session with commits it has not pushed: they stay unpublished."""
    unpushed = git(world.caller, "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "wip")
    git(world.caller, "update-ref", "refs/heads/code", unpushed)
    result = commit(world, world.page / "index.html", more=["--base", "HEAD"])
    assert result.returncode != 0 and "does not have" in result.stderr, \
        result.stdout + result.stderr
    assert head(world.remote) is None
    assert subprocess.run(["git", "-C", str(world.remote), "cat-file", "-e", unpushed],
                          capture_output=True).returncode != 0


def test_an_inherited_git_dir_does_not_redirect_the_script(world):
    """A hook or a parent git can leave GIT_DIR set; the commit still goes to --repo."""
    elsewhere = world.tmp / "elsewhere.git"
    git(world.tmp, "init", "--quiet", "--bare", str(elsewhere))
    env = dict(os.environ, GIT_DIR=str(elsewhere))
    sha, _ = printed(commit(world, world.page / "index.html", env=env))
    assert head(world.remote) == sha


def test_two_files_that_would_land_on_one_path_are_refused(world):
    (world.page / "sub").mkdir()
    (world.page / "sub" / "index.html").write_bytes(b"<p>another</p>\n")
    result = commit(world, world.page / "index.html", world.page / "sub" / "index.html")
    assert result.returncode != 0 and "two files would land at index.html" in result.stderr, \
        result.stdout + result.stderr
    assert head(world.remote) is None


def test_with_root_each_file_keeps_its_path_under_it(world):
    """A page that loads shots/01.png finds it on the branch (#60's cold read, point 9)."""
    (world.page / "shots").mkdir()
    (world.page / "shots" / "01.png").write_bytes(bytes(range(256)))
    (world.page / "shots" / "index.html").write_bytes(b"<p>a second index</p>\n")
    sha, files = printed(commit(
        world, world.page / "index.html", world.page / "shots" / "01.png",
        world.page / "shots" / "index.html", more=["--root", str(world.page)]))
    assert tree(world.remote, sha) == [
        ".gitattributes", "README.md", f"{DEST}/index.html", f"{DEST}/shots/01.png",
        f"{DEST}/shots/index.html"]
    assert blob(world.remote, sha, f"{DEST}/shots/01.png") == bytes(range(256))
    assert files == [f"blob/{sha}/{DEST}/index.html", f"blob/{sha}/{DEST}/shots/01.png",
                     f"blob/{sha}/{DEST}/shots/index.html"]


def test_a_file_outside_root_is_refused(world):
    (world.page / "shots").mkdir()
    result = commit(world, world.page / "index.html",
                    more=["--root", str(world.page / "shots")])
    assert result.returncode != 0 and "is not under --root" in result.stderr, \
        result.stdout + result.stderr
    assert head(world.remote) is None


def snapshot(repo):
    """What a session would lose: HEAD, the index, what status says, every worktree byte."""
    git_dir = Path(git(repo, "rev-parse", "--absolute-git-dir"))
    return {
        "HEAD": (git_dir / "HEAD").read_bytes(),
        "HEAD commit": git(repo, "rev-parse", "HEAD"),
        "index": (git_dir / "index").read_bytes(),
        "status": git(repo, "--no-optional-locks", "status", "--porcelain=v2", "--branch",
                      "--untracked-files=all"),
        "worktree": {path.relative_to(repo).as_posix(): path.read_bytes()
                     for path in sorted(repo.rglob("*"))
                     if path.is_file() and ".git" not in path.relative_to(repo).parts},
    }


def test_the_caller_s_worktree_index_and_head_are_unchanged(world):
    before = snapshot(world.caller)
    # The proof is only as good as the mess it starts from: staged, unstaged, untracked.
    assert "1 MM " in before["status"] and "? notes.txt" in before["status"]
    printed(commit(world, world.page / "index.html", world.page / "shot.png"))
    printed(commit(world, world.page / "build.py"))
    assert snapshot(world.caller) == before


def test_a_dry_run_builds_the_commit_and_pushes_nothing(world):
    result = commit(world, world.page / "index.html", more=["--dry-run"])
    sha, files = printed(result)
    assert f"would push {sha}:refs/heads/{BRANCH}" in result.stdout
    assert head(world.remote) is None
    assert blob(world.caller, sha, f"{DEST}/index.html") == (
        world.page / "index.html").read_bytes()
    assert files == [f"blob/{sha}/{DEST}/index.html"]
