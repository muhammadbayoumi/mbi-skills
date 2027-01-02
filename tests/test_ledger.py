"""Tests for skills/mbi-assign/ledger.py (#238)."""
from __future__ import annotations

import datetime
import importlib.util
import io
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills" / "mbi-assign" / "ledger.py"
HEADER = "date,pr,kind,model,effort,lines,minutes,rounds,must,should,own,result"
TODAY = datetime.date.today()


@pytest.fixture
def ledger(monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    spec = importlib.util.spec_from_file_location("ledger", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_row(ledger, **overrides):
    base = {
        "date": TODAY.isoformat(),
        "pr": "Xadd-in#12",
        "kind": "build",
        "model": "glm-5",
        "effort": "high",
        "lines": "120",
        "minutes": "15",
        "rounds": "1",
        "must": "1",
        "should": "2",
        "own": "1",
        "result": "clean",
    }
    base.update(overrides)
    return {col: base[col] for col in ledger.COLUMNS}


def row_line(ledger, row):
    return ",".join(row[col] for col in ledger.COLUMNS)


def write_ledger(path, rows=(), trailing_newline=True):
    lines = [HEADER, *rows]
    text = "\n".join(lines) + ("\n" if trailing_newline else "")
    path.write_bytes(text.encode("utf-8"))
    return path


def test_check_good_full_and_sparse_rows(ledger):
    assert ledger.check(make_row(ledger), TODAY) == []
    sparse = make_row(
        ledger,
        effort="",
        lines="",
        minutes="",
        rounds="",
        must="",
        should="",
        own="",
    )
    assert ledger.check(sparse, TODAY) == []


def test_check_today_is_good(ledger):
    assert ledger.check(make_row(ledger, date=TODAY.isoformat()), TODAY) == []


@pytest.mark.parametrize(
    "column, value",
    [
        ("date", "2027-02-30"),
        ("date", "2027-1-2"),
        ("date", (TODAY + datetime.timedelta(days=1)).isoformat()),
        ("pr", "#12"),
        ("pr", "Xadd-in#0"),
        ("pr", "owner/Xadd-in#12"),
        ("pr", f"Xadd-in#{chr(0x663)}"),
        ("pr", "Xadd-in#12x"),
        ("kind", "building"),
        ("model", "GLM"),
        ("model", ""),
        ("effort", "huge"),
        ("lines", "-1"),
        ("minutes", "1.5"),
        ("rounds", "0"),
        ("must", "x"),
        ("should", "+1"),
        ("result", "done"),
        ("result", ""),
    ],
)
def test_check_single_faults(ledger, column, value):
    faults = ledger.check(make_row(ledger, **{column: value}), TODAY)
    assert len(faults) == 1
    assert faults[0].startswith(f"{column}:")
    assert faults[0].isascii()


def test_check_own_against_must_and_should(ledger):
    faults = ledger.check(make_row(ledger, must="1", should="0", own="2"), TODAY)
    assert len(faults) == 1 and faults[0].startswith("own:")
    assert ledger.check(make_row(ledger, must="1", should="0", own="1"), TODAY) == []
    assert ledger.check(make_row(ledger, must="", should="0", own="2"), TODAY) == []


def test_read_refusals(ledger, tmp_path):
    missing = tmp_path / "missing.csv"
    with pytest.raises(SystemExit) as refused:
        ledger.read(missing)
    assert str(missing) in str(refused.value.code)

    bad_header = tmp_path / "header.csv"
    bad_header.write_bytes(b"wrong,header\n")
    with pytest.raises(SystemExit) as refused:
        ledger.read(bad_header)
    assert str(bad_header) in str(refused.value.code)

    eleven = write_ledger(tmp_path / "eleven.csv", ["a,b,c,d,e,f,g,h,i,j,k"])
    with pytest.raises(SystemExit) as refused:
        ledger.read(eleven)
    msg = str(refused.value.code)
    assert str(eleven) in msg and "line 2 " in msg

    good = row_line(ledger, make_row(ledger))
    thirteen = write_ledger(
        tmp_path / "thirteen.csv",
        [good, "a,b,c,d,e,f,g,h,i,j,k,l,m"],
    )
    with pytest.raises(SystemExit) as refused:
        ledger.read(thirteen)
    msg = str(refused.value.code)
    assert str(thirteen) in msg and "line 3 " in msg


def test_pick(ledger):
    text = "\n".join([
        "Here is a sentence.",
        "ledger: a,b",
        "  `ledger: a,b`",
        "the ledger: c,d",
        "",
    ])
    assert ledger.pick(text) == ["a,b", "a,b"]


def test_add_arguments_appends_with_lf_and_keeps_existing_bytes(ledger, tmp_path, capsys):
    existing = row_line(ledger, make_row(ledger, pr="Repo#1"))
    path = write_ledger(tmp_path / "ledger.csv", [existing])
    before = path.read_bytes()

    first = row_line(ledger, make_row(ledger, pr="Repo#2"))
    second = row_line(ledger, make_row(ledger, pr="Repo#3"))
    assert ledger.main(["add", "--file", str(path), first, f"ledger: {second}"]) == 0

    after = path.read_bytes()
    assert after.startswith(before)
    added = after[len(before):]
    assert b"\r" not in added
    assert added == f"{first}\n{second}\n".encode("utf-8")
    out = capsys.readouterr().out
    assert out.strip() == "added 2"
    assert out.isascii()


def test_add_to_file_without_trailing_newline(ledger, tmp_path, capsys):
    existing = row_line(ledger, make_row(ledger, pr="Repo#1"))
    path = write_ledger(tmp_path / "ledger.csv", [existing], trailing_newline=False)
    before = path.read_bytes()

    new = row_line(ledger, make_row(ledger, pr="Repo#2"))
    assert ledger.main(["add", "--file", str(path), new]) == 0

    after = path.read_bytes()
    assert after == before + f"\n{new}\n".encode("utf-8")
    assert len(ledger.read(path)) == 2
    assert capsys.readouterr().out.strip() == "added 1"


def test_add_from_stdin_with_arabic_comment(ledger, tmp_path, monkeypatch, capsys):
    path = write_ledger(tmp_path / "ledger.csv")
    row = make_row(ledger, pr="Repo#9", model="claude-opus")
    comment = f"تمت المراجعة بنجاح\n  `ledger: {row_line(ledger, row)}`\nشكراً\n"
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(buffer=io.BytesIO(comment.encode("utf-8"))))

    assert ledger.main(["add", "--file", str(path)]) == 0
    rows = ledger.read(path)
    assert rows == [row]
    out = capsys.readouterr().out
    assert out.strip() == "added 1"
    assert out.isascii()


def test_add_rejects_bad_row_and_wrong_width_without_writing(ledger, tmp_path, capsys):
    path = write_ledger(tmp_path / "ledger.csv")
    before = path.read_bytes()
    good = row_line(ledger, make_row(ledger, pr="Repo#1"))
    bad = row_line(ledger, make_row(ledger, pr="Repo#2", model="BAD"))

    with pytest.raises(SystemExit) as refused:
        ledger.main(["add", "--file", str(path), good, bad])
    assert refused.value.code == 1
    assert path.read_bytes() == before
    err = capsys.readouterr().err
    assert "model" in err and err.isascii()

    short = "2027-01-01,Repo#3,build,glm,high,1,1,1,0,0,0"
    with pytest.raises(SystemExit) as refused:
        ledger.main(["add", "--file", str(path), good, short])
    assert refused.value.code == 1
    assert path.read_bytes() == before
    err = capsys.readouterr().err
    assert "11" in err and short in err and err.isascii()


def test_add_skips_duplicates(ledger, tmp_path, capsys):
    existing = make_row(ledger, pr="Repo#1", kind="build", model="glm-5")
    path = write_ledger(tmp_path / "ledger.csv", [row_line(ledger, existing)])
    before = path.read_bytes()

    assert ledger.main(["add", "--file", str(path), row_line(ledger, existing)]) == 0
    assert path.read_bytes() == before
    out = capsys.readouterr().out
    assert "already there: Repo#1 build glm-5" in out
    assert "added 0" in out

    dup_new = make_row(ledger, pr="Repo#2", kind="build", model="glm-5")
    other_kind = make_row(ledger, pr="Repo#2", kind="review", model="glm-5")
    assert (
        ledger.main([
            "add", "--file", str(path),
            row_line(ledger, dup_new),
            row_line(ledger, dup_new),
            row_line(ledger, other_kind),
        ])
        == 0
    )
    out = capsys.readouterr().out
    assert "already there: Repo#2 build glm-5" in out
    assert "added 2" in out
    assert [(r["pr"], r["kind"], r["model"]) for r in ledger.read(path)] == [
        ("Repo#1", "build", "glm-5"),
        ("Repo#2", "build", "glm-5"),
        ("Repo#2", "review", "glm-5"),
    ]


def test_add_no_candidate_exits_one(ledger, tmp_path, monkeypatch):
    path = write_ledger(tmp_path / "ledger.csv")
    monkeypatch.setattr(sys, "stdin", SimpleNamespace(buffer=io.BytesIO(b"just a note\n")))
    with pytest.raises(SystemExit) as refused:
        ledger.main(["add", "--file", str(path)])
    assert refused.value.code == "no ledger line was given"


def test_table_exact_output(ledger, tmp_path, capsys):
    date = datetime.date.today().isoformat()
    alpha_specs = [
        ("110", "30", "1", "0", "0", "0", "clean"),
        ("10", "10", "1", "0", "0", "0", "clean"),
        ("65", "22", "1", "0", "0", "0", "clean"),
        ("20", "12", "1", "0", "0", "0", "clean"),
        ("100", "28", "1", "0", "0", "0", "clean"),
        ("60", "18", "1", "0", "0", "0", "clean"),
        ("30", "14", "1", "0", "0", "0", "clean"),
        ("90", "26", "1", "0", "0", "0", "mended"),
        ("40", "16", "1", "0", "0", "0", "mended"),
        ("80", "24", "1", "2", "1", "3", "stopped"),
        ("50", "", "2", "1", "", "4", "clean"),
        ("70", "", "", "", "2", "", "clean"),
    ]
    rows = [
        row_line(
            ledger,
            make_row(
                ledger,
                date=date, pr="Repo#99", kind="review", model="alpha",
                lines="15", minutes="7", rounds="1",
                must="1", should="2", own="1", result="mended",
            ),
        ),
        row_line(
            ledger,
            make_row(
                ledger,
                date=date, pr="Repo#80", kind="build", model="beta",
                lines="", minutes="", rounds="",
                must="", should="", own="", result="clean",
            ),
        ),
        row_line(
            ledger,
            make_row(
                ledger,
                date=date, pr="Repo#81", kind="build", model="beta",
                lines="", minutes="", rounds="",
                must="", should="", own="", result="returned",
            ),
        ),
    ]
    for idx, (lines, minutes, rounds, must, should, own, result) in enumerate(
        alpha_specs, start=1
    ):
        rows.append(
            row_line(
                ledger,
                make_row(
                    ledger,
                    date=date, pr=f"Repo#{idx}", kind="build", model="alpha",
                    lines=lines, minutes=minutes, rounds=rounds,
                    must=must, should=should, own=own, result=result,
                ),
            )
        )
    path = write_ledger(tmp_path / "ledger.csv", rows)

    assert ledger.main(["table", "--file", str(path)]) == 0
    out = capsys.readouterr().out
    assert out.isascii()
    assert out.splitlines() == [
        "| kind | model | tasks | lines | minutes | first time | blocking | own | |",
        "|---|---|---|---|---|---|---|---|---|",
        "| build | alpha | 12 | 62 (12) | 20 (10) | 9/11 | 0.3 (10) | 0.6 (11) | |",
        "| build | beta | 2 | - | - | - | - | - | hint |",
        "| review | alpha | 1 | 15 (1) | 7 (1) | 1/1 | 3.0 (1) | 1.0 (1) | hint |",
        "",
        f"A row marked hint has fewer than {ledger.HINT} tasks: it is a hint, not proof.",
    ]


def test_table_hint_boundary(ledger, tmp_path, capsys):
    date = datetime.date.today().isoformat()
    rows = [
        row_line(ledger, make_row(ledger, date=date, pr=f"A#{i}", model="model-a"))
        for i in range(1, ledger.HINT)
    ]
    rows += [
        row_line(ledger, make_row(ledger, date=date, pr=f"B#{i}", model="model-b"))
        for i in range(1, ledger.HINT + 1)
    ]
    path = write_ledger(tmp_path / "ledger.csv", rows)

    assert ledger.main(["table", "--file", str(path)]) == 0
    lines = capsys.readouterr().out.splitlines()
    assert lines[2].startswith("| build | model-b |") and lines[2].endswith("| |")
    assert lines[3].startswith("| build | model-a |") and lines[3].endswith("| hint |")


def test_table_refuses_bad_row_with_line_number(ledger, tmp_path, capsys):
    date = datetime.date.today().isoformat()
    good = row_line(ledger, make_row(ledger, date=date, pr="Repo#1"))
    bad = row_line(ledger, make_row(ledger, date=date, pr="Repo#2", result="done"))
    path = write_ledger(tmp_path / "ledger.csv", [good, bad])

    with pytest.raises(SystemExit) as refused:
        ledger.main(["table", "--file", str(path)])
    assert refused.value.code == 1
    captured = capsys.readouterr()
    assert captured.out == ""
    assert "line 3" in captured.err and "result:" in captured.err
    assert captured.err.isascii()


def test_real_ledger(ledger):
    path = ROOT / "skills" / "mbi-assign" / "ledger.csv"
    assert path.is_file(), f"missing real ledger: {path}"
    assert b"\r" not in path.read_bytes()
    rows = ledger.read(path)
    today = datetime.date.today()
    seen = set()
    for lineno, row in enumerate(rows, start=2):
        assert ledger.check(row, today) == [], f"line {lineno}: {row}"
        key = (row["pr"], row["kind"], row["model"])
        assert key not in seen, f"duplicate on line {lineno}: {key}"
        seen.add(key)
