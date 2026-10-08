"""The guards this repository exists to keep, now that no project's CI covers it.

WHY THIS FILE EXISTS. These skills used to live inside a project and were checked by
that project's suite. They are shared now -- one clone, junctioned into
`~/.claude/skills`, read by every project on the machine -- so a defect here is a
defect in every project at once, and nothing else is watching.

Each guard below was written for a failure that actually happened or that the split
made possible. None of them is a style rule.
"""
from __future__ import annotations

import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SKILLS = sorted(p for p in (ROOT / "skills").glob("*/SKILL.md"))

# A GUARD THAT CAN BE EMPTIED WITHOUT ANYONE NOTICING IS THE DEFECT. Every test below
# is parametrised over a glob, and a glob that matches nothing turns the whole file
# green. This floor is below today's count on purpose: it may fall as skills are
# retired, but it may not fall to nothing.
FLOOR = 2


def test_the_guard_sees_the_skills():
    assert len(SKILLS) >= FLOOR, (
        f"found {len(SKILLS)} skills under skills/*/SKILL.md; the guards below are "
        f"parametrised over that glob, so an empty one would pass silently")


@pytest.mark.parametrize("skill", SKILLS, ids=lambda p: p.parent.name)
def test_no_skill_file_starts_with_a_byte_order_mark(skill: pathlib.Path):
    """MEASURED, 2026-09-18, and it cost a confused half hour before it was isolated.

    A SKILL.md written by PowerShell 5.1 with `Set-Content -Encoding utf8` gets a
    UTF-8 BOM, so the file begins `EF BB BF 2D 2D 2D` rather than `2D 2D 2D`. The
    front matter then does not parse and Claude Code SKIPS THE SKILL IN SILENCE --
    no error, no warning, the skill simply is not in the list. Removing the three
    bytes brought it back immediately.
    """
    head = skill.read_bytes()[:3]
    assert head != b"\xef\xbb\xbf", (
        f"{skill.relative_to(ROOT)} starts with a UTF-8 BOM, which makes Claude Code "
        f"skip the skill without saying so. Write it with LF and no BOM.")
    assert head == b"---", (
        f"{skill.relative_to(ROOT)} does not begin with front matter: {head!r}")


@pytest.mark.parametrize("skill", SKILLS, ids=lambda p: p.parent.name)
def test_every_skill_declares_a_name_and_a_description(skill: pathlib.Path):
    """`description` is the only thing the model sees before deciding to load a skill.
    A skill with none is one that never triggers, which looks exactly like a skill
    that was never installed."""
    text = skill.read_text(encoding="utf-8")
    match = re.match(r"^---\r?\n(.*?)\r?\n---\r?\n", text, re.S)
    assert match, f"{skill.relative_to(ROOT)} has no closing front-matter fence"
    front = match.group(1)
    for key in ("name", "description"):
        assert re.search(rf"^{key}:\s*\S", front, re.M), (
            f"{skill.relative_to(ROOT)} front matter has no {key}")


@pytest.mark.parametrize("skill", SKILLS, ids=lambda p: p.parent.name)
def test_the_declared_name_matches_the_directory(skill: pathlib.Path):
    """The directory is what the junction exposes and the name is what the model calls.
    When they disagree the skill still loads, so the disagreement is invisible until
    someone invokes the name that does not exist."""
    text = skill.read_text(encoding="utf-8")
    declared = re.search(r"^name:\s*(\S+)\s*$", text, re.M)
    assert declared, f"{skill.relative_to(ROOT)} has no parsable name"
    assert declared.group(1) == skill.parent.name, (
        f"{skill.relative_to(ROOT)} declares `{declared.group(1)}` but sits in "
        f"`{skill.parent.name}/`")


# `path.ext:123` or `path.ext:12-34`, the citation form these skills used to carry back
# when they lived in one repository and could point at its lines.
CITATION = re.compile(
    r"(?<![\w/.\-])((?:[\w.\-]+/)*[\w.\-]+\.(?:py|js|mjs|css|html|json|ya?ml|sh|md|sql|toml))"
    r":(\d+)(?:-(\d+))?\b")


@pytest.mark.parametrize("skill", SKILLS, ids=lambda p: p.parent.name)
def test_no_skill_cites_a_file_and_line(skill: pathlib.Path):
    """A SHARED SKILL CANNOT CARRY A CITATION. `scrapex/settings.py:84` is true in one
    repository and false or absent in the next, and nothing here can check it -- the
    file it names is not in this repository at all. Project detail belongs in that
    project's `.claude/*-profile.md`, which its own suite can verify."""
    found = [f"{m.group(1)}:{m.group(2)}" for m in CITATION.finditer(
        skill.read_text(encoding="utf-8"))]
    assert not found, (
        f"{skill.relative_to(ROOT)} cites {found}; a shared skill is read from "
        f"repositories where that line does not exist. Move it to the project profile.")
