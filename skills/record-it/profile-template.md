# Record profile — <project>

<!-- The template for a project's half of the `record-it` skill. Copy this file to
     `.claude/record-it-profile.md` at the root of the project's repository, replace every
     <…> and every instruction in italics, and delete these comment lines. If the
     repository's .gitignore ignores `.claude/`, change that line to `.claude/*` and add
     `!.claude/record-it-profile.md` after it: a negation under an ignored directory has
     no effect, and git never tracks the file.

     The numbered sections are the contract the skill reads: keep all four, with these
     headings and this numbering. A section that does not apply stays, and says "None"
     with the reason.

     Standing facts only. A finding, a plan or a progress note goes in the record itself,
     never here. Nothing the skill already says — only where this project departs from
     it. No `file:line`, no path from one machine, no secret, no token.

     When this template changes, every project's profile is brought into line with it;
     the skills session's sweep compares each profile's headings with these. -->

The project's half of the `record-it` skill. The skill is the same file in every project
and carries the commands for each kind of record and question. This carries what it
cannot know, and nothing else.

## 1. Where the record lives

*The tracker this project's work is recorded in, and the exact way to reach it: this
repository's issues (the default — then say so), another repository's (`-R <owner>/<repo>`,
and `GH_REPO` for `gh api`), or another tool and its commands. Who can read it: a public
record can quote nothing a stranger should not see.*

## 2. How this project records

*Where it departs from the skill's defaults, and nothing more: what a milestone stands for
here (a plan, a handover, a queue waiting on the owner), the form the owner's approval of
a plan takes, so an approved plan is told apart from one that is only recorded (a label,
the owner's own comment, a milestone), what each label family means and when a session
applies one, whether findings are separate issues or items inside a tracking issue, how a
handover is titled and closed. "None — the skill's defaults" when it
does not depart.*

## 3. Legacy records

*Every markdown record the project has besides its tracker: a backlog, a plan, a review or
decision document, an old numbering scheme that code comments cite. For each: where it
lives; what was still open in it and the issue that now carries it; how a session reaches
an entry (from its number, where entries have one: which file holds which prefix, and as
a heading or a table row); and that nothing new is added to it. "None" when the project
has none.*

## 4. Artifact pages

*Where a page published from a session is committed: the docs branch, and the path on it,
one folder a page (`docs/<area>/pages/<date>-<name>/`, say). What this project keeps out
of its repository, and so keeps private, beyond the personal data, the owner's screenshots
and the copyrighted material no project commits. "None" with the reason when the project
publishes no pages.*
