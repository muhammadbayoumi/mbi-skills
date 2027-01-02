"""Does a project still point its agents at the owner's platform architecture?

    python architecture_pointer.py --repo <folder>     one checkout
    python architecture_pointer.py --owner <login>     every repository of that login, through gh

It exits 1 when a pointer is missing, and 2 when a repository could not be read. What the
pointer is, and why it sits in AGENTS.md, is in SKILL.md beside this file.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

ADDRESS = "https://github.com/muhammadbayoumi/Xadd-in/blob/main/docs/platform/architecture.md"
# Antigravity reads a rule file up to 24 KB, and Codex stops at 32 KiB: a pointer below that
# is in the file and never read.
READ_BYTES = 24_000
# What no agent takes as a rule: an HTML comment, and a fenced block.
UNREAD = re.compile(r"<!--.*?-->|^(`{3,}|~{3,}).*?^\1[ \t]*$", re.S | re.M)
IMPORT = re.compile(r"^@(?:\./)?AGENTS\.md[ \t]*$", re.M)


def read_part(text: str) -> str:
    head = text.replace("\r\n", "\n").encode("utf-8")[:READ_BYTES].decode("utf-8", "ignore")
    return UNREAD.sub("", head)


def problems(agents: str | None, claude: str | None) -> list[str]:
    """What is missing, from the text of the two files; None is a file that is not there."""
    found = []
    if agents is None:
        found.append("no AGENTS.md")
    elif ADDRESS not in read_part(agents):
        found.append(f"AGENTS.md does not give the address in its first {READ_BYTES} bytes")
    # Claude Code reads AGENTS.md by itself only where there is no CLAUDE.md.
    if claude is not None:
        text = read_part(claude)
        if ADDRESS not in text and not IMPORT.search(text):
            found.append("CLAUDE.md neither imports AGENTS.md (a line `@AGENTS.md`) nor gives the address")
    return found


def of_folder(folder: pathlib.Path) -> list[str]:
    if not folder.is_dir():
        raise OSError(f"{folder} is not a folder")
    return problems(*((folder / name).read_text(encoding="utf-8") if (folder / name).is_file() else None
                      for name in ("AGENTS.md", "CLAUDE.md")))


def gh(*args: str) -> str:
    r = subprocess.run(["gh", *args], capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise OSError(r.stderr.strip() or f"gh exited {r.returncode}")
    return r.stdout


def of_github(repo: str) -> list[str]:
    def text(name: str) -> str | None:
        try:
            return gh("api", f"repos/{repo}/contents/{name}", "-H", "Accept: application/vnd.github.raw")
        except OSError as e:
            if "HTTP 404" in str(e):
                return None
            raise
    return problems(text("AGENTS.md"), text("CLAUDE.md"))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    which = ap.add_mutually_exclusive_group(required=True)
    which.add_argument("--repo", type=pathlib.Path)
    which.add_argument("--owner")
    args = ap.parse_args(argv)
    try:
        if args.repo:
            jobs = {str(args.repo): lambda: of_folder(args.repo)}
        else:
            listed = json.loads(gh("repo", "list", args.owner, "--no-archived", "--source",
                                   "--limit", "1000", "--json", "nameWithOwner"))
            jobs = {r["nameWithOwner"]: (lambda n=r["nameWithOwner"]: of_github(n)) for r in listed}
            if not jobs:
                raise OSError(f"gh lists no repository of {args.owner}")
    except OSError as e:
        print(f"could not read: {e}", file=sys.stderr)
        return 2

    def one(job):
        try:
            return job(), None
        except (OSError, UnicodeDecodeError) as e:
            return [], e
    code = 0
    with ThreadPoolExecutor(8) as pool:
        for name, (found, error) in zip(jobs, pool.map(one, jobs.values())):
            if error:
                code = 2
                print(f"{name}: could not read: {error}")
            elif found:
                code = code or 1
                print(f"{name}: " + "; ".join(found))
            else:
                print(f"{name}: points to it")
    return code


if __name__ == "__main__":
    sys.exit(main())
