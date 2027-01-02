"""The checker beside mbi-merge-path, which fails when a project loses its pointer to the
owner's platform architecture."""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "architecture_pointer", ROOT / "skills" / "mbi-merge-path" / "architecture_pointer.py")
ap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ap)

LINE = f"Before you plan or build, read {ap.ADDRESS}.\n"


IMPORT = "@AGENTS.md\n"


@pytest.mark.parametrize("files", [
    {"AGENTS.md": LINE},
    {"AGENTS.md": f"Read `{ap.ADDRESS}`.\n"},
    {"AGENTS.md": f"The source: {ap.ADDRESS}#parts\n"},
    {"AGENTS.md": "```\ncode\n```\n" + LINE},
    {"AGENTS.md": "Never write `<!--` in a page.\n" + LINE},
    {"AGENTS.md": "```npm test```\n" + LINE},
    {"AGENTS.md": LINE, "CLAUDE.md": "Never write `<!--` in a page.\n" + IMPORT},
    {"AGENTS.md": LINE, "CLAUDE.md": "@AGENTS.md\n\n# Rules\n"},
    {"AGENTS.md": LINE, "CLAUDE.md": "\ufeff@AGENTS.md\n"},
    {"AGENTS.md": LINE, "CLAUDE.md": "# Rules\r\n@AGENTS.md\r\n"},
    {"AGENTS.md": LINE, "CLAUDE.md": "- See @AGENTS.md for the rules.\n"},
    {"AGENTS.md": LINE, "CLAUDE.md": "x" * ap.READ_BYTES + "\n" + IMPORT},
    {"AGENTS.md": LINE, "CLAUDE.md": "# Rules\n" + LINE},
    {"AGENTS.md": LINE, ".claude/CLAUDE.md": "@../AGENTS.md\n"},
    {"AGENTS.md": LINE, "CLAUDE.md": IMPORT, ".claude/CLAUDE.md": "# Rules\n"},
    {"AGENTS.md": LINE, "AGENTS.override.md": LINE},
])
def test_a_project_that_points_to_it_passes(files):
    assert ap.problems(files) == []


LOST = "AGENTS.md does not give"


@pytest.mark.parametrize("files, says", [
    ({}, ["no AGENTS.md"]),
    ({"CLAUDE.md": LINE}, ["no AGENTS.md"]),
    ({"AGENTS.md": "# Rules\n"}, [LOST]),
    ({"AGENTS.md": f"See {ap.ADDRESS}.old\n"}, [LOST]),
    ({"AGENTS.md": f"See {ap.ADDRESS}-v2\n"}, [LOST]),
    ({"AGENTS.md": f"<!-- {LINE} -->\n"}, [LOST]),
    ({"AGENTS.md": f"<!-- {LINE}"}, [LOST]),
    ({"AGENTS.md": f"```\n{LINE}```\n"}, [LOST]),
    ({"AGENTS.md": f"~~~\n{LINE}"}, [LOST]),
    ({"AGENTS.md": f"1. One\n\n   ```\n   {LINE}   ```\n"}, [LOST]),
    ({"AGENTS.md": "x" * ap.READ_BYTES + LINE}, [LOST]),
    ({"AGENTS.md": LINE, "AGENTS.override.md": "# Rules\n"}, ["AGENTS.override.md does not give"]),
    ({"AGENTS.md": LINE, "CLAUDE.md": "# Rules\n"}, ["CLAUDE.md neither"]),
    ({"AGENTS.md": LINE, "CLAUDE.md": "see `@AGENTS.md` for more\n"}, ["CLAUDE.md neither"]),
    ({"AGENTS.md": LINE, "CLAUDE.md": "me@AGENTS.md\n"}, ["CLAUDE.md neither"]),
    ({"AGENTS.md": LINE, "CLAUDE.md": "<!--\n@AGENTS.md\n-->\n"}, ["CLAUDE.md neither"]),
    ({"AGENTS.md": LINE, ".claude/CLAUDE.md": "# Rules\n"}, [".claude/CLAUDE.md neither"]),
    ({"AGENTS.md": LINE, ".claude/CLAUDE.md": IMPORT}, [".claude/CLAUDE.md neither"]),
    ({"AGENTS.md": "# Rules\n", "CLAUDE.md": "# Rules\n"}, [LOST, "CLAUDE.md neither"]),
])
def test_a_project_that_lost_it_is_named(files, says):
    found = ap.problems(files)
    assert len(found) == len(says) and all(f.startswith(s) for f, s in zip(found, says)), found


def test_every_skill_gives_the_checker_s_address():
    """The address is typed in the skills and in the checker; one that moved alone would
    send sessions to one place and hold projects to another."""
    given = [(f.relative_to(ROOT).as_posix(), url) for f in sorted((ROOT / "skills").glob("*/SKILL.md"))
             for url in re.findall(r"https://github\.com/[\w./-]*architecture\.md", f.read_text(encoding="utf-8"))]
    assert {name for name, _ in given} >= {"skills/mbi-merge-path/SKILL.md", "skills/mbi-review/SKILL.md"}
    assert [g for g in given if g[1] != ap.ADDRESS] == []


def test_one_checkout_and_its_exit_codes(tmp_path, capsys):
    assert ap.main(["--repo", str(tmp_path)]) == 1
    (tmp_path / "AGENTS.md").write_text(LINE, encoding="utf-8")
    assert ap.main(["--repo", str(tmp_path)]) == 0
    assert ap.main(["--repo", str(tmp_path / "gone")]) == 2
    assert "could not read" in capsys.readouterr().out


def owner_s(monkeypatch, files, listed=None):
    def gh(*args):
        if args[0] == "repo":
            return json.dumps([{"nameWithOwner": n} for n in (files if listed is None else listed)])
        _, owner, name, _, path = args[1].split("/", 4)
        text = files[f"{owner}/{name}"].get(path)
        if text is None:
            raise OSError("gh: Not Found (HTTP 404)")
        if isinstance(text, OSError):
            raise text
        return text
    monkeypatch.setattr(ap, "gh", gh)


def test_every_repository_of_an_owner_is_reported(monkeypatch, capsys):
    owner_s(monkeypatch, {"o/good": {"AGENTS.md": LINE}, "o/lost": {"CLAUDE.md": "# Rules\n"}})
    assert ap.main(["--owner", "o"]) == 1
    out = capsys.readouterr().out
    assert "o/good: points to it" in out and "o/lost: no AGENTS.md; CLAUDE.md neither" in out


def test_a_repository_that_could_not_be_read_is_never_called_lost_or_good(monkeypatch, capsys):
    """Offline is not a project with no pointer, and it is not a clean sweep either."""
    owner_s(monkeypatch, {"o/down": {"AGENTS.md": OSError("HTTP 502")}, "o/lost": {}})
    assert ap.main(["--owner", "o"]) == 2
    assert "o/down: could not read: HTTP 502" in capsys.readouterr().out
    owner_s(monkeypatch, {}, listed=[])
    assert ap.main(["--owner", "o"]) == 2


def test_this_repository_points_to_it():
    """The skills send every project to the architecture, and a session that changes them
    reads it too (the owner, 2027-01-02)."""
    assert ap.of_folder(ROOT) == []
