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

    id          names the mutant in the table and in its log
    file        the file to change, relative to --root
    find        the text to change; it must occur exactly once in the file
    replace     what it becomes
    test        optional; it takes the place of {test} in --cmd
    occurrence  optional; which occurrence of find to change, counted from 1, when find
                occurs more than once and no longer find is unique
    not_run     optional; why this mutant is not run, such as a test that would raise a
                window on the owner's desktop. It is never written, and its row says why.

Any other key stops the run before it starts.

Write a line break in find and replace as \n. It matches a file whose lines end in \r\n,
and the replacement takes the line endings of the text it replaces.

FIRST, EACH TEST RUNS ONCE on the committed code. A test that does not pass there could not
tell a mutant from the original, so its mutants are NOT RUN, and their rows say why.

FOR EACH MUTANT the file's bytes are read. If find does not occur exactly once, or not at
its occurrence, the mutant is SKIPPED and the file is never touched. Otherwise the mutant
is written, the command runs with a kill timeout, and the original bytes are written back
in a finally, Ctrl+C included. The restore is proved by SHA-256, and a restore that cannot
be proved stops the whole run. A file with uncommitted changes in git stops the run before
it starts, so that what comes back is the committed text; --allow-dirty runs anyway. The
command runs in the current folder, with --launcher put before it when one is given.

A RUNNER KILLED FROM OUTSIDE cannot put the file back. So before each mutant is written, a
marker naming the file and its original SHA-256, and a copy of its original bytes, go to a
folder in the system's temporary folder; both go once the restore is proved. A run that
finds a marker for a file whose bytes differ from it does not start, --allow-dirty or not,
and says how to put the file back.

OUTCOMES
    KILLED        the run named a failing test
    SURVIVED      a line said the tests ran and none failed, and the command exited 0
    NO TESTS RAN  a line said no test ran
    TIMEOUT       --timeout ran out, and the command's whole process tree was killed
    BUILD FAILED  anything else: no failing test named, and no line that the tests passed
    SKIPPED       find did not occur exactly once, or not at its occurrence
    NOT RUN       the mutant says why it is not run; its test does not pass on the
                  committed code; or the run stopped before it

The exit code never makes an outcome on its own: a launcher may not pass it on. It can
only turn a passing run into BUILD FAILED, and a KILLED row says when it was 0.

THE OUTPUT is the kept-failures table for the PR, one row per mutant listed: the mutant,
its file, its test filter, the outcome, and what failed, which is the first failing test
and its first assertion line. Each run's full output goes to a log folder, whose path is printed, with
the table beside it as table.md.

The default patterns read `dotnet test` with the VSTest console logger. Another runner
gives its own: --passed, a line saying the tests ran and none failed; --failed, a line
naming a failed test, whose first group is the name; --none, a line meaning no test ran;
--message, a line holding a failed test's message, searched from the failed test's line
on, whose first group is the message.

EXIT STATUS: 0 when every mutant was KILLED or says why it is not run, 1 when any other
was not KILLED, 2 when the run refused to start or an error stopped it, 3 when a restore
could not be proved, 130 when interrupted.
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
# default verbosity, "Test Run Successful." at normal.
PASSED = r"^\s*Passed!\s+-\s+Failed:\s+0\b|^\s*Test Run Successful\."
# "  Failed App.Tests.CartTests.Total_adds_tax [12 ms]". The duration in brackets is what
# tells a failed test from a build line such as "Failed to restore ...".
FAILED = r"^\s*Failed\s+(.+?)\s+\[[^\]]+\]\s*$"
# MEASURED (#38, and again on 2026-12-12): `dotnet test` exits 0 when its filter matches no
# test, so without these lines a mutant that nothing ran reads as SURVIVED.
NONE = r"No test matches|No test is available|Total tests:\s*0\b"

KILLED, SURVIVED, NO_TESTS, TIMEOUT, BUILD_FAILED, SKIPPED, NOT_RUN = (
    "KILLED", "SURVIVED", "NO TESTS RAN", "TIMEOUT", "BUILD FAILED", "SKIPPED", "NOT RUN")
OUTCOMES = (KILLED, SURVIVED, NO_TESTS, TIMEOUT, BUILD_FAILED, SKIPPED, NOT_RUN)
KEYS = {"id", "file", "find", "replace", "test", "occurrence", "not_run"}
# Where a marker waits while a mutant is in a file: outside the project, so that git does
# not see it, and fixed, so that the next run finds it whatever its --logs.
MARKERS = Path(tempfile.gettempdir()) / "mutants-markers"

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


class RunError(Exception):
    """Something stopped the run with a cause it can name. No file is left mutated."""


@dataclasses.dataclass
class Mutant:
    id: str
    file: str
    find: str
    replace: str
    test: str | None
    occurrence: int | None = None
    not_run: str | None = None


@dataclasses.dataclass
class Patterns:
    passed: re.Pattern
    failed: re.Pattern
    none: re.Pattern
    message: re.Pattern | None = None


@dataclasses.dataclass
class Result:
    mutant: Mutant
    outcome: str
    detail: str
    failed: list = dataclasses.field(default_factory=list)
    seconds: float = 0.0
    declared: bool = False   # NOT RUN because the mutant itself says why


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
        unknown = sorted(set(item) - KEYS)
        if unknown:
            # A key misspelt, or one this runner does not know, would be ignored: a
            # `not_run` that is not read runs the mutant it was meant to keep from running.
            raise Refusal(f"mutant {number} has a key this runner does not know: "
                          f"{', '.join(unknown)}")
        for key in ("id", "file", "find", "replace"):
            if not isinstance(item.get(key), str):
                raise Refusal(f"mutant {number} has no `{key}` string")
        test = item.get("test")
        if test is not None and not isinstance(test, str):
            raise Refusal(f"mutant {number}: `test` is not a string")
        occurrence = item.get("occurrence")
        if occurrence is not None and (isinstance(occurrence, bool)
                                       or not isinstance(occurrence, int) or occurrence < 1):
            raise Refusal(f"mutant {number}: `occurrence` is not a whole number from 1")
        not_run = item.get("not_run")
        if not_run is not None and (not isinstance(not_run, str) or not not_run.strip()):
            raise Refusal(f"mutant {number}: `not_run` must say why, as a string")
        mutant = Mutant(item["id"].strip(), item["file"], item["find"], item["replace"],
                        test or None, occurrence, not_run.strip() if not_run else None)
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


def marker(path: Path) -> Path:
    return MARKERS / f"{sha(str(path.resolve()).encode('utf-8'))[:16]}.json"


def check_marker(path: Path, name: str) -> None:
    """Refuse a file that a killed run may have left mutated. A marker whose file is back to
    its original bytes is stale, and goes."""
    mark = marker(path)
    if not mark.exists():
        return
    try:
        left = json.loads(mark.read_text(encoding="utf-8"))
        original, mutant, rescue = left["sha"], left["mutant"], left["rescue"]
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise Refusal(f"{name} has a marker from an earlier run that cannot be read "
                      f"({mark}: {error}). Check the file against git, then delete the marker")
    if sha(path.read_bytes()) == original:
        mark.unlink(missing_ok=True)
        Path(rescue).unlink(missing_ok=True)
        return
    raise Refusal(f"{name} may still hold mutant {mutant!r} from a run that was stopped "
                  f"before it could put the file back. Its original bytes are in {rescue}: "
                  f"copy them over the file, or `git checkout -- {name}` if it was committed, "
                  f"then delete {mark}. --allow-dirty does not override this")


def prepare(args) -> tuple[list[Mutant], Path, Patterns]:
    """Everything that can refuse the run, checked before any file is touched."""
    root = Path(args.root).resolve()
    if not root.is_dir():
        raise Refusal(f"--root {args.root} is not a folder")
    if args.timeout <= 0:
        raise Refusal("--timeout must be more than 0 seconds")
    try:
        patterns = Patterns(re.compile(args.passed), re.compile(args.failed),
                            re.compile(args.none),
                            re.compile(args.message) if args.message else None)
    except re.error as error:
        raise Refusal(f"a pattern does not compile: {error}")
    mutants = load(Path(args.mutants))
    uses_test = "{test}" in args.cmd
    files = {}
    for mutant in mutants:
        if mutant.not_run:
            continue
        if uses_test and not mutant.test:
            raise Refusal(f"mutant {mutant.id!r} has no test for the {{test}} in --cmd")
        if mutant.test and not uses_test:
            raise Refusal(f"mutant {mutant.id!r} names a test, and --cmd has no {{test}} "
                          f"to put it in")
        path = root / mutant.file
        if not path.is_file():
            raise Refusal(f"mutant {mutant.id!r}: {mutant.file} is not a file under {root}")
        files.setdefault(path.resolve(), mutant.file)
    for path, name in files.items():
        check_marker(path, name)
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


def skip_reason(data: bytes, starts: list[int], occurrence: int | None = None) -> str:
    if not starts:
        return "find occurs 0 times"
    lines = ", ".join(str(data.count(b"\n", 0, s) + 1) for s in starts[:KEEP])
    more = ", ..." if len(starts) > KEEP else ""
    where = f"find occurs {len(starts)} times, at lines {lines}{more}"
    if occurrence:
        return f"{where}: there is no occurrence {occurrence}"
    return f"{where}: give a longer find, or its occurrence"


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
            # A file that never took the mutant, such as a read-only one, is already back.
            if sha(path.read_bytes()) == digest:
                return True
            path.write_bytes(original)
            if sha(path.read_bytes()) == digest:
                return True
        except OSError:
            pass
    return False


def leave_marker(path: Path, mutant: Mutant, digest: str, original: bytes) -> None:
    mark = marker(path)
    rescue = mark.with_suffix(".original")
    try:
        MARKERS.mkdir(parents=True, exist_ok=True)
        rescue.write_bytes(original)
        mark.write_text(json.dumps({"file": str(path), "sha": digest, "mutant": mutant.id,
                                    "rescue": str(rescue)}), encoding="utf-8")
    except OSError as error:
        raise RunError(f"cannot leave the marker for {mutant.file} in {MARKERS} ({error}), "
                       f"so mutant {mutant.id!r} was not written")


def clear_marker(path: Path) -> None:
    mark = marker(path)
    for left in (mark, mark.with_suffix(".original")):
        try:
            left.unlink(missing_ok=True)
        except OSError:
            pass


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


def command_for(args, test: str | None) -> str:
    command = args.cmd.replace("{test}", test) if test else args.cmd
    if args.launcher.strip():
        command = f"{args.launcher.strip()} {command}"
    return command


def safe(text: str) -> str:
    return re.sub(r"[^\w.-]+", "_", text)[:60]


def baseline(index: int, test: str | None, args, logs: Path,
             patterns: Patterns) -> tuple[str, str]:
    """Run one test on the committed code, and say how it ended. Only a pass there lets its
    mutants say anything."""
    command = command_for(args, test)
    log_path = logs / f"00-baseline-{index:02d}-{safe(test or 'all')}.log"
    header = (f"baseline: the committed code\ntest:    {test or '-'}\ncommand: {command}\n"
              f"timeout: {args.timeout:g} s\n---- output\n").encode("utf-8")
    proc, timed_out = None, False
    with open(log_path, "wb") as log:
        log.write(header)
        log.flush()
        try:
            proc = subprocess.Popen(command, shell=True, stdin=subprocess.DEVNULL,
                                    stdout=log, stderr=subprocess.STDOUT, **SPAWN)
            timed_out = wait(proc, args.timeout)
        finally:
            if proc is not None and (timed_out or proc.poll() is None):
                kill_tree(proc)
    output = log_path.read_bytes()[len(header):].decode("utf-8", "replace")
    outcome, detail, _ = classify(proc.returncode, timed_out, output, patterns, args.timeout)
    with open(log_path, "ab") as log:
        log.write(f"\n---- end\noutcome: {outcome}\ndetail:  {detail}\n".encode("utf-8"))
    return outcome, detail


def run_one(index: int, mutant: Mutant, args, root: Path, logs: Path,
            patterns: Patterns) -> Result:
    path = root / mutant.file
    original = path.read_bytes()
    digest = sha(original)
    pattern, starts = locate(original, mutant.find)
    if mutant.occurrence:
        if len(starts) < mutant.occurrence:
            return Result(mutant, SKIPPED, skip_reason(original, starts, mutant.occurrence))
        start = starts[mutant.occurrence - 1]
    elif len(starts) != 1:
        return Result(mutant, SKIPPED, skip_reason(original, starts))
    else:
        start = starts[0]
    mutated, line = mutate(original, pattern, start, mutant.replace)

    command = command_for(args, mutant.test)
    name = f"{index:02d}-{safe(mutant.id)}"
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
            leave_marker(path, mutant, digest, original)
            try:
                path.write_bytes(mutated)
            except OSError as error:
                raise RunError(f"cannot write mutant {mutant.id!r} into {mutant.file}: "
                               f"{error}")
        if held.pending:
            raise KeyboardInterrupt
        if sha(path.read_bytes()) != sha(mutated):
            raise RunError(f"mutant {mutant.id!r} did not land in {mutant.file}")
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
        clear_marker(path)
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


def message_of(lines: list[str], failed: list, patterns: Patterns) -> str:
    """The first failed test's message: by --message, from its own line up to the next
    failed test, or else as `dotnet test` writes it, past "Error Message:"."""
    number = failed[0][0]
    if patterns.message is None:
        return first_assertion(lines, number + 1, patterns.failed)
    end = failed[1][0] if len(failed) > 1 else len(lines)
    for line in lines[number:end]:
        match = patterns.message.search(line)
        if match:
            return (next((g for g in match.groups() if g), None) or match.group(0)).strip()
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
    # KILLED needs a failing test by name: a row that names none shows nothing failing, and
    # a failing build is no evidence about any test. No outcome rests on the exit code
    # alone, since a launcher may not pass it on: a 0 is said here, and below it can only
    # turn a pass into BUILD FAILED.
    if failed:
        number, name = failed[0]
        assertion = message_of(lines, failed, patterns)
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
    passed = first_line(lines, patterns.passed)
    if passed is not None:
        if code == 0:
            return SURVIVED, f"nothing failed: {passed.strip()}", []
        return BUILD_FAILED, f"exit {code}, though a line says the tests passed: " \
                             f"{passed.strip()}", []
    hint = first_line(lines, ERROR) or next((l for l in reversed(lines) if l.strip()), "")
    return BUILD_FAILED, f"exit {code}, no failing test named, and no line saying the " \
                         f"tests passed" + (f": {shorten(hint.strip())}" if hint.strip() else ""), []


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
    p.add_argument("--passed", default=PASSED,
                   help="regex for a line saying the tests ran and none failed")
    p.add_argument("--failed", default=FAILED,
                   help="regex for a line naming a failed test; its first group is the name")
    p.add_argument("--none", default=NONE, help="regex for a line meaning no test ran")
    p.add_argument("--message", default=None,
                   help="regex for a line holding a failed test's message, searched from "
                        "the failed test's line on; its first group is the message "
                        "(default: the line after `dotnet test`'s \"Error Message:\")")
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
        try:
            logs = (Path(args.logs).resolve() if args.logs
                    else Path(tempfile.mkdtemp(prefix="mutants-")))
            logs.mkdir(parents=True, exist_ok=True)
            (logs / "table.md").write_text("", encoding="utf-8")
        except OSError as error:
            raise Refusal(f"cannot write the logs in {args.logs or 'a temporary folder'}: "
                          f"{error}")
    except Refusal as refusal:
        say(f"mutants: not started: {refusal}", sys.stderr)
        return 2
    say(f"mutants: {len(mutants)} to run one at a time; logs in {logs}", sys.stderr)

    rows: list[Result | None] = [
        Result(m, NOT_RUN, m.not_run, declared=True) if m.not_run else None for m in mutants]
    tests = list(dict.fromkeys(m.test for m in mutants if not m.not_run))
    note, code, current, how = "", None, None, ""
    saved = install_stops()
    try:
        failing = {}
        for index, test in enumerate(tests, 1):
            say(f"[baseline {index}/{len(tests)}] {test or 'the command'} on the committed "
                f"code", sys.stderr)
            outcome, detail = baseline(index, test, args, logs, patterns)
            say(f"    {outcome}: {detail}", sys.stderr)
            if outcome != SURVIVED:
                failing[test] = f"its test does not pass on the committed code: " \
                                f"{outcome}: {detail}"
        for index, mutant in enumerate(mutants, 1):
            if rows[index - 1] is not None:
                continue
            if mutant.test in failing:
                rows[index - 1] = Result(mutant, NOT_RUN, failing[mutant.test])
                continue
            current = index - 1
            say(f"[{index}/{len(mutants)}] {mutant.id}: {mutant.file}"
                + (f", {mutant.test}" if mutant.test else ""), sys.stderr)
            rows[current] = run_one(index, mutant, args, root, logs, patterns)
            say(f"    {progress(rows[current])}", sys.stderr)
            current = None
    except KeyboardInterrupt:
        code, how = 130, "interrupted while it ran; its file was put back"
        note = "Interrupted. No file is left mutated: each restore was proved by SHA-256."
    except RestoreFailed as failure:
        code, how = 3, "stopped: its file could not be proved restored"
        note = f"STOPPED: {failure}"
    except RunError as error:
        code, how = 2, f"stopped: {error}"
        note = (f"STOPPED: {error}. No file is left mutated: each restore was proved by "
                f"SHA-256.")
    except Exception:
        code, how = 2, "stopped by an error while it ran; its file was put back"
        note = ("An error stopped the run. No file is left mutated: each restore was "
                "proved by SHA-256.\n" + traceback.format_exc())
    finally:
        for stop, handler in saved.items():
            signal.signal(stop, signal.SIG_DFL if handler is None else handler)
    for number, mutant in enumerate(mutants):
        if rows[number] is None:
            rows[number] = Result(mutant, NOT_RUN, how if number == current
                                  else "the run stopped before it")
    results = [r for r in rows if r is not None]
    if code is None:
        code = 0 if all(r.outcome == KILLED or r.declared for r in results) else 1

    report = table(results)
    (logs / "table.md").write_text(report + "\n", encoding="utf-8")
    counts = collections.Counter(r.outcome for r in results)
    tally = ", ".join(f"{counts[o]} {o}" for o in OUTCOMES if counts[o])
    say(f"{report}\n\n{tally}. Logs: {logs}", sys.stdout)
    if note:
        say(note.strip(), sys.stdout)
    return code


if __name__ == "__main__":
    sys.exit(main())
