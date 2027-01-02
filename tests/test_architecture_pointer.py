"""The checker beside mbi-merge-path, which fails when a project loses its pointer to the
owner's platform architecture."""
from __future__ import annotations

import importlib.util
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "architecture_pointer", ROOT / "skills" / "mbi-merge-path" / "architecture_pointer.py")
ap = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ap)

LINE = f"Before you plan or build, read {ap.ADDRESS}.\n"


@pytest.mark.parametrize("agents, claude", [
    (LINE, None),
    (LINE, "@AGENTS.md\n\n# Rules\n"),
    (LINE, "# Rules\r\n@AGENTS.md\r\n"),
    (LINE, "# Rules\n" + LINE),
])
def test_a_project_that_points_to_it_passes(agents, claude):
    assert ap.problems(agents, claude) == []


@pytest.mark.parametrize("agents, claude, says", [
    (None, None, ["no AGENTS.md"]),
    (None, LINE, ["no AGENTS.md"]),
    ("# Rules\n", None, ["AGENTS.md does not give"]),
    (f"<!-- {LINE} -->\n", None, ["AGENTS.md does not give"]),
    (f"```\n{LINE}```\n", None, ["AGENTS.md does not give"]),
    ("x" * ap.READ_BYTES + LINE, None, ["AGENTS.md does not give"]),
    (LINE, "# Rules\n", ["CLAUDE.md neither"]),
    (LINE, "see `@AGENTS.md` for more\n", ["CLAUDE.md neither"]),
    (LINE, "<!--\n@AGENTS.md\n-->\n", ["CLAUDE.md neither"]),
    ("# Rules\n", "# Rules\n", ["AGENTS.md does not give", "CLAUDE.md neither"]),
])
def test_a_project_that_lost_it_is_named(agents, claude, says):
    found = ap.problems(agents, claude)
    assert len(found) == len(says) and all(f.startswith(s) for f, s in zip(found, says)), found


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
        _, owner, name, _, path = args[1].split("/")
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
