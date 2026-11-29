# mbi-skills

The Claude Code skills that are the same in every project, kept in git so they can be
changed the way code is changed — in a branch, with a review, and with a way back.

| skill | what it is |
|---|---|
| `record-it` | where work is kept: the command for each kind of record and each kind of question |
| `review` | the four dimensions, the ranks, the merge gate and what a pass may spend |
| `i-have-adhd` | how output is shaped, on request |

## How it reaches the projects

One clone, and `~/.claude/skills` is a **directory junction** into `skills/` here:

```
cmd /c rmdir "%USERPROFILE%\.claude\skills"
cmd /c mklink /J "%USERPROFILE%\.claude\skills" "%USERPROFILE%\Desktop\Claude\mbi-skills\skills"
```

No admin rights are needed, and the loader follows it — measured on 2026-09-18 by
junctioning a probe skill in and watching it appear in the session's skill list.

There is no install step and no update step. A merge to `main` here, pulled into this
clone, is live in every project immediately. **That is the whole point, and it is also
the hazard**: develop in a worktree, so the skill a running session is using never
changes under it.

Removing the junction is `cmd /c rmdir` on the link, which deletes the link and leaves
this repository alone. Never `Remove-Item -Recurse` a junction.

## Changing a skill

It is reviewed by the gate it defines. Branch, change, PR, and run the `review` skill
over the diff — `.claude/review-profile.md` is this repository's half of it.

## Two rules that come from the sharing

- **No BOM, ever.** A UTF-8 BOM before the front matter makes Claude Code skip the skill
  **in silence** — no error, no warning, just an absent skill. PowerShell 5.1 writes one
  whenever `Set-Content -Encoding utf8` is used. `tests/test_skills.py` refuses it.
- **No `file:line` in a skill.** A citation is true in the repository it was written in
  and false in the next one, and nothing here can check it. Project-specific knowledge
  goes in that project's `.claude/<skill>-profile.md`, where that project's own suite
  verifies it.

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

## The guards

`tests/test_skills.py`, run by CI on every push and pull request: no BOM, front matter
that parses and carries `name` and `description`, a name that matches its directory, no
`file:line`, and a floor so an empty glob cannot pass the file silently.
