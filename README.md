# mbi-skills

The Claude Code skills that are the same in every project, kept in git so they can be
changed the way code is changed — in a branch, with a review, and with a way back.

| skill | what it is |
|---|---|
| `mbi-record` | where work is kept: the command for each kind of record and each kind of question |
| `mbi-review` | the five dimensions, the four parts every project keeps separate, the ranks, the merge gate and what a pass may spend |
| `mbi-merge-path` | how work reaches the trunk, set up on a project's first day: the merge queue or the no-overlap rule, CI that skips the code suite on docs-only changes, the guard after each merge, who merges, and releases kept apart; and the pointer to the owner's platform architecture that every project carries |
| `mbi-delegate` | how Claude runs a builder agent from inside the session (GLM today): a launcher gives it a worktree, keeps the session's credentials out of its tools, checks its work and opens the PR, and Claude reviews it until it is clean |
| `mbi-design` | how anything a user sees or does is designed before it is built: the base, its departures, the mock-up and its review |
| `mbi-diagnose` | how a bug is diagnosed before it is fixed: a loop that goes red on the symptom, hypotheses that predict, and a stop for the owner's word |
| `mbi-ask` | how an open decision goes to the owner: as choices, the recommended one first; a page drawn from the project's model first where the choice has to be seen; and the answer on the record |
| `mbi-feedback` | how any session, in any project, records that a skill failed, went stale or is missing |
| `mbi-handoff` | how work goes to a builder agent outside the session (GLM in ZCode today): a task it can build alone from the issue, and a review of its pull request in comments it can act on |

Every name starts with `mbi-`, the family the owner chose on 2026-12-14 (#64). No native
skill or command of Claude Code, Codex, Kimi, ZCode or Antigravity starts with it, so none
shadows one of these and none of these shadows one. A new skill takes the same prefix.

The owner reads [`skills.ar.md`](skills.ar.md): one Arabic page with a section for every
skill here, this repository's own included. A change that adds, renames or removes a
skill, or changes what one does, changes its section in the same PR. A guard refuses the
first three when they leave the page behind; the fourth rests on the review.

## How it reaches the projects

One clone, and `~/.claude/skills` is a **directory junction** into `skills/` here:

```
cmd /c rmdir "%USERPROFILE%\.claude\skills"
cmd /c mklink /J "%USERPROFILE%\.claude\skills" "<this clone>\skills"
```

The first line is for a link that is already there; on a new machine there is nothing to
remove. **The link is per machine and nothing recreates it** — a clone with no junction
is a repository of skills that no project can see, which is how this one sat after a
move to a new machine, until it was noticed on 2026-11-26.

**One junction for the folder, never one per skill.** A junction per skill serves only
the skills that existed when it was made, and `git -C "$HOME/.claude/skills"` stops
finding the repository. On 2026-12-01 a session linked the four skills of that day one
by one, to keep a folder of its own beside them. `diagnosing-bugs`, merged four days
later, then reached no session until the sweep of 2026-12-09 found it (#40).

**Claude Code writes into that folder too.** A terminal session signed in with a
claude.ai account downloads the account's skills into `~/.claude/skills/synced/`
(`"syncClaudeAiSkills": false` in user settings turns it off). Through the junction that
is `skills/synced/` here, which git and the guards ignore (#16). Before the link exists,
the same download makes `~/.claude/skills` a real folder, and both lines above fail on
it. Only when `dir /a "%USERPROFILE%\.claude"` lists `skills` as `<DIR>`, not
`<JUNCTION>`, and it holds nothing but `synced`: `cmd /c rmdir /s /q` it and make the link;
the next session downloads it again. Anything else, stop and look.

No admin rights are needed, and the loader follows it — measured on 2026-09-18 by
junctioning a probe skill in and watching it appear in the session's skill list.

There is no install step and no update step. A merge to `main` here, pulled into this
clone, is live in every project immediately. **That is the whole point, and it is also
the hazard**: develop in a worktree, so the skill a running session is using never
changes under it.

Removing the junction is `cmd /c rmdir` on the link, which deletes the link and leaves
this repository alone. Never `Remove-Item -Recurse` a junction.

The machine carries one more thing outside this repository, and a new machine needs it
again: this section in `~/.claude/CLAUDE.md`, which every session reads whatever skills
it has loaded. It is the only standing instruction against editing a live skill in
place — `mbi-feedback` says the same, but only once something has triggered it.

```
## Shared skills

The skills in `~/.claude/skills` are shared by every project and are written in one
place, the `muhammadbayoumi/mbi-skills` repository. They are a junction into its clone:
**never edit them in place** — an edit is live in every project at once.

When a skill tells you something wrong or out of date, fails to load for its own job,
assumes something untrue in this project, or when you do the same multi-step procedure
by hand a second time with no skill for it: record it with the `mbi-feedback` skill
and carry on with the task. If that skill is not in your list, open an issue on
`muhammadbayoumi/mbi-skills` labelled `skill-feedback` with the event and its evidence.

A project's own facts — paths, numbers, tools, conventions — do not belong in a shared
skill. They go in that project's `.claude/<skill>-profile.md`.

Work on the skills themselves happens in that repository, and starts by reading its
`.claude/skills/mbi-steward/SKILL.md`.
```

## Changing a skill

It is reviewed by the gate it defines. Branch, change, PR, and run the `mbi-review` skill
over the diff — `.claude/mbi-review-profile.md` is this repository's half of it.

## How the skills stay current

A loop with two halves, because the place a skill fails is never the place it is fixed.

- **Every session reports.** The shared `mbi-feedback` skill has a session record a
  signal — a wrong step, a stale command, a missed or false trigger, a project
  assumption, a procedure done by hand twice — as an issue here labelled
  `skill-feedback`, or in `~/.claude/skill-inbox/` when GitHub is out of reach. It
  records and carries on; it never edits a shared skill.
- **One session stewards.** `.claude/skills/mbi-steward` is this repository's own
  skill: prove the junction, read the issues and the inbox, search the other sessions'
  transcripts and ask them directly, check each project's copies for drift, triage
  every signal to one of four ends, and change the skill on a branch. Each sweep leaves
  an issue labelled `sweep`, which is where the next one starts.

A signal with no event behind it is closed, and a rule with no event behind it is cut.

## Three rules that come from the sharing

- **No BOM, ever.** A UTF-8 BOM before the front matter makes Claude Code skip the skill
  **in silence** — no error, no warning, just an absent skill. PowerShell 5.1 writes one
  whenever `Set-Content -Encoding utf8` is used. `tests/test_skills.py` refuses it.
- **No `file:line` in a skill.** A citation is true in the repository it was written in
  and false in the next one, and nothing here can check it. Project-specific knowledge
  goes in that project's `.claude/<skill>-profile.md`, where that project's own suite
  verifies it.
- **No path from one machine.** `C:\Users\<name>\…` is true on the machine it was typed
  on. `tools/break_guards.py` carried one, and on the next machine it could not start.
  Say `~` or `%USERPROFILE%`, or resolve the path from the file's own location. Inside a
  command line it is `"$HOME"`: Windows PowerShell hands `~` to a program as it stands,
  and `git -C ~/.claude/skills` then fails there while it works in Git Bash.

## What belongs here, and what does not

**Every skill lives here, and a project keeps only its profiles** — the owner's decision of
2026-11-28, after a project's own `review` and the shared one shadowed each other (#3).
Two homes for one skill are two writers.

What is one project's — its paths, numbers, labels, legacy records — goes in that
project's `.claude/<skill>-profile.md`, built from the `profile-template.md` beside the
skill; the skill itself reads the same in any repository. `review` was split that way
first, then `record-it`. A project's own copy of a skill is deleted last: only once the
shared skill and the project's profile are both merged and the junction is live, or the
project loses the skill in between. The same change points any guard of the project's
that names the copy at the profile instead.

## The context-line hook

`tools/context_line.py` tells a session its context once it is past about 300k (#198), so it
makes the record current before the app compacts, as `mbi-record` says. Its line has to stay
below the point where the app compacts, about 33k under the session's window. It runs from
the user's settings on `PostToolUse` and `UserPromptSubmit`, as `python "<this
clone>/tools/context_line.py"`. It never blocks, and on anything it cannot read it prints
nothing. `tests/test_context_line.py` covers it.

## The guards

`tests/test_skills.py`, run by CI on every push and pull request, over the shared skills
and this repository's own: no BOM, front matter that parses and carries `name` and
`description`, a name that matches its directory, no `file:line`, no path inside one
machine's user profile anywhere in the repository, git ignoring `skills/synced/`, a
section of `skills.ar.md` for each skill and for no other, and a floor under each glob so
an empty one cannot pass the file silently.

Locally it is `python -m pytest tests/ -q`, after `python -m pip install pytest` on a
machine that has never run it. `tools/break_guards.py` breaks each guard on purpose and
names the test that catches it; it rewrites the tree it stands in, so it refuses to run
in the clone the junction serves.
