r"""The mutant runner beside the `mbi-review` skill, held to what it promises (#38).

WHY THIS FILE EXISTS. Sessions wrote the fail-first loop by hand at least six times in one
week, and it went wrong in the ways these tests name: CRLF working copies, where every
multi-line mutant had to spell \r\n; a `dotnet test` that ran nothing and read as a
survivor; a driver that kept only the verdict and had to run again to learn which test
failed. A runner that every project now shares must not be wrong in any of them.

Each test builds a tiny project in a temporary folder and commits it to git. Its test
command is a stand-in for `dotnet test`: it prints what VSTest printed for a real xUnit
project, and it keeps a copy of the source each run was given, so a test can tell exactly
what every run saw.
"""
from __future__ import annotations

import _thread
import importlib.util
import json
import os
import pathlib
import re
import signal
import stat
import subprocess
import sys
import threading
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
RUNNER = ROOT / "skills" / "mbi-review" / "mutants.py"


def _load_runner():
    """The runner as a module. No bytecode is written: its folder is a live skill folder."""
    spec = importlib.util.spec_from_file_location("mutants", RUNNER)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module   # dataclasses look their module up by name
    saved, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    try:
        spec.loader.exec_module(module)
    finally:
        sys.dont_write_bytecode = saved
    return module


mutants = _load_runner()

ADD, TWICE, ECHO = "Calc.Tests.AddTests", "Calc.Tests.TwiceTests", "Calc.Tests.EchoTests"

# As Visual Studio saves a C# file: a BOM and CRLF. No newline at the end, so that a
# restore that adds or drops one is caught too.
SOURCE = ("\ufeffnamespace Calc;\r\n\r\npublic static class Arith\r\n{\r\n"
          "    public static int Add(int a, int b)\r\n    {\r\n        return a + b;\r\n    }\r\n"
          "\r\n    public static int Twice(int a)\r\n    {\r\n        return a * 2;\r\n    }\r\n"
          "\r\n    public static int Echo(int a)\r\n    {\r\n        return a;\r\n    }\r\n"
          "}").encode("utf-8")

# MEASURED on 2026-12-12: `dotnet test` from the .NET SDK 10.0.401, xunit 2.9.2 and
# Microsoft.NET.Test.Sdk 17.12.0, output redirected to a file. The lines below are its
# lines, with the folders cut. AddTests passes on `return a + b;` and fails on anything
# else; TwiceTests passes whatever Twice returns, the weak test a mutant exists to expose;
# EchoTests hangs, with a grandchild that grows a file while it lives.
FAKE = r'''"""A stand-in for `dotnet test`."""
import os
import pathlib
import re
import stat
import subprocess
import sys
import time

HERE = pathlib.Path(__file__).resolve().parent
MARKS = HERE / "marks"
SUMMARY = ("{0}!  - Failed:     {1}, Passed:     {2}, Skipped:     0, Total:     {3}, "
           "Duration: 59 ms - Calc.Tests.dll (net10.0)")
FAILURES = """\
[xUnit.net 00:00:00.22]     Calc.Tests.AddTests.Adds_two_numbers [FAIL]
[xUnit.net 00:00:00.23]     Calc.Tests.AddTests.Adds_zero(a: 2, b: 0, sum: 2) [FAIL]
  Failed Calc.Tests.AddTests.Adds_two_numbers [56 ms]
  Error Message:
   Assert.Equal() Failure: Values differ
Expected: 3
Actual:   -1
  Stack Trace:
     at Calc.Tests.AddTests.Adds_two_numbers() in Tests.cs:line 6
  Failed Calc.Tests.AddTests.Adds_zero(a: 2, b: 0, sum: 2) [< 1 ms]
  Error Message:
   Assert.Equal() Failure: Values differ
Expected: 2
Actual:   2
  Stack Trace:
     at Calc.Tests.AddTests.Adds_zero(Int32 a, Int32 b, Int32 sum) in Tests.cs:line 10
"""


def tick(path):
    end = time.monotonic() + 20
    with open(path, "ab", buffering=0) as grows:
        while time.monotonic() < end:
            grows.write(b".")
            time.sleep(0.05)


def main():
    if sys.argv[1] == "--tick":
        tick(sys.argv[2])
        return 0
    test = sys.argv[1]
    source = (HERE / "proj" / "src" / "Math.cs").read_bytes()
    MARKS.mkdir(exist_ok=True)
    runs = len(list(MARKS.glob("run-*")))
    (MARKS / f"run-{runs:02d}-{test}").write_bytes(source)
    print("  Calc -> Calc.dll")
    if b"#error" in source:
        print(r"C:\src\Calc\Math.cs(12,9): error CS1029: #error: 'mutant' [C:\src\Calc\Calc.csproj]")
        return 1
    print("  Calc.Tests -> Calc.Tests.dll")
    print("Test run for Calc.Tests.dll (.NETCoreApp,Version=v10.0)")
    print("A total of 1 test files matched the specified pattern.")
    sys.stdout.flush()
    if test == "Calc.Tests.AddTests":
        if b"return a + b;" in source:
            print(SUMMARY.format("Passed", 0, 2, 2))
            return 0
        print(FAILURES)
        print(SUMMARY.format("Failed", 2, 0, 2))
        return 1
    if test == "Calc.Tests.TwiceTests":
        print(SUMMARY.format("Passed", 0, 1, 1))
        return 0
    if test in ("Calc.Tests.EchoTests", "Calc.Tests.HangsTests"):
        if test == "Calc.Tests.EchoTests" and b"        return a;" in source:
            print(SUMMARY.format("Passed", 0, 1, 1))
            return 0
        ticks = MARKS / "ticks"
        subprocess.Popen([sys.executable, __file__, "--tick", str(ticks)])
        deadline = time.monotonic() + 20
        while not (ticks.exists() and ticks.stat().st_size):
            if time.monotonic() > deadline:
                return 3
            time.sleep(0.02)
        (MARKS / "started").write_bytes(b"")
        time.sleep(60)
        return 0
    if test == "Calc.Tests.ZeroTests":
        print("Total tests: 0")
        return 0
    if test == "Calc.Tests.LocksTests":
        if b"return a + b;" not in source:
            os.chmod(HERE / "proj" / "src" / "Math.cs", stat.S_IREAD)
        print(SUMMARY.format("Passed", 0, 1, 1))
        return 0
    if test == "Silent":
        return 0
    if test == "Calc.Tests.BrokenTests":
        print(FAILURES)
        print(SUMMARY.format("Failed", 2, 0, 2))
        return 1
    print(f"No test matches the given testcase filter `FullyQualifiedName~{test}` in "
          r"C:\src\Calc.Tests\bin\Debug\net10.0\Calc.Tests.dll")
    return 0


sys.exit(main())
'''

LAUNCHER = r'''import pathlib
import subprocess
import sys

pathlib.Path(__file__).with_name("launched").write_text(" ".join(sys.argv[1:]))
code = subprocess.call(sys.argv[1:])
sys.exit(PASSES_IT_ON and code)
'''


def git(cwd: pathlib.Path, *args: str) -> None:
    subprocess.run(["git", "-c", "user.name=test", "-c", "user.email=test@invalid",
                    "-c", "commit.gpgsign=false", *args],
                   cwd=cwd, check=True, capture_output=True)


def mutant(id: str, find: str, replace: str, test: str, file: str = "src/Math.cs") -> dict:
    return {"id": id, "file": file, "find": find, "replace": replace, "test": test}


def with_mutant(item: dict) -> bytes:
    """The source with this one mutant in it, as a run of it must be given."""
    return SOURCE.replace(item["find"].encode("utf-8"), item["replace"].encode("utf-8"))


ADD_MINUS = mutant("add-minus", "return a + b;", "return a - b;", ADD)
TWICE_PLUS = mutant("twice-plus", "return a * 2;", "return a + 2;", TWICE)
TWICE_BREAKS = mutant("twice-breaks", "return a * 2;", "#error mutant", TWICE)
ECHO_NEGATES = mutant("echo-negates", "return a;", "return -a;", ECHO)


class Project:
    """A tiny project, committed to git, whose test command is the stand-in above."""

    def __init__(self, base: pathlib.Path):
        self.base = base
        self.root = base / "proj"
        self.source = self.root / "src" / "Math.cs"
        self.marks = base / "marks"
        self.logs = base / "logs"
        self.fake = base / "fake_dotnet_test.py"
        self.cmd = f'"{sys.executable}" "{self.fake}" {{test}}'
        self.source.parent.mkdir(parents=True)
        self.source.write_bytes(SOURCE)
        self.fake.write_text(FAKE, encoding="utf-8")
        git(self.root, "init", "-q")
        git(self.root, "config", "core.autocrlf", "false")
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "the code under test")

    def write(self, *items: dict) -> pathlib.Path:
        file = self.base / "mutants.json"
        file.write_text(json.dumps(list(items)), encoding="utf-8")
        return file

    def run(self, *items: dict, extra: list[str] = ()) -> int:
        return mutants.main([str(self.write(*items)), "--cmd", self.cmd, "--root",
                             str(self.root), "--logs", str(self.logs), *extra])

    def runs(self) -> list[tuple[str, bytes]]:
        """Each run of the test command, in order: its test, and the source it was given."""
        return [(p.name.split("-", 2)[2], p.read_bytes())
                for p in sorted(self.marks.glob("run-*"))]

    def seen(self) -> list[tuple[str, bytes]]:
        """The runs given a mutant: every run but the baselines on the committed code."""
        return [(test, given) for test, given in self.runs() if given != SOURCE]

    def baselines(self) -> list[str]:
        return [test for test, given in self.runs() if given == SOURCE]

    def rows(self) -> dict[str, list[str]]:
        """The table's rows by mutant: file, test, outcome, what failed."""
        lines = (self.logs / "table.md").read_text(encoding="utf-8").splitlines()[2:]
        return {cells[0]: cells[1:]
                for cells in (line.strip("| ").split(" | ") for line in lines)}

    def ticking(self) -> bool:
        """Whether the hanging run's grandchild is still alive: its file still grows."""
        ticks = self.marks / "ticks"
        time.sleep(0.3)
        size = ticks.stat().st_size
        time.sleep(0.7)
        return ticks.stat().st_size > size


@pytest.fixture
def project(tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch) -> Project:
    monkeypatch.setattr(mutants, "MARKERS", tmp_path / "markers")
    return Project(tmp_path)


def test_a_find_that_does_not_occur_exactly_once_is_skipped_and_the_file_never_touched(
        project: Project):
    """Replacing the first of three `return a` mutates a line nobody named. A find that
    is not there at all names a mutant that never ran. Either way: no write, no run."""
    before = project.source.stat().st_mtime_ns
    code = project.run(mutant("nowhere", "return a / b;", "return a * b;", ADD),
                       mutant("three-places", "return a", "return -a", ADD))
    assert code == 1
    rows = project.rows()
    assert rows["nowhere"][2:] == ["SKIPPED", "find occurs 0 times"]
    assert rows["three-places"][2:] == ["SKIPPED", "find occurs 3 times, at lines 7, 12, 17: "
                                                   "give a longer find, or its occurrence"]
    assert project.source.read_bytes() == SOURCE
    assert project.source.stat().st_mtime_ns == before, "a skipped mutant wrote the file"
    assert project.seen() == [], "a skipped mutant ran the tests"


@pytest.mark.parametrize("eol", ["\n", "\r\n"], ids=["written-lf", "written-crlf"])
def test_a_find_across_lines_matches_a_crlf_file_and_the_mutant_keeps_crlf(
        project: Project, eol: str):
    r"""HAPPENED (#38): the working copies are CRLF, so every hand-written multi-line mutant
    had to spell \r\n. Written either way, it matches here."""
    find = eol.join(["    {", "        return a + b;", "    }"])
    replace = eol.join(["    {", "        var sum = a + b;", "        return sum + 1;", "    }"])
    assert project.run(mutant("two-lines", find, replace, ADD)) == 0
    assert project.rows()["two-lines"][2] == "KILLED"
    [(_, given)] = project.seen()
    crlf = SOURCE.replace(b"    {\r\n        return a + b;\r\n    }",
                          b"    {\r\n        var sum = a + b;\r\n        return sum + 1;\r\n    }")
    assert crlf != SOURCE
    assert given == crlf, "the run was not given the mutant in the file's own CRLF"
    assert project.source.read_bytes() == SOURCE


@pytest.mark.parametrize("item, outcome", [(ADD_MINUS, "KILLED"), (TWICE_PLUS, "SURVIVED"),
                                           (TWICE_BREAKS, "BUILD FAILED")],
                         ids=["killed", "survived", "build-failed"])
def test_the_file_comes_back_byte_for_byte(project: Project, item: dict, outcome: str):
    project.run(item)
    assert project.rows()[item["id"]][2] == outcome
    [(_, given)] = project.seen()
    assert given == with_mutant(item), "the run was not given the mutant"
    assert project.source.read_bytes() == SOURCE


def test_each_mutant_runs_alone_on_the_original_and_in_order(project: Project):
    """The second run is given the original with its own mutant and no trace of the first,
    which is what proves the first was put back before it started."""
    project.run(ADD_MINUS, TWICE_PLUS)
    assert project.baselines() == [ADD, TWICE], "each test runs once on the committed code first"
    assert project.seen() == [(ADD, with_mutant(ADD_MINUS)), (TWICE, with_mutant(TWICE_PLUS))]
    assert project.source.read_bytes() == SOURCE


def test_a_run_past_its_timeout_is_killed_with_its_whole_tree_and_the_file_comes_back(
        project: Project):
    """A mutant of UI code can open a modal dialog that holds the test host until someone
    answers it. Killing only the shell leaves that host, and its dialog, behind."""
    assert project.run(ECHO_NEGATES, extra=["--timeout", "4"]) == 1
    assert (project.marks / "started").exists(), (
        "the stand-in never reached its hang, so this timeout proved nothing")
    assert project.rows()["echo-negates"][2:] == ["TIMEOUT", "killed after 4 s"]
    assert project.source.read_bytes() == SOURCE
    assert not project.ticking(), "a process the test command started outlived the kill"


def test_an_interrupted_run_puts_the_file_back_and_runs_nothing_more(
        project: Project, capsys: pytest.CaptureFixture):
    """Ctrl+C in the middle of a run arrives as KeyboardInterrupt in the main thread."""
    started = project.marks / "started"

    def interrupt():
        deadline = time.monotonic() + 30
        while not started.exists():
            if time.monotonic() > deadline:
                return
            time.sleep(0.02)
        _thread.interrupt_main()

    threading.Thread(target=interrupt, daemon=True).start()
    code = project.run(ECHO_NEGATES, ADD_MINUS, extra=["--timeout", "60"])
    assert code == 130
    assert project.source.read_bytes() == SOURCE
    assert [test for test, _ in project.seen()] == [ECHO], "the run went on past Ctrl+C"
    assert not project.ticking(), "a process the test command started outlived Ctrl+C"
    rows = project.rows()
    assert rows["echo-negates"][2:] == ["NOT RUN", "interrupted while it ran; its file was put back"]
    assert rows["add-minus"][2:] == ["NOT RUN", "the run stopped before it"]


@pytest.mark.skipif(os.name == "nt", reason="SIGTERM from another process is POSIX")
def test_a_terminated_run_puts_the_file_back(project: Project):
    """A runner stopped by SIGTERM, as a CI job or a shell's timeout stops it, restores on
    the way out."""
    proc = subprocess.Popen(
        [sys.executable, "-B", str(RUNNER), str(project.write(ECHO_NEGATES)), "--cmd",
         project.cmd, "--root", str(project.root), "--logs", str(project.logs),
         "--timeout", "60"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    deadline = time.monotonic() + 30
    while not (project.marks / "started").exists():
        assert proc.poll() is None and time.monotonic() < deadline, "the hang never started"
        time.sleep(0.02)
    proc.send_signal(signal.SIGTERM)
    _, err = proc.communicate(timeout=60)
    assert proc.returncode == 130, err
    assert project.source.read_bytes() == SOURCE
    assert not project.ticking()


@pytest.mark.skipif(getattr(os, "geteuid", lambda: 1)() == 0,
                    reason="root writes a read-only file, so nothing here can refuse it")
def test_a_restore_that_cannot_be_proved_stops_the_whole_run(
        project: Project, capsys: pytest.CaptureFixture, monkeypatch: pytest.MonkeyPatch):
    """The test command leaves the file read-only with the mutant in it, so no write back
    can succeed. The next mutant would run on top of this one; the run stops instead, and
    says where the original bytes are."""
    monkeypatch.setattr(mutants, "PAUSES", (0.01,))
    locks = mutant("add-minus", "return a + b;", "return a - b;", "Calc.Tests.LocksTests")
    try:
        assert project.run(locks, TWICE_PLUS) == 3
    finally:
        os.chmod(project.source, stat.S_IREAD | stat.S_IWRITE)
    out = capsys.readouterr().out
    assert "STOPPED: the restore of src/Math.cs could not be proved" in out
    assert project.rows()["twice-plus"][2:] == ["NOT RUN", "the run stopped before it"]
    assert [test for test, _ in project.seen()] == ["Calc.Tests.LocksTests"]
    assert (project.logs / "01-add-minus.original").read_bytes() == SOURCE
    assert project.source.read_bytes() == with_mutant(locks)
    # The marker stays, so the next run, --allow-dirty or not, refuses the mutated file.
    assert project.run(TWICE_PLUS, extra=["--allow-dirty"]) == 2
    err = capsys.readouterr().err
    assert "may still hold mutant 'add-minus'" in err and "--allow-dirty does not" in err
    assert project.source.read_bytes() == with_mutant(locks)
    # Put back by hand, the file matches its marker, which then goes, though nothing is written.
    project.source.write_bytes(SOURCE)
    assert project.run(mutant("nowhere", "return a / b;", "return a * b;", TWICE)) == 1
    assert list((project.base / "markers").iterdir()) == []


@pytest.mark.parametrize("test, detail", [
    ("Calc.Tests.NoSuchTests", "NO TESTS RAN: No test matches the given testcase filter "
                               "`FullyQualifiedName~Calc.Tests.NoSuchTests` in Calc.Tests.dll"),
    ("Calc.Tests.ZeroTests", "NO TESTS RAN: Total tests: 0"),
    ("Silent", "BUILD FAILED: exit 0, no failing test named, and no line saying the tests "
               "passed"),
    ("Calc.Tests.BrokenTests", "KILLED: Calc.Tests.AddTests.Adds_two_numbers: "
                               "Assert.Equal() Failure: Values differ (+1 more)"),
], ids=["no-test-matches", "total-tests-0", "no-summary", "fails-already"])
def test_a_test_that_does_not_pass_on_the_committed_code_runs_no_mutant(
        project: Project, test: str, detail: str):
    """MEASURED (#38): `dotnet test` exits 0 when its filter matches no test. And a test that
    already fails would read every mutant as KILLED. Either way the baseline says so first."""
    assert project.run(mutant("add-minus", "return a + b;", "return a - b;", test)) == 1
    assert project.rows()["add-minus"][2:] == [
        "NOT RUN", mutants.cell(f"its test does not pass on the committed code: {detail}")]
    assert project.baselines() == [test] and project.seen() == [], "a mutant ran"
    assert project.source.read_bytes() == SOURCE


def test_a_row_names_the_mutant_its_file_and_filter_and_what_failed_first(
        project: Project, capsys: pytest.CaptureFixture):
    """HAPPENED (#38): a driver kept only KILLED or SURVIVED and had to run again to learn
    which test failed. The row carries the first failing test and its first assertion."""
    assert project.run(ADD_MINUS) == 0
    out = capsys.readouterr().out
    assert ("| mutant | file | test | outcome | what failed |\n"
            "|---|---|---|---|---|\n"
            "| add-minus | src/Math.cs | Calc.Tests.AddTests | KILLED | "
            "Calc.Tests.AddTests.Adds_two_numbers: Assert.Equal() Failure: Values differ "
            "(+1 more) |\n") in out
    assert f"Logs: {project.logs.resolve()}" in out
    log = (project.logs / "01-add-minus.log").read_text(encoding="utf-8")
    assert "Expected: 3" in log and "Adds_zero(a: 2, b: 0, sum: 2)" in log


def test_a_file_with_uncommitted_changes_stops_the_run_unless_allowed(
        project: Project, capsys: pytest.CaptureFixture):
    """The restore writes back what it read. Only a committed file makes that the committed
    text, and leaves git able to give it back if the runner itself is killed."""
    project.source.write_bytes(SOURCE + b"\r\n// an edit nobody committed")
    edited = project.source.read_bytes()
    assert project.run(ADD_MINUS) == 2
    assert "is not committed" in capsys.readouterr().err
    assert project.source.read_bytes() == edited and project.seen() == []
    assert project.run(ADD_MINUS, extra=["--allow-dirty"]) == 0
    assert project.source.read_bytes() == edited


@pytest.mark.parametrize("passes_it_on, ends", [
    (True, "(+1 more)"), (False, "(+1 more) (yet the command exited 0)"),
], ids=["passes-the-exit-code-on", "exits-0-whatever-ran"])
def test_the_launcher_goes_before_the_command(project: Project, passes_it_on: bool, ends: str):
    """A project whose UI mutants must run on a desktop of their own names a launcher. One
    that does not pass the exit code on still gives KILLED, from the failing test named."""
    launcher = project.base / "launcher.py"
    launcher.write_text(LAUNCHER.replace("PASSES_IT_ON", str(passes_it_on)), encoding="utf-8")
    code = project.run(ADD_MINUS, TWICE_BREAKS,
                       extra=["--launcher", f'"{sys.executable}" "{launcher}"'])
    assert code == 1
    assert (project.base / "launched").read_text().endswith(TWICE)
    rows = project.rows()
    outcome, detail = rows["add-minus"][2:]
    assert outcome == "KILLED" and detail.endswith(ends)
    # A build that breaks reads BUILD FAILED whether or not its exit code came through.
    outcome, detail = rows["twice-breaks"][2:]
    assert outcome == "BUILD FAILED", detail


@pytest.mark.parametrize("items, says", [
    ([mutant("gone", "x", "y", ADD, file="src/Gone.cs")], "is not a file"),
    ([{"id": "no-test", "file": "src/Math.cs", "find": "return a + b;", "replace": "-"}],
     "has no test"),
    ([mutant("same", "return a + b;", "return a + b;", ADD)], "changes nothing"),
    ([ADD_MINUS, dict(TWICE_PLUS, id="add-minus")], "two mutants are named"),
], ids=["no-such-file", "no-test-for-the-filter", "changes-nothing", "same-id-twice"])
def test_a_mutants_file_that_cannot_be_run_as_written_never_starts(
        project: Project, capsys: pytest.CaptureFixture, items: list, says: str):
    assert project.run(*items) == 2
    assert says in capsys.readouterr().err
    assert project.source.read_bytes() == SOURCE and project.seen() == []


def test_it_runs_as_a_script_and_keeps_its_logs_in_a_new_temporary_folder(project: Project):
    """`python mutants.py ...` as the skill says to run it, reading a mutants file that
    PowerShell 5.1 wrote with a BOM."""
    file = project.base / "mutants.json"
    file.write_bytes(b"\xef\xbb\xbf" + json.dumps([ADD_MINUS]).encode("utf-8"))
    temp = project.base / "temp"
    temp.mkdir()
    r = subprocess.run(
        [sys.executable, "-B", str(RUNNER), str(file), "--cmd", project.cmd, "--root",
         str(project.root)], capture_output=True, text=True, timeout=120,
        env=dict(os.environ, TMP=str(temp), TEMP=str(temp), TMPDIR=str(temp)))
    assert r.returncode == 0, r.stdout + r.stderr
    [logs] = [p for p in temp.glob("mutants-*") if p.name != "mutants-markers"]
    assert logs.name in r.stdout and (logs / "01-add-minus.log").is_file()
    assert list((temp / "mutants-markers").iterdir()) == [], "a marker outlived its restore"
    assert "| add-minus | src/Math.cs | Calc.Tests.AddTests | KILLED |" in r.stdout
    assert project.source.read_bytes() == SOURCE


# ------------------------------------------------- added at #62's gate, one per rule it named


def test_a_mutant_that_says_why_it_is_not_run_is_never_written_and_its_row_says_why(
        project: Project):
    """#45: a mutant that would raise a window on the owner's desktop is listed, not run."""
    window = {"id": "raises-a-window", "file": "src/Math.cs", "find": "return a * 2;",
              "replace": "return a + 2;", "not_run": "it opens a dialog on the owner's desktop"}
    assert project.run(ADD_MINUS, window) == 0
    assert project.rows()["raises-a-window"][2:] == [
        "NOT RUN", "it opens a dialog on the owner's desktop"]
    assert project.baselines() == [ADD] and project.seen() == [(ADD, with_mutant(ADD_MINUS))]


@pytest.mark.parametrize("occurrence, outcome", [
    (2, ["SURVIVED", None]),
    (4, ["SKIPPED", "find occurs 3 times, at lines 7, 12, 17: there is no occurrence 4"]),
], ids=["the-second", "past-the-last"])
def test_an_occurrence_picks_one_of_several(project: Project, occurrence: int, outcome: list):
    """#38's comment: a guard written twice is mutated at the one the test is for."""
    item = dict(mutant("second", "return a", "return -a", TWICE), occurrence=occurrence)
    assert project.run(item) == 1
    got = project.rows()["second"][2:]
    assert got[0] == outcome[0] and (outcome[1] is None or got[1] == outcome[1])
    if occurrence == 2:
        [(_, given)] = project.seen()
        assert given == SOURCE.replace(b"return a * 2;", b"return -a * 2;")
    assert project.source.read_bytes() == SOURCE


@pytest.mark.skipif(getattr(os, "geteuid", lambda: 1)() == 0,
                    reason="root writes a read-only file, so nothing here can refuse it")
def test_a_file_the_mutant_cannot_be_written_into_stops_the_run_and_says_why(
        project: Project, capsys: pytest.CaptureFixture, monkeypatch: pytest.MonkeyPatch):
    """The file never changed, so nothing is wrong with its restore: the cause is the write."""
    monkeypatch.setattr(mutants, "PAUSES", (0.01,))
    os.chmod(project.source, stat.S_IREAD)
    try:
        assert project.run(ADD_MINUS, TWICE_PLUS) == 2
    finally:
        os.chmod(project.source, stat.S_IREAD | stat.S_IWRITE)
    out = capsys.readouterr().out
    assert "STOPPED: cannot write mutant 'add-minus' into src/Math.cs" in out
    assert "could not be proved" not in out
    assert project.rows()["twice-plus"][2:] == ["NOT RUN", "the run stopped before it"]
    assert project.source.read_bytes() == SOURCE and project.seen() == []
    assert list((project.base / "markers").iterdir()) == [], "the marker outlived the restore"


def test_a_mutant_that_does_not_land_stops_the_run(
        project: Project, capsys: pytest.CaptureFixture, monkeypatch: pytest.MonkeyPatch):
    """A write that reports success and leaves the old bytes, as a sync tool may."""
    write = pathlib.Path.write_bytes
    monkeypatch.setattr(pathlib.Path, "write_bytes", lambda self, data: (
        len(data) if self == project.source and data != SOURCE else write(self, data)))
    assert project.run(ADD_MINUS) == 2
    assert "STOPPED: mutant 'add-minus' did not land in src/Math.cs" in capsys.readouterr().out
    assert project.source.read_bytes() == SOURCE and project.seen() == []


@pytest.mark.parametrize("during", ["the-write", "the-restore"])
def test_ctrl_c_while_a_file_is_written_waits_for_the_write_then_stops(
        project: Project, monkeypatch: pytest.MonkeyPatch, during: str):
    """Ctrl+C held while the mutant goes in, or the original goes back, then honoured."""
    write = pathlib.Path.write_bytes

    def interrupted(self, data):
        if self == project.source and (data == SOURCE) == (during == "the-restore"):
            signal.raise_signal(signal.SIGINT)
        return write(self, data)

    monkeypatch.setattr(pathlib.Path, "write_bytes", interrupted)
    assert project.run(ADD_MINUS, TWICE_PLUS) == 130
    assert project.source.read_bytes() == SOURCE
    ran = [test for test, _ in project.seen()]
    assert ran == ([] if during == "the-write" else [ADD]), "the run went on past Ctrl+C"


@pytest.mark.parametrize("taken", ["a-file", "a-table-that-is-a-folder"])
def test_a_log_folder_that_cannot_be_written_stops_the_run_before_any_mutant(
        project: Project, capsys: pytest.CaptureFixture, taken: str):
    if taken == "a-file":
        taken = project.base / "a-file"
        taken.write_text("not a folder")
    else:
        taken = project.base / "logs-taken"
        (taken / "table.md").mkdir(parents=True)
    code = mutants.main([str(project.write(ADD_MINUS)), "--cmd", project.cmd, "--root",
                         str(project.root), "--logs", str(taken)])
    assert code == 2
    assert "not started: cannot write the logs" in capsys.readouterr().err
    assert project.source.read_bytes() == SOURCE and project.runs() == []


@pytest.mark.parametrize("setup, items, extra, says", [
    (None, [dict(ADD_MINUS, nots_run="typo")], [], "does not know: nots_run"),
    (None, [dict(ADD_MINUS, occurrence=0)], [], "`occurrence` is not a whole number"),
    (None, [dict(ADD_MINUS, occurrence=True)], [], "`occurrence` is not a whole number"),
    (None, [dict(ADD_MINUS, not_run=" ")], [], "`not_run` must say why"),
    (None, [dict(ADD_MINUS, id=" ")], [], "has an empty id"),
    (None, [dict(ADD_MINUS, find="")], [], "has an empty find"),
    (None, [dict(ADD_MINUS, test=3)], [], "`test` is not a string"),
    (None, [], [], "at least one mutant"),
    (None, [ADD_MINUS], ["--timeout", "0"], "--timeout must be more than 0"),
    ("ignored", [mutant("ignored", "x", "y", ADD, file="src/Ignored.cs")], [],
     "is not committed"),
    ("no-git", [ADD_MINUS], [], "cannot ask git"),
], ids=["unknown-key", "occurrence-0", "occurrence-bool", "not-run-empty", "empty-id",
        "empty-find", "test-not-a-string", "empty-list", "timeout-0", "gitignored", "no-git"])
def test_a_run_that_cannot_be_trusted_never_starts(
        project: Project, capsys: pytest.CaptureFixture, setup, items: list, extra: list,
        says: str):
    if setup == "ignored":
        (project.root / ".gitignore").write_text("src/Ignored.cs\n")
        git(project.root, "add", ".gitignore")
        git(project.root, "commit", "-q", "-m", "ignore")
        (project.root / "src" / "Ignored.cs").write_text("x")
    if setup == "no-git":
        import shutil
        shutil.rmtree(project.root / ".git", onerror=lambda f, p, e: (os.chmod(p, 0o700), f(p)))
    file = project.base / "mutants.json"
    file.write_text(json.dumps(items), encoding="utf-8")
    code = mutants.main([str(file), "--cmd", project.cmd, "--root", str(project.root),
                         "--logs", str(project.logs), *extra])
    assert code == 2
    assert says in capsys.readouterr().err
    assert project.source.read_bytes() == SOURCE and project.runs() == []


def test_a_test_named_with_no_place_for_it_in_the_command_never_starts(
        project: Project, capsys: pytest.CaptureFixture):
    code = mutants.main([str(project.write(ADD_MINUS)), "--cmd", project.cmd.replace(
        "{test}", ADD), "--root", str(project.root), "--logs", str(project.logs)])
    assert code == 2 and "--cmd has no {test}" in capsys.readouterr().err


def test_locate_counts_overlaps_and_a_crlf_break_once():
    _, starts = mutants.locate(b"aaa", "aa")
    assert starts == [0, 1], "an overlapping occurrence was not counted"
    _, starts = mutants.locate(b"x\r\ny", "\ny")
    assert starts == [1], "a find that starts with a line break matched twice in CRLF"


def test_a_one_line_find_replaced_by_several_lines_takes_the_files_crlf():
    data = b"a\r\nb\r\nc"
    pattern, [start] = mutants.locate(data, "b")
    assert mutants.mutate(data, pattern, start, "b1\nb2") == (b"a\r\nb1\r\nb2\r\nc", 2)


def test_put_back_is_false_when_the_bytes_on_disk_do_not_prove_the_digest(tmp_path, monkeypatch):
    monkeypatch.setattr(mutants, "PAUSES", (0.01,))
    p = tmp_path / "f"
    p.write_bytes(b"y")
    assert not mutants.put_back(p, b"x", mutants.sha(b"y" + b"!"))
    assert mutants.put_back(p, b"x", mutants.sha(b"x")) and p.read_bytes() == b"x"


DOTNET = mutants.Patterns(re.compile(mutants.PASSED), re.compile(mutants.FAILED),
                          re.compile(mutants.NONE))
PYTEST = mutants.Patterns(re.compile(r"^\d+ passed\b(?!.*\b(?:failed|error))"),
                          re.compile(r"^FAILED (\S+)"), re.compile(r"^no tests ran"),
                          re.compile(r"^FAILED \S+ - (.*)"))


@pytest.mark.parametrize("patterns, code, output, expected", [
    (DOTNET, 1, "Passed!  - Failed:     0, Passed:     3, Total:     3", "BUILD FAILED"),
    (DOTNET, 0, "Total tests: 3\n     Passed: 3", "BUILD FAILED"),
    (DOTNET, 0, "Test Run Successful.\nTotal tests: 3", "SURVIVED"),
    (DOTNET, 1, "  Failed to restore C:\\src\\App.csproj (in 1.2 sec).", "BUILD FAILED"),
    (DOTNET, 0, "Failed!  - Failed:     1, Passed:     2, Total:     3", "BUILD FAILED"),
    (PYTEST, 0, "ERROR tests/test_calc.py\n1 error in 0.82s", "BUILD FAILED"),
    (PYTEST, 0, "3 passed in 0.10s", "SURVIVED"),
    (PYTEST, 0, "FAILED t.py::T::a - assert -1 == 3\n1 failed in 0.35s", "KILLED"),
], ids=["passed-line-but-exit-1", "total-tests-is-not-a-pass", "normal-verbosity-pass",
        "failed-to-restore-is-no-test", "failed-summary-no-name", "pytest-collection-error",
        "pytest-pass", "pytest-killed"])
def test_no_outcome_rests_on_the_exit_code_alone(patterns, code, output, expected):
    """Architecture M1 at #62's gate: under a launcher that exits 0 whatever ran, a broken
    build read SURVIVED. Only a line can make SURVIVED, and only a named test KILLED."""
    outcome, detail, _ = mutants.classify(code, False, output, patterns, 60)
    assert outcome == expected, detail


def test_the_message_pattern_takes_the_assertion_from_another_runner():
    """Architecture S2 at #62's gate: pytest's assertion is on the FAILED line itself."""
    output = "FAILED t.py::T::a - assert -1 == 3\nFAILED t.py::T::b - assert 0\n2 failed"
    assert mutants.classify(1, False, output, PYTEST, 60)[1] == "t.py::T::a: assert -1 == 3 (+1 more)"
    # The message is the first failed test's own: never the next one's.
    output = "FAILED t.py::T::a\nFAILED t.py::T::b - assert 0\n2 failed"
    assert mutants.classify(1, False, output, PYTEST, 60)[1] == "t.py::T::a (+1 more)"


def test_a_baseline_past_its_timeout_is_killed_with_its_whole_tree(project: Project):
    """A test that hangs on the committed code too: its mutants never run, and nothing it
    started outlives it."""
    hangs = mutant("add-minus", "return a + b;", "return a - b;", "Calc.Tests.HangsTests")
    assert project.run(hangs, extra=["--timeout", "4"]) == 1
    assert (project.marks / "started").exists(), "the baseline never reached its hang"
    assert project.rows()["add-minus"][2:] == [
        "NOT RUN", "its test does not pass on the committed code: TIMEOUT: killed after 4 s"]
    assert project.seen() == [] and project.source.read_bytes() == SOURCE
    assert not project.ticking(), "a process the baseline started outlived the kill"


def test_an_unexpected_error_while_a_mutant_runs_puts_the_file_back_and_exits_2(
        project: Project, capsys: pytest.CaptureFixture, monkeypatch: pytest.MonkeyPatch):
    def breaks(proc, timeout):
        raise ValueError("a bug in the runner")

    monkeypatch.setattr(mutants, "wait", breaks)
    monkeypatch.setattr(mutants, "baseline", lambda *a: ("SURVIVED", "nothing failed"))
    assert project.run(ADD_MINUS, TWICE_PLUS) == 2
    out = capsys.readouterr().out
    assert "An error stopped the run" in out and "a bug in the runner" in out
    assert project.rows()["twice-plus"][2:] == ["NOT RUN", "the run stopped before it"]
    assert project.source.read_bytes() == SOURCE
