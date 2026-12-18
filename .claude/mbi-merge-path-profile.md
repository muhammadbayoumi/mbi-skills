# Merge-path profile — mbi-skills

The project's half of the skill that sets out how work reaches the trunk. The skill is the
same file in every project and carries the path, the CI rules, branch protection, and
releases kept apart. This carries what it cannot know, and nothing else.

## 1. The repository and its trunk

`muhammadbayoumi/mbi-skills`, `User public`, trunk `main`. A repository on a user account
has no merge queue. The owner has not been asked about moving it into an organization;
the study made for Xadd-in is Xadd-in#743.

## 2. The path the owner chose

The no-overlap rule, `mbi-review`'s step 6, with its guard, step 7 (the owner's choice on
mbi-skills#183, 2026-12-17: «تنفيذ المووصى مع دراسة وحفظ الدراسة حتى لا ننسى الموضوع»).
`main` has no branch protection and no ruleset, so those two steps are the only checks.

## 3. The CI a merge waits on

`.github/workflows/ci.yml`, one job, `guards`, which runs `python -m pytest tests/ -q`.
Its triggers are push to `main` and `pull_request`. It has no `merge_group` trigger, no
docs-only skip (nearly every file here is a rule file the guards read, and the suite runs
in under a minute) and no concurrency group.

## 4. Who merges, and when

**A builder's pull request:** the session that reviewed it, once `mbi-review`'s gate is
clean and CI is green on its head SHA. The owner's words, 2026-12-14:
«كمل مع الاخذ فى الاعتبار البناء ل GLM والمراجعة والدمك لك».

**Any other pull request:** no rule is recorded for this repository, so the owner merges,
unless the owner, or the coordinator session the owner gave the final word between
sessions, tells the owning session to merge it on its issue or in its brief.

## 5. Releases

None. The skills are read from the clone at `main`; nothing is versioned, tagged or
shipped, and there are no release notes.
