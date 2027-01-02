"""Check and append finished-task rows to a CSV ledger, and summarize each model.

Commands:
    python ledger.py add [--file PATH] [LINE ...]
    python ledger.py table [--file PATH]

Without LINE arguments, `add` reads UTF-8 bytes from standard input and picks lines
beginning with `ledger:` (after stripping surrounding blanks and backticks).
"""
from __future__ import annotations

import argparse
import csv
import datetime
import io
import re
import statistics
import sys
from pathlib import Path

COLUMNS = (
    "date", "pr", "kind", "model", "effort",
    "lines", "minutes", "rounds", "must", "should", "own", "result",
)
HEADER = ",".join(COLUMNS)
COUNTS = COLUMNS[5:11]
KINDS = ("study", "plan", "build", "mend", "review", "mechanical", "picture", "arabic")
EFFORTS = ("low", "medium", "high", "xhigh", "max")
RESULTS = ("clean", "mended", "returned", "stopped")
HINT = 10
DEFAULT_FILE = Path(__file__).resolve().parent / "ledger.csv"

DATE_RE = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", re.ASCII)
PR_RE = re.compile(r"[A-Za-z0-9._-]+#[1-9][0-9]*", re.ASCII)
MODEL_RE = re.compile(r"[a-z0-9][a-z0-9.-]*", re.ASCII)
DIGITS_RE = re.compile(r"[0-9]+", re.ASCII)


def to_ascii(text):
    return text.encode("ascii", "backslashreplace").decode("ascii")


def check(row, today):
    """Return one fault sentence per broken rule, each starting with `<column>:`."""
    faults = []

    date_text = row["date"]
    if not DATE_RE.fullmatch(date_text):
        faults.append(f"date: {ascii(date_text)} is not YYYY-MM-DD")
    else:
        try:
            parsed = datetime.date.fromisoformat(date_text)
        except ValueError:
            faults.append(f"date: {ascii(date_text)} is not a real date")
        else:
            if parsed > today:
                faults.append(f"date: {date_text} is after {today.isoformat()}")

    if not PR_RE.fullmatch(row["pr"]):
        faults.append(f"pr: {ascii(row['pr'])} does not match repo#number")
    if row["kind"] not in KINDS:
        faults.append(f"kind: {ascii(row['kind'])} is not one of {', '.join(KINDS)}")
    if not MODEL_RE.fullmatch(row["model"]):
        faults.append(f"model: {ascii(row['model'])} does not match [a-z0-9][a-z0-9.-]*")
    if row["effort"] and row["effort"] not in EFFORTS:
        faults.append(
            f"effort: {ascii(row['effort'])} is not empty or one of {', '.join(EFFORTS)}"
        )

    nums = {}
    for name in COUNTS:
        value = row[name]
        if not value:
            continue
        if not DIGITS_RE.fullmatch(value):
            faults.append(f"{name}: {ascii(value)} is not a whole number of ASCII digits")
            continue
        number = int(value)
        if name == "rounds" and number < 1:
            faults.append("rounds: must be at least 1")
            continue
        nums[name] = number

    if all(name in nums for name in ("must", "should", "own")):
        if nums["own"] > nums["must"] + nums["should"]:
            faults.append(
                f"own: {nums['own']} is greater than must + should "
                f"({nums['must']} + {nums['should']})"
            )

    if row["result"] not in RESULTS:
        faults.append(f"result: {ascii(row['result'])} is not one of {', '.join(RESULTS)}")

    return faults


def read(path):
    """Read a ledger CSV file into a list of row dicts keyed by COLUMNS."""
    path = Path(path)
    label = to_ascii(str(path))
    if not path.is_file():
        sys.exit(f"{label}: file does not exist")
    with path.open("r", encoding="utf-8", newline="") as handle:
        first = handle.readline()
        if first.endswith("\r\n"):
            first = first[:-2]
        elif first.endswith("\n"):
            first = first[:-1]
        if first != HEADER:
            sys.exit(f"{label}: first line is not {HEADER}")
        rows = []
        for lineno, values in enumerate(csv.reader(handle), start=2):
            if len(values) != len(COLUMNS):
                sys.exit(
                    f"{label}: line {lineno} has {len(values)} values, "
                    f"expected {len(COLUMNS)}"
                )
            rows.append(dict(zip(COLUMNS, values)))
    return rows


def pick(text):
    """Extract candidate ledger rows from free text such as a GitHub comment."""
    found = []
    for line in text.splitlines():
        cleaned = line.strip().strip("`")
        if cleaned.startswith("ledger:"):
            found.append(cleaned[len("ledger:"):].strip())
    return found


def strip_prefix(line):
    cleaned = line.strip()
    if cleaned.startswith("ledger:"):
        return cleaned[len("ledger:"):].strip()
    return cleaned


def append_rows(path, rows):
    with path.open("rb") as handle:
        handle.seek(0, 2)
        needs_newline = handle.tell() > 0
        if needs_newline:
            handle.seek(-1, 2)
            needs_newline = handle.read(1) != b"\n"
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    for row in rows:
        writer.writerow([row[col] for col in COLUMNS])
    payload = ("\n" if needs_newline else "") + buf.getvalue()
    with path.open("ab") as handle:
        handle.write(payload.encode("utf-8"))


def cmd_add(path, lines):
    if lines:
        candidates = [strip_prefix(line) for line in lines]
    else:
        try:
            raw = sys.stdin.buffer.read().decode("utf-8")
        except UnicodeDecodeError:
            sys.exit("standard input is not valid UTF-8")
        candidates = pick(raw)
    if not candidates:
        sys.exit("no ledger line was given")

    existing = read(path)
    today = datetime.date.today()
    errors = []
    parsed_rows = []
    for line in candidates:
        records = list(csv.reader([line]))
        values = records[0] if len(records) == 1 else []
        if len(values) != len(COLUMNS):
            errors.append(
                f"{to_ascii(line)}: has {len(values)} values, expected {len(COLUMNS)}"
            )
            continue
        row = dict(zip(COLUMNS, values))
        faults = check(row, today)
        if faults:
            for fault in faults:
                errors.append(f"{to_ascii(line)}: {fault}")
            continue
        parsed_rows.append(row)

    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        sys.exit(1)

    seen = {(row["pr"], row["kind"], row["model"]) for row in existing}
    to_add = []
    for row in parsed_rows:
        key = (row["pr"], row["kind"], row["model"])
        if key in seen:
            print(f"already there: {key[0]} {key[1]} {key[2]}")
            continue
        seen.add(key)
        to_add.append(row)

    if to_add:
        append_rows(path, to_add)
    print(f"added {len(to_add)}")
    return 0


def median_cell(items, col):
    values = [int(row[col]) for row in items if row[col]]
    if not values:
        return "-"
    return f"{round(statistics.median(values))} ({len(values)})"


def cmd_table(path):
    rows = read(path)
    today = datetime.date.today()
    label = to_ascii(str(path))
    errors = []
    for lineno, row in enumerate(rows, start=2):
        for fault in check(row, today):
            errors.append(f"{label}: line {lineno}: {fault}")
    if errors:
        for error in errors:
            print(error, file=sys.stderr)
        sys.exit(1)

    groups = {}
    for row in rows:
        groups.setdefault((row["kind"], row["model"]), []).append(row)
    ordered = sorted(
        groups.items(),
        key=lambda item: (KINDS.index(item[0][0]), -len(item[1]), item[0][1]),
    )

    print("| kind | model | tasks | lines | minutes | first time | blocking | own | |")
    print("|---|---|---|---|---|---|---|---|---|")
    for (kind, model), items in ordered:
        lines_cell = median_cell(items, "lines")
        minutes_cell = median_cell(items, "minutes")
        measured = [row for row in items if row["rounds"]]
        if measured:
            hits = sum(
                1
                for row in measured
                if int(row["rounds"]) == 1 and row["result"] in ("clean", "mended")
            )
            first_time = f"{hits}/{len(measured)}"
        else:
            first_time = "-"
        blocking_vals = [
            int(row["must"]) + int(row["should"])
            for row in items
            if row["must"] and row["should"]
        ]
        blocking = (
            f"{sum(blocking_vals) / len(blocking_vals):.1f} ({len(blocking_vals)})"
            if blocking_vals
            else "-"
        )
        own_vals = [int(row["own"]) for row in items if row["own"]]
        own = (
            f"{sum(own_vals) / len(own_vals):.1f} ({len(own_vals)})"
            if own_vals
            else "-"
        )
        tail = "| hint |" if len(items) < HINT else "| |"
        print(
            f"| {kind} | {model} | {len(items)} | {lines_cell} | {minutes_cell} | "
            f"{first_time} | {blocking} | {own} {tail}"
        )

    print()
    print(f"A row marked hint has fewer than {HINT} tasks: it is a hint, not proof.")
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)

    add_parser = sub.add_parser("add", help="check and append rows to the ledger")
    add_parser.add_argument(
        "--file",
        type=Path,
        default=DEFAULT_FILE,
        help="ledger CSV path (default %(default)s)",
    )
    add_parser.add_argument(
        "lines",
        nargs="*",
        metavar="LINE",
        help="CSV row with or without a ledger: prefix (default: pick from stdin)",
    )

    table_parser = sub.add_parser("table", help="print a summary table by kind and model")
    table_parser.add_argument(
        "--file",
        type=Path,
        default=DEFAULT_FILE,
        help="ledger CSV path (default %(default)s)",
    )

    args = parser.parse_args(argv)
    if args.command == "add":
        return cmd_add(args.file, args.lines)
    return cmd_table(args.file)


if __name__ == "__main__":
    sys.exit(main())
