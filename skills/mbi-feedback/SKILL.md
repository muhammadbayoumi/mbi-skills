---
name: mbi-feedback
description: Record that a skill failed, went stale, misfired, or is missing, so the skills repository can fix it. Use the moment the owner corrects something a skill told you to do, a skill's step is wrong or impossible here, a skill should have loaded and did not (or loaded when it should not), you do the same multi-step procedure by hand a second time with no skill for it, or a session asks you what went wrong with the skills. Also on "report this skill", "the skill is wrong", "we need a skill for this".
---

# Skill feedback

The shared skills are read by every project on the machine and written in one place:
the `mbi-skills` repository. A session that hits a problem with one **records it there
and carries on**. It does not fix the skill, and it does not keep the problem to itself
— a correction held only in a session's context dies with the session, and the next
project pays for it again.

## What counts as a signal

Record one of these, and nothing softer:

| kind | what happened |
|---|---|
| `wrong` | a skill's instruction was followed and the result was wrong, or the owner corrected it |
| `stale` | a step names a command, flag, tool, file layout or model behaviour that no longer exists or changed |
| `missed-trigger` | the task was a skill's job and the skill did not load |
| `false-trigger` | a skill loaded for a task that was not its job |
| `project-bound` | a shared skill assumes something true in one project and false in this one |
| `gap` | the same procedure was done by hand for the second time and no skill covers it, or the owner asked for one |

"The skill could be worded better" is not a signal. A signal has an event behind it.

**A project's own skill is that project's business.** A problem in a skill under the
project's `.claude/skills`, or a new skill that would only make sense there, is handled
in that project by its own rules. It is a signal here only when the skill, or the fix,
would read the same in another project — then it is a `gap`.

## How to record it

1. **Search first.** `gh issue list -R muhammadbayoumi/mbi-skills --state all --search "<skill name> <two words of the problem>"`.
   If it is already there, **comment on that issue** with this occurrence. A second
   occurrence in a second project is the strongest evidence the record can hold, so do
   not skip the comment because the issue exists. **If that issue is closed, reopen it
   after commenting** — `gh issue reopen <number> -R muhammadbayoumi/mbi-skills` — or
   nobody reads the comment: the skills session lists the open ones.
2. **Otherwise open one**, labelled `skill-feedback`. One line, so it runs in either
   shell:

   `gh issue create -R muhammadbayoumi/mbi-skills --label skill-feedback --title "[<skill, or new>] <what happened, in one line>" --body-file <file>`

   The body, in this order:

   - **Skill** — its name, or `new` for a gap
   - **Kind** — one from the table
   - **Project** — the repository it happened in
   - **Version** — `git -C "$HOME/.claude/skills/<skill>" rev-parse --short HEAD`, with
     `mbi-review` for a gap: which text of the skill this happened under. Ask the skill's own
     folder, which answers however the link to this repository is made
   - **What happened** — the event, with its evidence quoted: the owner's correction in
     their own words, or the command and the output it gave. Evidence, not a summary
   - **What was expected** — what the skill should have said or done
   - **Portable?** — would the fix read the same in any repository, or is it this
     project's fact? If the second, say which project profile it belongs in
   - **Proposed change** — only if you have one; an issue with no proposal is complete

3. **If `gh` cannot reach the repository**, write the same body to
   `~/.claude/skill-inbox/<yyyy-mm-dd>-<skill>-<slug>.md` and say so. The skills session
   reads that directory as well.
4. **Tell the owner in one line** — the issue link or the inbox path — and go back to
   the task.

## What a recording session does not do

- **It does not edit a shared skill.** `~/.claude/skills` is live in every project the
  moment a file changes, including under sessions that are mid-task. Changes go through
  the skills repository, on a branch, past its guards.
- **It does not stop the task.** Work around the problem, record what the workaround
  was, and continue.
- **It does not put a secret in the record** — no token, password, key or connection
  string, even when it is part of the failing output. Cut it and say it was cut.
- **It does not record a project's private rule as a shared defect.** If the answer is
  "this project does it differently", the fix is a line in that project's
  `.claude/<skill>-profile.md`, and the kind is `project-bound`.

## When the skills session asks

A message that asks what went wrong with the skills in this session gets the same
fields back, one block per event, and **"nothing" when nothing happened** — an invented
finding costs a pass in the skills repository and teaches it to discount this channel.
Answer from what happened in this session only, and never from what a skill's text
looks like on a re-read.
