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
# is in the file and never read. Claude Code has no such limit.
READ_BYTES = 24_000
# AGENTS.override.md takes the place of AGENTS.md for Codex. Claude Code reads both of its
# files, and an import in one is relative to that file.
IMPORTS = {"CLAUDE.md": r"(?:\./)?AGENTS\.md", ".claude/CLAUDE.md": r"\.\./AGENTS\.md"}
FILES = ("AGENTS.md", "AGENTS.override.md", *IMPORTS)
# What no agent takes as a rule: an HTML comment, and a fenced block. One left open runs to
# the end of the file. Code inside a line is kept, so that a `<!--` there opens no comment.
UNREAD = re.compile(r"(?P<kept>`[^`\n]+`)|<!--.*?(?:-->|\Z)"
                    r"|^[ \t]*(?P<fence>`{3,}(?=[^`\n]*$)|~{3,}).*?(?:^[ \t]*(?P=fence)[`~]*[ \t]*$|\Z)", re.S | re.M)
INLINE_CODE = re.compile(r"`[^`\n]+`")
END = r"(?![\w/-]|\.\w)"


def read_part(text: str) -> str:
    return UNREAD.sub(lambda m: m["kept"] or "", text)


def gives_address(text: str) -> bool:
    return bool(re.search(re.escape(ADDRESS) + END, read_part(text)))


def problems(files: dict[str, str | None]) -> list[str]:
    """What is missing, from the text of each of FILES; None is a file that is not there."""
    text = {name: t.removeprefix("\ufeff").replace("\r\n", "\n") for name, t in files.items() if t is not None}
    found = [] if "AGENTS.md" in text else ["no AGENTS.md"]
    for name in ("AGENTS.md", "AGENTS.override.md"):
        if name in text and not gives_address(text[name].encode("utf-8")[:READ_BYTES].decode("utf-8", "ignore")):
            found.append(f"{name} does not give the address in its first {READ_BYTES} bytes")
    # Claude Code reads AGENTS.md by itself only where there is no CLAUDE.md.
    claude = [name for name in IMPORTS if name in text]
    if claude and not any(
            gives_address(text[name])
            or re.search(r"(?<![\w/@.])@" + IMPORTS[name] + END, INLINE_CODE.sub("", read_part(text[name])))
            for name in claude):
        found.append(f"{' and '.join(claude)} neither imports AGENTS.md nor gives the address")
    return found


def of_folder(folder: pathlib.Path) -> list[str]:
    if not folder.is_dir():
        raise OSError(f"{folder} is not a folder")
    return problems({name: (folder / name).read_text(encoding="utf-8") if (folder / name).is_file() else None
                     for name in FILES})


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
    return problems({name: text(name) for name in FILES})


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
