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

**Any pull request, a builder's included:** Xadd-in's merge session, once `mbi-review`'s
gate is clean and CI is green on its head SHA. Asked on 2027-01-02 who merges here, the
owner chose «جلسة الدمج (موصى به)», which read: «نفس جلسة دمج Xadd-in تدمج أي PR في
mbi-skills بعد مراجعة نضيفة واختبارات ناجحة، من التلاتة دول واللي بعدهم. القاعدة المكتوبة
تتعدل.» It replaces the rule of 2026-12-14, by which the session that reviewed a builder's
pull request merged it, and it answers mbi-skills#194.

With no merge session live, the skill's default holds: the owner merges.

## 5. Releases

None. The skills are read from the clone at `main`; nothing is versioned, tagged or
shipped, and there are no release notes.
