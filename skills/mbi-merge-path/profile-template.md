# Merge-path profile — <project>

<!-- The template for a project's half of the skill beside it. Copy this file to
     `.claude/mbi-merge-path-profile.md` at the root of the project's repository,
     replace every <…> and every instruction in italics, and delete these comment lines.
     If the repository's .gitignore ignores `.claude/`, change that line to `.claude/*`
     and add the same path after it with a `!` before it: a negation under an ignored
     directory has no effect, and git never tracks the file.

     The numbered sections are the contract the skill reads: keep all five, with these
     headings and this numbering. A section that does not apply stays, and says "None"
     with the reason.

     Standing facts only. A question, a study or an answer goes in the project's record,
     never here. A rule whose home is another document is pointed to, not restated. No
     `file:line`, no path from one machine, no secret.

     When this template changes, every project's profile is brought into line with it;
     the skills session's sweep compares each profile's headings with these. -->

The project's half of the skill that sets out how work reaches the trunk. The skill is the
same file in every project and carries the path, the CI rules, branch protection, and
releases kept apart. This carries what it cannot know, and nothing else.

## 1. The repository and its trunk

*The repository's `owner/name`, its owner type and visibility as `gh api repos/<owner>/<repo>`
prints them, the trunk's name, and whether a merge queue is available to it. Where the
owner was asked about moving it into an organization, the record of that answer.*

## 2. The path the owner chose

*Merge queue, the no-overlap rule, or no rule at all, with the record where the owner chose
it, quoted. For a queue, the value of each ruleset option the skill lists under "Branch
protection: the owner's action". For branch protection without a queue, which
check it requires, and that "require branches to be up to date" is off.*

## 3. The CI a merge waits on

*The workflow file and the name of the required gate check. How it decides that a change
is docs-only: which paths count as docs, and which tests cover docs and run either way, the
architecture pointer's among them.
Its triggers, `merge_group` included, and its concurrency. What else a head behind the
trunk fails here is the `mbi-review` profile's, and is pointed to, not restated.*

## 4. Who merges, and when

*Who merges a pull request that passed the gate: the owning session, the owner, or the
session that reviews a builder's work. Whether it merges without waiting for the owner's
word, with the owner's rule quoted from the record. Where no one is named, the skill's
*Who merges, and when* applies.*

## 5. Releases

*The session that cuts releases, the document that says how (point to its section), the
release workflow and its triggers, and the release notes file whose `## Unreleased`
heading a pull request writes under. Where the project ships nothing, "None" and why.*
