"""Commit files to a branch on origin, and leave the caller's worktree as it was.

mbi-record keeps every artifact page a session publishes on GitHub, with whatever builds
it, on the docs branch its project's profile names. The session's own worktree is on a
code branch, so the commit is built from git's plumbing in an index of its own and pushed
by its SHA. The caller's worktree, index and HEAD are never touched.

Made by hand, this commit once pushed an emptied file. In Git Bash, MSYS rewrote
`origin/main:.claude/record-it-profile.md` into a Windows path; the command failed, the
script went on with an empty file, and the push emptied the profile on the docs branch.
So git is called here with argument lists, which no shell rewrites. An empty file is
refused before anything is written, each blob is checked against its file's size, and
the push carries a lease, so a concurrent push is never overwritten. The push never goes
to origin's default branch, and never carries a commit origin does not have yet.

Each file lands at <dest>/<its name>, or with --root at <dest>/<its path under --root>,
so a page that loads shots/01.png still finds it. It lands byte for byte, with no
end-of-line conversion.
Files are named one by one and a directory is refused, so nothing goes in that was not
checked by name. The script prints the commit, then each file's URL path: it follows the
repository's address on GitHub, and it names the commit, so the link does not move when
the branch does.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import tempfile
import urllib.parse
from pathlib import Path

REMOTE = "origin"
# Left set by a hook or a parent git, any of these would point the commands below at
# another repository or index than --repo's.
INHERITED = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_COMMON_DIR",
             "GIT_OBJECT_DIRECTORY")


def run(repo, *args, data=None, index=None):
    """git in `repo`, from an argument list: no shell sees it, so nothing rewrites it."""
    env = {key: value for key, value in os.environ.items() if key not in INHERITED}
    if index:
        env["GIT_INDEX_FILE"] = index
    return subprocess.run(["git", "-C", str(repo), *args], input=data,
                          capture_output=True, env=env)


def git(repo, *args, data=None, index=None):
    result = run(repo, *args, data=data, index=index)
    if result.returncode:
        sys.exit(f"git {args[0]} failed:\n{result.stderr.decode(errors='replace').strip()}")
    return result.stdout.decode().strip()


def read(names, root=None):
    """Each file, read once and before anything is written, with the path it lands at."""
    files, seen = [], set()
    for name in names:
        path = Path(name)
        if not path.is_file():
            sys.exit(f"{name} is not a file. Name each file: a directory is not committed "
                     f"whole, so nothing goes in that was not checked.")
        where = path.name
        if root is not None:
            try:
                where = path.resolve().relative_to(root.resolve()).as_posix()
            except ValueError:
                sys.exit(f"{name} is not under --root {root}, so it has no place on the "
                         f"branch. Nothing was written.")
        data = path.read_bytes()
        if not data:
            sys.exit(f"{name} is empty, and nothing was written. An empty file is never "
                     f"committed: that is how a commit made by hand once emptied a file.")
        if where in seen:
            sys.exit(f"two files would land at {where}, and the second would replace the "
                     f"first. Give --root the page's folder, so each keeps its path under it.")
        seen.add(where)
        files.append((path, where, data))
    return files


def folder(dest):
    """--dest as a path inside the repository, relative to its root."""
    text = dest.replace("\\", "/")
    parts = [part for part in text.split("/") if part not in ("", ".")]
    if (text.startswith("/") or text[1:2] == ":" or not parts
            or any(part == ".." or part.lower() == ".git" for part in parts)):
        sys.exit(f"--dest {dest} is not a folder inside the repository. Give it relative "
                 f"to the repository's root; Git Bash turns a leading / into a path on "
                 f"this machine.")
    return "/".join(parts)


def remote_head(repo, ref):
    """The branch's head as origin reports it now, or None when origin has no such branch."""
    for line in git(repo, "ls-remote", REMOTE, ref).splitlines():
        sha, name = line.split("\t")
        if name == ref:
            return sha
    return None


def trunk(repo):
    """The branch origin's HEAD names, as origin reports it now, or None."""
    for line in git(repo, "ls-remote", "--symref", REMOTE, "HEAD").splitlines():
        target, name = line.split("\t")
        if name == "HEAD" and target.startswith("ref: "):
            return target[len("ref: "):]
    return None


def build(repo, parent, dest, files, message):
    """A commit of `parent`'s tree with the files added, made in an index of its own."""
    with tempfile.TemporaryDirectory() as tmp:
        index = os.path.join(tmp, "index")
        git(repo, "read-tree", parent, index=index)
        for path, where, data in files:
            blob = git(repo, "hash-object", "-w", "--no-filters", "--stdin", data=data)
            size = int(git(repo, "cat-file", "-s", blob))
            if size != len(data) or size != path.stat().st_size:
                sys.exit(f"{path}: the blob holds {size} bytes and the file "
                         f"{path.stat().st_size}. Nothing was committed.")
            git(repo, "update-index", "--add", "--cacheinfo", "100644", blob,
                f"{dest}/{where}", index=index)
        tree = git(repo, "write-tree", index=index)
    return git(repo, "commit-tree", tree, "-p", parent, "-m", message)


def push(repo, sha, ref, lease):
    result = run(repo, "push", lease, REMOTE, f"{sha}:{ref}")
    if result.returncode:
        sys.exit(f"git push failed, and overwrote nothing:\n"
                 f"{result.stderr.decode(errors='replace').strip()}\n"
                 f"\"stale info\" means someone pushed to {ref} after this run read it: "
                 f"run it again, and the commit goes on top of theirs.")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", required=True,
                        help="the session's clone or worktree, which stays as it is")
    parser.add_argument("--branch", required=True, help="the docs branch on origin")
    parser.add_argument("--base", default=f"{REMOTE}/main",
                        help="where the branch starts when origin has none "
                             "(default %(default)s)")
    parser.add_argument("--dest", required=True,
                        help="the folder in the repository the files go to")
    parser.add_argument("--root",
                        help="the folder the page was rendered in: each file lands at its "
                             "path under it, so the page's own links still resolve "
                             "(default: each file at its name)")
    parser.add_argument("--message", required=True, help="the commit message")
    parser.add_argument("--dry-run", action="store_true",
                        help="build the commit and print what would be pushed; push nothing")
    parser.add_argument("files", nargs="+", help="each file, by name")
    args = parser.parse_args(argv)

    if args.root and not Path(args.root).is_dir():
        sys.exit(f"--root {args.root} is not a folder")
    files = read(args.files, Path(args.root) if args.root else None)
    dest = folder(args.dest)
    ref = f"refs/heads/{args.branch}"
    if subprocess.run(["git", "check-ref-format", ref]).returncode:
        sys.exit(f"--branch {args.branch} is not a branch name")
    if args.base in (args.branch, f"{REMOTE}/{args.branch}"):
        sys.exit(f"--branch {args.branch} is the --base itself: a page goes to a docs "
                 f"branch, never straight onto the base")
    # The check above compares spellings, and the trunk passes it under another name, or
    # with no --base at all: ask origin which branch its HEAD names.
    if ref == trunk(args.repo):
        sys.exit(f"--branch {args.branch} is {REMOTE}'s default branch: a page goes to a "
                 f"docs branch, never straight onto the trunk")

    git(args.repo, "fetch", "--quiet", REMOTE)
    old = remote_head(args.repo, ref)
    if old:
        if run(args.repo, "cat-file", "-e", f"{old}^{{commit}}").returncode:
            sys.exit(f"{REMOTE} has {ref} at {old}, which the fetch did not bring: it "
                     f"moved during this run, or this clone does not fetch it.")
        parent, start = old, f"the head of {ref} on {REMOTE}"
    else:
        found = run(args.repo, "rev-parse", "--verify", "--quiet", f"{args.base}^{{commit}}")
        if found.returncode:
            sys.exit(f"--base {args.base} names no commit in {args.repo}")
        parent, start = found.stdout.decode().strip(), f"{args.base}: {ref} is new"
        # A local --base, HEAD say, can hold the session's unpushed work.
        unpushed = git(args.repo, "rev-list", "--count", parent, "--not",
                       f"--remotes={REMOTE}")
        if unpushed != "0":
            sys.exit(f"--base {args.base} holds {unpushed} commits that {REMOTE} does not "
                     f"have, and the push would publish them with the page. Give a base "
                     f"that is on {REMOTE}.")
    sha = build(args.repo, parent, dest, files, args.message)
    lease = f"--force-with-lease={ref}:{old or ''}"
    if not args.dry_run:
        push(args.repo, sha, ref, lease)

    def say(label, value):
        print(f"{label:<11}{value}")

    say("commit", sha)
    say("parent", f"{parent} ({start})")
    say("would push" if args.dry_run else "pushed", f"{sha}:{ref} to {REMOTE}, {lease}")
    for _, where, _ in files:
        say("file", urllib.parse.quote(f"blob/{sha}/{dest}/{where}"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
