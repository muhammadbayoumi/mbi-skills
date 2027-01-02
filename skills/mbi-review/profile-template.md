# Review profile — <project>

<!-- The template for a project's half of the `mbi-review` skill. Copy this file to
     `.claude/mbi-review-profile.md` at the root of the project's repository, replace every
     <…> and every instruction in italics, and delete these comment lines. If the
     repository's .gitignore ignores `.claude/`, change that line to `.claude/*` and add
     `!.claude/mbi-review-profile.md` after it: a negation under an ignored directory has no
     effect, and git never tracks the file.

     The numbered sections are the contract the skill reads: keep all six, with these
     headings and this numbering. A section that does not apply stays, and says "None"
     with the reason — the skill's report names a missing section as one it could not
     ground, and an empty one is indistinguishable from a forgotten one.

     Write standing facts only. A finding, a plan or a progress note goes in the
     project's record (section 6), never here. No `file:line`: a citation drifts, and
     a reviewer is told what to open, not where it was. No path from one machine, and no
     secret.

     When this template changes, every project's profile is brought into line with it;
     the skills session's sweep compares each profile's headings with these. -->

The project's half of the `mbi-review` skill. The skill is the same file in every project and
carries the dimensions, the ranks, the gate and the budget. This carries what it cannot
know, and nothing else.

## 1. The rules document

*The file whose rules and preferences decide every close call and every recommendation a
review makes — the project's `CLAUDE.md`, `CONTRIBUTING.md` or equivalent — and what it
says DRY means here. If a generated copy of it exists, say it is a copy and that the
original is edited; the closing note on generated copies names the tool.*

*What the one documentation pass on that file asks of each added line, if the file says
how it evolves.*

## 2. The controls whose lines a reviewer opens

The architecture dimension says which of these it opened:

*One line per control this project adds to the four the skill holds everywhere (untrusted
input reaching a query unparameterised, a swallowed error, a second writer to a
single-writer resource, a secret in code — do not repeat those). Each line names the thing
a reviewer opens and the defect it guards against here: a boundary, an invariant, a
permission, the project's own lock or owner of a shared resource, a value corrected in the
wrong place.*

*Then the skill's four parts as this project names them: which folders, assemblies or
packages are the core, the project file, the host adapter and the interface, and which part
it does not have; and the dependency test that holds them, by its file. Where there is no
test yet, "None yet" and the issue that adds it.*

*Then what weighs **important** here beyond the skill's own row: the calculations, outputs
and shared parts where a mistake costs the user something they cannot see. "Nothing more"
where the skill's row covers it.*

## 3. The real scale the performance dimension judges against

*The real sizes, never a fixture's: rows, files, users, requests, bytes — whatever the
slow paths of this project are measured in — with where to re-count them, since numbers
age. "None" when the project has no runtime scale, with the reason; the dimension then
says it found nothing to judge rather than inventing a finding.*

## 4. Proving the environment, before any fan-out

*The commands that prove the code under review is the code that runs, for this
language and build: where the package, assembly or bundle under review resolves from, and
how to assert on a symbol the change itself added. Then what neither catches here — a
long-running process still serving an old build, a cached artifact, an installed copy.*

## 5. The surfaces a cold read crosses

*The boundaries a change can cross — processes, components, repositories, machines. A
change inside one surface does not earn a cold read; one that crosses does. Name any
surface whose crossing carries an extra duty, such as re-freezing a contract.*

*Where a change's twin can hide: the places that can decide the same rule, key, mapping,
status or config value as the change does, which the twin search covers.*

## 6. The record

*Where the record is kept and the command for each use: searching it before a pass, and
filing the optionals that survive one. Any trap in reaching it — an account, a token, a
tracker that is not the repository's.*

*Where the known-flake list is kept, with an open issue for each test or crash on it. The
gate re-runs a red trunk once only for what is on that list. "None" means every red is a
revert.*

<!-- Optional notes. Keep only those this project needs; delete the rest. -->

## Also, the generated copies and the merge

*Each generated copy and the tool that regenerates it — a conflict in a copy is settled
by running its tool, never by editing the copy. And what a head behind the trunk fails
here beyond a branch rule, such as a version check.*

## Also, whichever dimensions the table staffs

*A read that every change of some kind owes, whichever reviewers the table staffs — for
example, user-facing text read against the project's writing guide.*

## Also, because the tests dimension acts on it

*For the mutant runner beside the skill: the test command, with `{test}` where one test's
filter goes; and, where the `dotnet test` defaults do not fit, the patterns of a run that
passed, of a failed test, of its message, and of a run in which no test ran.*

*Suites the main test runner never reaches, browser or integration tiers that a local
green does not run, and anything else that makes a tests verdict cover less than it
sounds like. Where a failure of the project's UI code opens a modal dialog, how a mutant
of that code runs on a desktop of its own, with a kill timeout: the runner's `--launcher`
and `--timeout`.*
