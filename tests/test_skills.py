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
import subprocess

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
# Two globs: the shared skills the junction serves, and this repository's own, which
# the same loader reads by the same rules and skips in the same silence.
SHARED = sorted((ROOT / "skills").glob("*/SKILL.md"))
OWN = sorted((ROOT / ".claude" / "skills").glob("*/SKILL.md"))
SKILLS = SHARED + OWN

# A GUARD THAT CAN BE EMPTIED WITHOUT ANYONE NOTICING IS THE DEFECT. Every test below
# is parametrised over a glob, and a glob that matches nothing turns the whole file
# green. This floor is below today's count on purpose: it may fall as skills are
# retired, but it may not fall to nothing.
FLOOR = 2
# The second glob has a floor of its own. Without one, moving `.claude/skills` away
# leaves every test green and that skill unguarded.
OWN_FLOOR = 1


def test_the_guard_sees_the_skills():
    assert len(SHARED) >= FLOOR, (
        f"found {len(SHARED)} skills under skills/*/SKILL.md; the guards below are "
        f"parametrised over that glob, so an empty one would pass silently")
    assert len(OWN) >= OWN_FLOOR, (
        f"found {len(OWN)} skills under .claude/skills/*/SKILL.md; the guards below "
        f"are parametrised over that glob as well, and it has gone empty")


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


# A SKILL THAT READS A PROFILE SHIPS THE TEMPLATE FOR IT, and the template is the one
# place a profile's sections are listed. The skill points at it, a new project copies it,
# and the skills session's sweep holds each project's profile against it. claude-kit
# refused a template in September because the section list would then live in three
# places and drift; it lives in one now, and these guards are what keep it one.
PROFILE = re.compile(r"\.claude/([\w\-]+)-profile\.md")
TEMPLATE = "profile-template.md"
SECTION = re.compile(r"^## (\d+)\. (.+?)\s*$", re.M)
READS_A_PROFILE = [s for s in SKILLS if PROFILE.search(s.read_text(encoding="utf-8"))]


def test_the_template_guard_sees_a_skill_that_reads_a_profile():
    assert READS_A_PROFILE, (
        "no skill names a `.claude/<name>-profile.md`; the template guards below are "
        "parametrised over that list, so an empty one would pass silently")


@pytest.mark.parametrize("skill", READS_A_PROFILE, ids=lambda p: p.parent.name)
def test_a_skill_that_reads_a_profile_ships_its_template(skill: pathlib.Path):
    """Without the template a new project has nothing to build its profile from, and
    the skill's report has no list to name the sections it could not ground against."""
    template = skill.parent / TEMPLATE
    assert template.is_file(), (
        f"{skill.relative_to(ROOT)} reads a profile but `{TEMPLATE}` is not beside it")
    assert TEMPLATE in skill.read_text(encoding="utf-8"), (
        f"{skill.relative_to(ROOT)} does not point at its `{TEMPLATE}`, so a session "
        f"reading the skill never learns the template exists")
    text = template.read_text(encoding="utf-8")
    numbers = [int(number) for number, _ in SECTION.findall(text)]
    assert numbers and numbers == list(range(1, len(numbers) + 1)), (
        f"{template.relative_to(ROOT)} numbers its sections {numbers}; the contract is "
        f"`## 1.` onwards with no gap, which is what a profile copies")
    found = [f"{m.group(1)}:{m.group(2)}" for m in CITATION.finditer(text)]
    assert not found, (
        f"{template.relative_to(ROOT)} cites {found}; every project copies the "
        f"template, so a citation in it is false in all of them")


OWN_PROFILES = sorted((ROOT / ".claude").glob("*-profile.md"))


def test_the_own_profile_guard_sees_this_repository_s_profiles():
    assert len(OWN_PROFILES) >= 2, (
        f"found {len(OWN_PROFILES)} `.claude/*-profile.md`; this repository keeps one for "
        f"`mbi-review` and one for `mbi-merge-path`, and an empty list would pass silently")


@pytest.mark.parametrize("own", OWN_PROFILES, ids=lambda p: p.name)
def test_this_repository_s_own_profile_follows_the_template(own: pathlib.Path):
    """THE PROFILES THIS SUITE CAN SEE. Every other profile lives in its own project,
    where the sweep compares it; this repository follows its own skills too, so each of
    its profiles' numbered headings is held here to its template's, word for word."""
    template = ROOT / "skills" / own.name[: -len("-profile.md")] / TEMPLATE
    assert template.is_file(), f"{own.relative_to(ROOT)} has no `{TEMPLATE}` to follow"
    assert SECTION.findall(own.read_text(encoding="utf-8")) == SECTION.findall(
        template.read_text(encoding="utf-8")), (
        f"the numbered headings of {own.relative_to(ROOT)} differ from "
        f"{template.relative_to(ROOT)}; change the profile, or the template and every "
        f"profile with it")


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


# A path inside one Windows user profile: as cmd and PowerShell write it, as a string
# literal or a JSON file doubles it, or as Git Bash does. `~`, `%USERPROFILE%` and
# `$env:USERPROFILE` say the same thing on every machine.
SEP = r"(?:\\{1,2}|/)"
MACHINE_PATH = re.compile(rf"(?:[A-Za-z]:|/[a-z]){SEP}Users{SEP}[\w.\-]+{SEP}")
SKIPPED = {".git", "worktrees", "__pycache__", ".pytest_cache"}
# Claude Code downloads the account's claude.ai skills into `~/.claude/skills/synced/`
# (its skills docs, read 2026-12-01), and through the junction that is this folder.
# Anthropic's text, rewritten by every sync: not this repository's to guard or commit.
SYNCED = ("skills", "synced")


def carried_text():
    """Every file here that reads as text, with its text. Not a glob over extensions:
    the path this guard was written for sat in a tool, not in a skill."""
    for path in sorted(ROOT.rglob("*")):
        parts = path.relative_to(ROOT).parts
        if not path.is_file() or SKIPPED & set(parts) or parts[:2] == SYNCED:
            continue
        try:
            yield path, path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue


def test_nothing_here_names_a_path_on_one_machine():
    """HAPPENED, and found on 2026-11-26. `tools/break_guards.py` named its root as an
    absolute path inside the user profile of the machine it was written on. On the next
    machine that directory did not exist, so the one tool that proves these guards can
    fail could not start. In a skill it would be worse: true on one machine, false on
    the next, and read on both.
    """
    files = list(carried_text())
    assert len(files) > len(SKILLS), (
        f"read {len(files)} text files under {ROOT}; this guard walks the whole "
        f"repository, so a walk that finds almost nothing would pass silently")
    found = {str(path.relative_to(ROOT)): MACHINE_PATH.findall(text)
             for path, text in files if MACHINE_PATH.search(text)}
    assert not found, (
        f"{found}: a path inside one machine's user profile. Say ~ or %USERPROFILE%, "
        f"or resolve it from the file's own location.")


# ONE ARABIC PAGE FOR EVERY SKILL (#23). The owner reads Arabic and chose, on 2026-12-01,
# one page with a section per skill, so there is one place to keep current. A section is
# headed by the skill's name and holds the three things the owner asked for.
GUIDE = ROOT / "skills.ar.md"
GUIDE_SECTION = re.compile(r"^## `([\w\-]+)`[ \t]*$", re.M)
GUIDE_PARTS = ("**ماذا تفعل:**", "**متى تستخدم:**", "**كيف تعرف أنها نجحت:**")


def test_the_arabic_page_has_a_whole_section_for_each_skill_and_no_other():
    """A skill added or renamed without its section, or a section left behind by a
    skill that is gone, would leave the owner reading about skills that are not the
    ones every session runs."""
    text = GUIDE.read_text(encoding="utf-8")
    headings = GUIDE_SECTION.findall(text)
    names = sorted(skill.parent.name for skill in SKILLS)
    assert sorted(headings) == names, (
        f"{GUIDE.name} has sections {sorted(headings)}, and the skills here are "
        f"{names}; each skill needs exactly one section, and a section needs its skill")
    for name, body in zip(headings, GUIDE_SECTION.split(text)[2::2]):
        missing = [part for part in GUIDE_PARTS if part not in body]
        assert not missing, (
            f"the `{name}` section of {GUIDE.name} has no {missing}; each section says "
            f"what the skill does, when it is used, and how to tell it worked")


def test_git_ignores_what_claude_code_syncs_into_the_junction():
    """THE JUNCTION MAKES THIS POSSIBLE (#16). Claude Code writes into the linked folder
    on its own, so a sync puts Anthropic's skills in this tree, and one `git add -A`
    would make them this repository's, to be overwritten by the next sync."""
    probe = "/".join(SYNCED) + "/any-skill/SKILL.md"
    r = subprocess.run(["git", "check-ignore", "-q", probe], cwd=ROOT)
    assert r.returncode == 0, (
        f"git does not ignore {probe} (check-ignore exit {r.returncode}); keep "
        f"`skills/synced/` in .gitignore")
