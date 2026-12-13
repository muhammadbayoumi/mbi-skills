#!/usr/bin/env python3
r"""See each new test fail: run named mutants one at a time, and put every file back.

A new test is trusted only once it has been seen failing. One line of the source becomes a
named mutant, one test class runs, the failure is kept for the PR's kept-failures table,
and the file is restored byte for byte. This script is that loop, so that no session
writes it by hand again (#38).

    python mutants.py mutants.json --cmd "dotnet test tests/App.Tests --filter FullyQualifiedName~{test}"

THE MUTANTS FILE is a JSON list. Each mutant runs alone, in the order listed:

    [{"id": "total-skips-tax", "file": "src/App/Cart.cs",
      "find": "return net + tax;", "replace": "return net;",
      "test": "App.Tests.CartTests"}]

    id       names the mutant in the table and in its log
    file     the file to change, relative to --root
    find     the text to change; it must occur exactly once in the file
    replace  what it becomes
    test     optional; it takes the place of {test} in --cmd

Write a line break in find and replace as \n. It matches a file whose lines end in \r\n,
and the replacement takes the line endings of the text it replaces.

FOR EACH MUTANT the file's bytes are read. If find does not occur exactly once, the mutant
is SKIPPED and the file is never touched. Otherwise the mutant is written, the command runs
with a kill timeout, and the original bytes are written back in a finally, Ctrl+C included.
The restore is proved by SHA-256, and a restore that cannot be proved stops the whole run.
A file with uncommitted changes in git stops the run before it starts, so that what comes
back is the committed text; --allow-dirty runs anyway. The command runs in the current
folder, with --launcher put before it when one is given.

OUTCOMES
    KILLED        the run named a failing test
    SURVIVED      the command passed and printed a test summary
    NO TESTS RAN  a line said no test ran, or the command passed with no test summary
    TIMEOUT       --timeout ran out, and the command's whole process tree was killed
    BUILD FAILED  the command failed and named no failing test: the build or the host broke
    SKIPPED       find did not occur exactly once

THE OUTPUT is a Markdown table for the PR, one row per mutant: the mutant, its file, its
test filter, the outcome, and what failed, which is the first failing test and its first
assertion line. Each run's full output goes to a log folder, whose path is printed, with
the table beside it as table.md.

The default patterns read `dotnet test` with the VSTest console logger. Another runner
gives its own: --summary, the line holding the counts; --failed, a line naming a failed
test, whose first group is the name; --none, a line meaning no test ran.

EXIT STATUS: 0 when every mutant was KILLED, 1 when any was not, 2 when the run refused to
start or an error stopped it, 3 when a restore could not be proved, 130 when interrupted.
"""
from __future__ import annotations

import argparse
import collections
import dataclasses
import hashlib
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from pathlib import Path

# `dotnet test`, VSTest console logger: "Passed!  - Failed: 0, Passed: 3, ..." at the
# default verbosity, "Total tests: 3" at normal.
SUMMARY = r"^\s*(?:Passed|Failed)!\s+-\s+Failed:\s+\d+|^\s*Total tests:\s*\d+"
# "  Failed App.Tests.CartTests.Total_adds_tax [12 ms]". The duration in brackets is what
# tells a failed test from a build line such as "Failed to restore ...".
FAILED = r"^\s*Failed\s+(.+?)\s+\[[^\]]+\]\s*$"
# MEASURED (#38, and again on 2026-12-12): `dotnet test` exits 0 when its filter matches no
# test, so without these lines a mutant that nothing ran reads as SURVIVED.
NONE = r"No test matches|No test is available|Total tests:\s*0\b"

KILLED, SURVIVED, NO_TESTS, TIMEOUT, BUILD_FAILED, SKIPPED = (
    "KILLED", "SURVIVED", "NO TESTS RAN", "TIMEOUT", "BUILD FAILED", "SKIPPED")
OUTCOMES = (KILLED, SURVIVED, NO_TESTS, TIMEOUT, BUILD_FAILED, SKIPPED)

KEEP = 5      # failed tests named in a run's progress line and at the end of its log
WIDTH = 120   # the longest table cell, in characters
PAUSES = (0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 1.75)   # seconds between tries to put a file back

# A line break in find, matched as the file writes it. The lookbehind keeps a find that
# starts with a line break from matching twice in a \r\n file, at the \r and at the \n.
NEWLINE = rb"(?<!\r)\r?\n"
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
HEADER = re.compile(r"^\s*[A-Z][A-Za-z ]{0,40}:\s*$")   # "Error Message:", "Stack Trace:"
MESSAGE = re.compile(r"^\s*Error Message:\s*$")
ERROR = re.compile(r"\berror\b", re.I)
# A row goes into a PR, so a folder on this machine is cut to its last part. Only in the
# lines a build or a runner writes: an assertion may compare a path, and keeps it whole.
WINDOWS_PATH = re.compile(r"[A-Za-z]:\\(?:[^\\\s\[\]]+\\)*([^\\\s\[\]]+)")
POSIX_PATH = re.compile(r"(?<![\w.:/])/(?:[^\s/\[\]]+/)+([^\s/\[\]]+)")

STOPS = [getattr(signal, name) for name in ("SIGINT", "SIGTERM", "SIGBREAK", "SIGHUP")
         if hasattr(signal, name)]
TASKKILL = os.path.join(os.environ.get("SystemRoot", "C:\\Windows"), "System32", "taskkill.exe")
# The command leads a process group of its own, so that the whole tree can be killed and
# Ctrl+C reaches this script alone, which then kills the tree before the restore.
SPAWN = ({"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt"
         else {"start_new_session": True})


class Refusal(Exception):
    """The run does not start, and no file is touched."""


class RestoreFailed(Exception):
    """A file could not be proved restored. The run stops there."""


@dataclasses.dataclass
class Mutant:
    id: str
    file: str
    find: str
    replace: str
    test: str | None


@dataclasses.dataclass
class Patterns:
    summary: re.Pattern
    failed: re.Pattern
    none: re.Pattern


@dataclasses.dataclass
class Result:
    mutant: Mutant
    outcome: str
    detail: str
    failed: list = dataclasses.field(default_factory=list)
    seconds: float = 0.0


def say(text: str, stream) -> None:
    """Print in whatever the stream can encode: a test name can carry any character, and a
    redirected Windows console is not UTF-8."""
    encoding = getattr(stream, "encoding", None) or "utf-8"
    try:
        text = text.encode(encoding, "replace").decode(encoding)
    except LookupError:
        pass
    print(text, file=stream, flush=True)


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def lf(text: str) -> str:
    return text.replace("\r\n", "\n")


# ---------------------------------------------------------------------------- the mutants


def load(path: Path) -> list[Mutant]:
    try:
        # utf-8-sig: PowerShell 5.1 writes a BOM, and json refuses one.
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as error:
        raise Refusal(f"cannot read the mutants file {path}: {error}")
    if not isinstance(data, list) or not data:
        raise Refusal(f"{path} must hold a JSON list of at least one mutant")
    mutants, seen = [], set()
    for number, item in enumerate(data, 1):
        if not isinstance(item, dict):
            raise Refusal(f"mutant {number} is not a JSON object")
        for key in ("id", "file", "find", "replace"):
            if not isinstance(item.get(key), str):
                raise Refusal(f"mutant {number} has no `{key}` string")
        test = item.get("test")
        if test is not None and not isinstance(test, str):
            raise Refusal(f"mutant {number}: `test` is not a string")
        mutant = Mutant(item["id"].strip(), item["file"], item["find"], item["replace"],
                        test or None)
        if not mutant.id:
            raise Refusal(f"mutant {number} has an empty id")
        if mutant.id in seen:
            raise Refusal(f"two mutants are named {mutant.id!r}")
        seen.add(mutant.id)
        if not mutant.find:
            raise Refusal(f"mutant {mutant.id!r} has an empty find")
        if lf(mutant.find) == lf(mutant.replace):
            raise Refusal(f"mutant {mutant.id!r} changes nothing: its replace is its find")
        mutants.append(mutant)
    return mutants


def uncommitted(path: Path, name: str) -> str:
    """What git says about the file: empty when it is committed and unchanged."""
    try:
        r = subprocess.run(
            ["git", "--literal-pathspecs", "status", "--porcelain", "--ignored", "--",
             path.name],
            cwd=path.parent, stdin=subprocess.DEVNULL, capture_output=True,
            encoding="utf-8", errors="replace")
    except OSError as error:
        raise Refusal(f"cannot ask git whether {name} is committed ({error}); "
                      f"--allow-dirty runs anyway")
    if r.returncode != 0:
        raise Refusal(f"cannot ask git whether {name} is committed: {r.stderr.strip()}; "
                      f"--allow-dirty runs anyway")
    return r.stdout.strip()


def prepare(args) -> tuple[list[Mutant], Path, Patterns]:
    """Everything that can refuse the run, checked before any file is touched."""
    root = Path(args.root).resolve()
    if not root.is_dir():
        raise Refusal(f"--root {args.root} is not a folder")
    if args.timeout <= 0:
        raise Refusal("--timeout must be more than 0 seconds")
    try:
        patterns = Patterns(re.compile(args.summary), re.compile(args.failed),
                            re.compile(args.none))
    except re.error as error:
        raise Refusal(f"a pattern does not compile: {error}")
    mutants = load(Path(args.mutants))
    uses_test = "{test}" in args.cmd
    files = {}
    for mutant in mutants:
        if uses_test and not mutant.test:
            raise Refusal(f"mutant {mutant.id!r} has no test for the {{test}} in --cmd")
        if mutant.test and not uses_test:
            raise Refusal(f"mutant {mutant.id!r} names a test, and --cmd has no {{test}} "
                          f"to put it in")
        path = root / mutant.file
        if not path.is_file():
            raise Refusal(f"mutant {mutant.id!r}: {mutant.file} is not a file under {root}")
        files.setdefault(path.resolve(), mutant.file)
    if not args.allow_dirty:
        # The restore writes back the bytes it read. Only a committed file makes those
        # bytes the committed text, and leaves git able to give them back after a crash.
        for path, name in files.items():
            status = uncommitted(path, name)
            if status:
                raise Refusal(f"{name} is not committed as it stands (git status: {status}). "
                              f"Commit or stash it first, or pass --allow-dirty")
    return mutants, root, patterns


# ------------------------------------------------------------------ finding and replacing


def locate(data: bytes, find: str) -> tuple[re.Pattern, list[int]]:
    r"""Where find occurs in the file, overlaps included, each line break matched in the
    file's own line endings, so that a find written with \n matches a \r\n file."""
    parts = [re.escape(part.encode("utf-8")) for part in lf(find).split("\n")]
    pattern = re.compile(NEWLINE.join(parts))
    starts = [m.start() for m in re.finditer(b"(?=" + pattern.pattern + b")", data)]
    return pattern, starts


def mutate(data: bytes, pattern: re.Pattern, start: int, replace: str) -> tuple[bytes, int]:
    """The file with its one occurrence replaced, and the line it is on. The replacement's
    line breaks take the endings of the text it replaces, or the file's own."""
    match = pattern.match(data, start)
    found = match.group(0)
    if b"\r\n" in found:
        eol = b"\r\n"
    elif b"\n" in found:
        eol = b"\n"
    else:
        eol = b"\r\n" if 2 * data.count(b"\r\n") > data.count(b"\n") else b"\n"
    new = lf(replace).encode("utf-8").replace(b"\n", eol)
    return data[:match.start()] + new + data[match.end():], data.count(b"\n", 0, start) + 1


def skip_reason(data: bytes, starts: list[int]) -> str:
    if not starts:
        return "find occurs 0 times"
    lines = ", ".join(str(data.count(b"\n", 0, s) + 1) for s in starts[:KEEP])
    more = ", ..." if len(starts) > KEEP else ""
    return f"find occurs {len(starts)} times, at lines {lines}{more}"


# ----------------------------------------------------------------- running and restoring


class Held:
    """Holds Ctrl+C and the other stop signals while a file is written or put back, so that
    a second Ctrl+C cannot cut a restore in half. `pending` says one arrived meanwhile."""

    def __enter__(self):
        self.pending = False
        self.saved = {}
        if threading.current_thread() is threading.main_thread():
            for stop in STOPS:
                try:
                    self.saved[stop] = signal.signal(stop, self._hold)
                except (OSError, ValueError):
                    pass
        return self

    def _hold(self, signum, frame):
        self.pending = True

    def __exit__(self, *exc):
        for stop, handler in self.saved.items():
            signal.signal(stop, signal.SIG_DFL if handler is None else handler)
        return False


def _stop(signum, frame):
    raise KeyboardInterrupt


def install_stops() -> dict:
    """SIGTERM, SIGBREAK and SIGHUP stop the run as Ctrl+C does, through the finally that
    restores the file, rather than ending the process with the mutant still in place."""
    saved = {}
    if threading.current_thread() is threading.main_thread():
        for stop in STOPS:
            if stop == signal.SIGINT:
                continue
            try:
                saved[stop] = signal.signal(stop, _stop)
            except (OSError, ValueError):
                pass
    return saved


def wait(proc: subprocess.Popen, timeout: float) -> bool:
    """Wait for the command; True when the timeout ran out first. The wait is cut into short
    slices, because a long one does not answer Ctrl+C on Windows until it ends."""
    deadline = time.monotonic() + timeout
    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return proc.poll() is None
        try:
            proc.wait(timeout=min(0.25, remaining))
            return False
        except subprocess.TimeoutExpired:
            pass


def kill_tree(proc: subprocess.Popen) -> None:
    """Kill the command and everything it started: a test host held by a modal dialog, a
    build, a launcher. taskkill /T on Windows, the process group elsewhere."""
    if os.name == "nt":
        if proc.poll() is None:
            try:
                subprocess.run([TASKKILL, "/F", "/T", "/PID", str(proc.pid)],
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, timeout=60)
            except (OSError, subprocess.SubprocessError):
                pass
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
    if proc.poll() is None:
        try:
            proc.kill()
        except OSError:
            pass
    try:
        proc.wait(timeout=30)
    except subprocess.TimeoutExpired:
        pass


def put_back(path: Path, original: bytes, digest: str) -> bool:
    """Write the original bytes back, and prove it by reading them again. A file that a
    scanner or an editor holds for a moment gets a few more tries."""
    for pause in (0,) + PAUSES:
        time.sleep(pause)
        try:
            path.write_bytes(original)
            if sha(path.read_bytes()) == digest:
                return True
        except OSError:
            pass
    return False


def settle(proc, kill: bool, log, path: Path, original: bytes, digest: str):
    """Kill what is left of the command, close its log and put the file back, however many
    times Ctrl+C is pressed meanwhile. Each step is safe to repeat."""
    stopped = False
    while True:
        try:
            with Held() as held:
                # Neither a failed kill nor a failed close may keep the file from coming back.
                try:
                    if proc is not None and (kill or proc.poll() is None):
                        kill_tree(proc)
                except Exception:
                    pass
                try:
                    log.close()
                except Exception:
                    pass
                proved = put_back(path, original, digest)
            return proved, stopped or held.pending
        except KeyboardInterrupt:
            stopped = True


def run_one(index: int, mutant: Mutant, args, root: Path, logs: Path,
            patterns: Patterns) -> Result:
    path = root / mutant.file
    original = path.read_bytes()
    digest = sha(original)
    pattern, starts = locate(original, mutant.find)
    if len(starts) != 1:
        return Result(mutant, SKIPPED, skip_reason(original, starts))
    mutated, line = mutate(original, pattern, starts[0], mutant.replace)

    command = args.cmd.replace("{test}", mutant.test) if mutant.test else args.cmd
    if args.launcher.strip():
        command = f"{args.launcher.strip()} {command}"
    safe = re.sub(r"[^\w.-]+", "_", mutant.id)[:60]
    name = f"{index:02d}-{safe}"
    log_path = logs / f"{name}.log"
    # The header is written before the mutant, so that a run killed from outside still
    # leaves a record of exactly what to undo.
    header = (f"mutant:  {mutant.id}\nfile:    {mutant.file}, line {line}\n"
              f"test:    {mutant.test or '-'}\ncommand: {command}\n"
              f"timeout: {args.timeout:g} s\n---- find\n{mutant.find}\n"
              f"---- replace\n{mutant.replace}\n---- output\n").encode("utf-8")
    log = open(log_path, "wb")
    log.write(header)
    log.flush()

    proc, timed_out, started = None, False, time.monotonic()
    try:
        with Held() as held:
            path.write_bytes(mutated)
        if held.pending:
            raise KeyboardInterrupt
        if sha(path.read_bytes()) != sha(mutated):
            raise RuntimeError(f"the mutant did not land in {mutant.file}")
        with Held() as held:
            # The output goes to a file, not a pipe: a build server the command leaves
            # running can hold a pipe open for minutes after the command has ended.
            proc = subprocess.Popen(command, shell=True, stdin=subprocess.DEVNULL,
                                    stdout=log, stderr=subprocess.STDOUT, **SPAWN)
        if held.pending:
            raise KeyboardInterrupt
        timed_out = wait(proc, args.timeout)
    finally:
        proved, stopped = settle(proc, timed_out, log, path, original, digest)
        if not proved:
            rescue = logs / f"{name}.original"
            try:
                rescue.write_bytes(original)
                where = f"Its original bytes are saved in {rescue}; copy them back over it."
            except OSError as error:
                where = f"Its original bytes could not be saved either ({error})."
            raise RestoreFailed(f"the restore of {mutant.file} could not be proved: its "
                                f"SHA-256 does not match the bytes read before the mutant. "
                                f"{where}")
        if stopped:
            raise KeyboardInterrupt
    seconds = time.monotonic() - started

    output = log_path.read_bytes()[len(header):].decode("utf-8", "replace")
    outcome, detail, failed = classify(proc.returncode, timed_out, output, patterns,
                                       args.timeout)
    with open(log_path, "ab") as log:
        log.write((f"\n---- end\nexit:    {'killed' if timed_out else proc.returncode}\n"
                   f"seconds: {seconds:.1f}\noutcome: {outcome}\ndetail:  {detail}\n"
                   + (f"failed:  {', '.join(failed)}\n" if failed else "")).encode("utf-8"))
    return Result(mutant, outcome, detail, failed, seconds)


# ------------------------------------------------------------------- reading the outcome


def first_line(lines: list[str], pattern: re.Pattern):
    return next((line for line in lines if pattern.search(line)), None)


def shorten(text: str) -> str:
    text = WINDOWS_PATH.sub(lambda m: m.group(1), text)
    return POSIX_PATH.sub(lambda m: m.group(1), text)


def first_assertion(lines: list[str], start: int, failed: re.Pattern) -> str:
    """The first line of a failed test's message: past "Error Message:", and never as far
    as its stack trace or the next failed test."""
    for line in lines[start:start + 20]:
        if not line.strip() or MESSAGE.match(line):
            continue
        if HEADER.match(line) or failed.search(line):
            return ""
        return line.strip()
    return ""


def classify(code: int, timed_out: bool, output: str, patterns: Patterns,
             timeout: float) -> tuple[str, str, list]:
    lines = ANSI.sub("", output).splitlines()
    if timed_out:
        return TIMEOUT, f"killed after {timeout:g} s", []
    failed = []
    for number, line in enumerate(lines):
        match = patterns.failed.search(line)
        if match:
            name = next((group for group in match.groups() if group), None)
            failed.append((number, (name or line).strip()))
    names = [name for _, name in failed]
    # KILLED needs a failing test by name: a row in the kept-failures table that names none
    # shows nothing failing, and a failing build is no evidence about any test. The exit
    # code is not needed, since a launcher may not pass it on; a 0 is said, not trusted.
    if failed:
        number, name = failed[0]
        assertion = first_assertion(lines, number + 1, patterns.failed)
        detail = f"{name}: {assertion}" if assertion else name
        if len(failed) > 1:
            detail += f" (+{len(failed) - 1} more)"
        if code == 0:
            detail += " (yet the command exited 0)"
        return KILLED, detail, names[:KEEP]
    # A line that says no test ran outranks a pass: that is the survivor that never ran.
    none = first_line(lines, patterns.none)
    if none is not None:
        return NO_TESTS, shorten(none.strip()), []
    summary = first_line(lines, patterns.summary)
    if code == 0:
        if summary is not None:
            return SURVIVED, f"nothing failed: {summary.strip()}", []
        return NO_TESTS, "exit 0, and no test summary", []
    if summary is not None:
        return BUILD_FAILED, f"exit {code}, and no failing test named: {summary.strip()}", []
    hint = first_line(lines, ERROR) or next((l for l in reversed(lines) if l.strip()), "")
    return BUILD_FAILED, f"exit {code}, and no test summary" + (
        f": {shorten(hint.strip())}" if hint.strip() else ""), []


# --------------------------------------------------------------------------- the report


def cell(text: str) -> str:
    text = " ".join(str(text).split())
    if len(text) > WIDTH:
        text = text[:WIDTH - 3].rstrip() + "..."
    return text.replace("|", "\\|")


def table(results: list[Result]) -> str:
    rows = ["| mutant | file | test | outcome | what failed |", "|---|---|---|---|---|"]
    for r in results:
        m = r.mutant
        file = m.file.replace("\\", "/")
        rows.append(f"| {cell(m.id)} | {cell(file)} | {cell(m.test or '-')} | "
                    f"{r.outcome} | {cell(r.detail)} |")
    return "\n".join(rows)


def progress(r: Result) -> str:
    if r.outcome == SKIPPED:
        return f"SKIPPED: {r.detail}"
    text = f"{r.outcome} in {r.seconds:.1f} s: {r.detail}"
    if len(r.failed) > 1:
        text += f"\n    failed: {', '.join(r.failed)}"
    return text


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="mutants.py", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mutants", help="the JSON file of mutants")
    p.add_argument("--cmd", required=True,
                   help="the test command; {test} takes each mutant's test")
    p.add_argument("--root", default=".",
                   help="the folder each mutant's file is relative to (default: the "
                        "current one)")
    p.add_argument("--timeout", type=float, default=600,
                   help="seconds before a run's whole process tree is killed (default: 600)")
    p.add_argument("--summary", default=SUMMARY,
                   help="regex for the line holding the test counts")
    p.add_argument("--failed", default=FAILED,
                   help="regex for a line naming a failed test; its first group is the name")
    p.add_argument("--none", default=NONE, help="regex for a line meaning no test ran")
    p.add_argument("--logs", help="folder for each run's full output (default: a new "
                                  "temporary folder)")
    p.add_argument("--launcher", default="",
                   help="a prefix put before the command, such as one that runs it on a "
                        "desktop of its own")
    p.add_argument("--allow-dirty", action="store_true",
                   help="run even when a mutant's file has uncommitted changes")
    return p


def main(argv=None) -> int:
    args = parser().parse_args(argv)
    try:
        mutants, root, patterns = prepare(args)
    except Refusal as refusal:
        say(f"mutants: not started: {refusal}", sys.stderr)
        return 2
    logs = Path(args.logs).resolve() if args.logs else Path(tempfile.mkdtemp(prefix="mutants-"))
    logs.mkdir(parents=True, exist_ok=True)
    say(f"mutants: {len(mutants)} to run one at a time; logs in {logs}", sys.stderr)

    results, note, code, current, ran = [], "", None, None, 0
    saved = install_stops()
    try:
        for index, mutant in enumerate(mutants, 1):
            current = mutant
            say(f"[{index}/{len(mutants)}] {mutant.id}: {mutant.file}"
                + (f", {mutant.test}" if mutant.test else ""), sys.stderr)
            results.append(run_one(index, mutant, args, root, logs, patterns))
            say(f"    {progress(results[-1])}", sys.stderr)
        current = None
    except KeyboardInterrupt:
        code = 130
        note = (f"Interrupted{f' during {current.id}' if current else ''}. "
                f"No file is left mutated: each restore was proved by SHA-256.")
    except RestoreFailed as failure:
        code, ran = 3, 1   # the mutant ran; its file is what failed
        note = f"STOPPED: {failure}"
    except Exception:
        code = 2
        note = ("An error stopped the run. No file is left mutated: each restore was "
                "proved by SHA-256.\n" + traceback.format_exc())
    finally:
        for stop, handler in saved.items():
            signal.signal(stop, signal.SIG_DFL if handler is None else handler)
    unrun = [m.id for m in mutants[len(results) + ran:]]
    if unrun:
        note += f"\nNot run: {', '.join(unrun)}."
    if code is None:
        code = 0 if all(r.outcome == KILLED for r in results) else 1

    report = table(results)
    (logs / "table.md").write_text(report + "\n", encoding="utf-8")
    counts = collections.Counter(r.outcome for r in results)
    tally = ", ".join(f"{counts[o]} {o}" for o in OUTCOMES if counts[o]) or "no mutant run"
    say(f"{report}\n\n{tally}. Logs: {logs}", sys.stdout)
    if note:
        say(note.strip(), sys.stdout)
    return code


if __name__ == "__main__":
    sys.exit(main())
