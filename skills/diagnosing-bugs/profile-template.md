# Diagnosis profile — <project>

<!-- The template for a project's half of the `diagnosing-bugs` skill. Copy this file to
     `.claude/diagnosing-bugs-profile.md` at the root of the project's repository,
     replace every <…> and every instruction in italics, and delete these comment lines.
     If the repository's .gitignore ignores `.claude/`, change that line to `.claude/*`
     and add `!.claude/diagnosing-bugs-profile.md` after it: a negation under an ignored
     directory has no effect, and git never tracks the file.

     The numbered sections are the contract the skill reads: keep all three, with these
     headings and this numbering. A section that does not apply stays, and says "None"
     with the reason.

     Standing facts only. A diagnosis, a finding or a plan goes in the project's record,
     never here. No `file:line`, no path from one machine, no secret.

     When this template changes, every project's profile is brought into line with it;
     the skills session's sweep compares each profile's headings with these. -->

The project's half of the `diagnosing-bugs` skill. The skill is the same file in every
project and carries the loop, the hypotheses, the probes and the stop. This carries what
it cannot know, and nothing else.

## 1. The loops this project has

*The harnesses a loop can be built on here, and the command that runs each: the test
runner and its tiers, a browser harness, a replay or snapshot tool. The fixtures, frozen
copies of real input and stored data a loop may use, and where each lives.*

## 2. What a loop never runs against

*Everything here a loop could harm or that changes under it — a live site, a production
database, a shared account, the owner's own files — and the reason for each. "None" only
when the project touches nothing outside this machine.*

## 3. Where the evidence is

*Where a symptom is checked first, and why (for example the stored value before the code
that shows it); the logs, what each records and what it drops at the level the owner's
build runs; how the owner hands over a captured artifact; and any environment that is
not what it looks like, such as a shell whose writes outside the repository never reach
the machine.*
