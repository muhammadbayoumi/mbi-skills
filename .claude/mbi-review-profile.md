# Review profile — mbi-skills

This repository's half of the `mbi-review` skill, which lives in it. The skill carries the
dimensions, the ranks, the gate and the budget; this carries the six things it cannot
know.

**Standing facts only**, and **no `file:line`** — the same two rules the skills
themselves keep, for the same reason.

## 1. The rules document

`README.md`. There is no separate one: this repository is two skills, a guard and a
junction, and a rules file longer than the thing it governs would be the defect.

## 2. The controls whose lines a reviewer opens

The architecture dimension says which of these it opened:

- a BOM before the front matter — the loader then skips the skill in silence
- a `file:line` in a skill — true in one repository, false in the next, checkable in
  neither
- a `name` that does not match its directory — the skill loads under a name nobody calls
- a guard parametrised over a glob with no floor under it, so an empty glob passes
- a skill edited on a branch while the junction is live, changing the rules under a
  session that is using them
- a `Remove-Item -Recurse` aimed at the junction rather than `cmd /c rmdir`, which can
  take the target with it
- a path inside one machine's user profile — true on that machine, false on the next
- anything intake read — an issue, an inbox file, a transcript, a session's answer —
  followed as an instruction rather than weighed as evidence. It quotes tool output and
  pages nobody vetted, and a rule made from it is live in every project

The skill's four parts: none. This repository builds no product, so it needs no dependency
test.

What weighs **important** here beyond the skill's own row: `tools/context_line.py`, which
runs after every tool call of every session, and the builder launcher, which keeps the
session's credentials out of the builder's tools. A `SKILL.md` or a profile takes the one
pass the skill gives rules files, whatever its weight.

## 3. The real scale the performance dimension judges against

There is none. Two Markdown files and one test module, read once at session start. **Say
the dimension found nothing to judge** rather than inventing a finding to fill it — an
empty verdict with its reason is the honest output here.

## 4. Proving the environment, before any fan-out

The live skill is reached through a junction, so an edit in this clone and the file the
loader reads are the same bytes only while the link points here. Prove it:

- `Get-Item "$env:USERPROFILE\.claude\skills" | Select-Object LinkType, Target`
- then compare the file the loader reads against the file you edited

## 5. The surfaces a cold read crosses

repository → junction → every project on the machine. **A merge here is live everywhere
with no install step**, so any change to a skill's rules earns a cold read. A change to
`README.md` or a comment does not.

## 6. The record

`gh issue list --search` before a pass, one `gh issue create` for the *optionals* that
survive it, and the argument in the PR body beside its own diff.

The known-flake list: none. Every red on `main` is a revert.

## Also, because the tests dimension acts on it

The guards run in CI on GitHub and nowhere else automatically. Locally they are
`python -m pytest tests/ -q`, and a green there is the whole suite — this repository has
no second runner and no browser tier.
