---
name: mbi-handoff
description: How work goes to a builder agent that runs outside this session (GLM in ZCode today, any coding agent later), and how its pull request is reviewed. Claude writes the task as a GitHub issue the builder can do alone. The issue states one goal, names the files, spells out every case, names the check that proves the work, and says how to deliver it. Claude then reviews the builder's PR, one round after another until it is clean, in comments the builder can act on. Use when the owner asks for a task or an issue for GLM or another builder («اكتب issue لـ GLM», «قسّم الشغل ده لمهام لـ GLM», «جهّز مهمة لـ GLM»), and when the owner asks for a review of a pull request a builder opened («راجع PR رقم كذا»), together with `mbi-review`.
---

# Handing work to a builder

A builder is a coding agent that builds what Claude plans: GLM in ZCode today, another
agent later. In this way of working it runs **outside the session**:
1. The owner tells it «اشتغل على issue 12», and it builds, tests and opens the pull request.
2. The owner asks Claude, in any session, to review the PR.
3. The owner tells the builder to fix the comments.
4. Steps 2 and 3 repeat until the PR is clean.

The issue and the review comments are all the builder ever reads from Claude, so each must
be **complete on its own**. A builder left to guess loses the task's context and drifts.
The owner's words, 2026-12-13: «لازم نديله الشغل task اجزاء صغيرة وليست كتل ضخمة».

In the other way of working, Claude runs the builder itself, inside the session. That is
`mbi-delegate`, and it writes the same issue and reviews in the same way.

## 1. Split the work

- **Claude plans, the builder builds.** Settle the plan with the owner first, record
  their word on it as `mbi-record` says, and put every open decision to them as choices.
  A builder never decides; when it has to, the task was not ready.
- **One task: one issue, one pull request, one goal.**
- **Small: about 200 changed lines at most, tests included.** Measured on 2026-12-13: a
  task of about 20 lines of code and 40 of tests took GLM 20 turns and 11 minutes, and
  its PR passed CI on the first push. Read the builder's log first (section 5): while
  its rounds to clean stay above two, make the next task smaller than the last.
- **Name every file the task may change, and never put one file in two open tasks.**
  The two PRs would conflict, and the second builder would build on the old file.
- **Everything the builder needs is in the issue.** It must not need to read the project
  to know what to build. Where it has to follow existing code, name the function or the
  file to mirror.

## 2. Write the issue

Title: an imperative sentence of what gets built, under 70 characters. Body:

```markdown
**Goal**
One or two sentences: what the change is for.

**Files**
- `path/to/module.py`
- `tests/test_module.py`

**What to build**
1. Each rule, numbered, with its exact inputs and outputs.

**Architecture**
- Which part each file is, and the architecture's rules this task must keep. They stand in for
  the document `AGENTS.md` names, so do not open it.

**Tests**
- Each case by name: the input and the expected result, the refusals included.

**Done when**
- `<the check>` passes.
- Only the files under **Files** changed.

**Out of scope**
- What a careful builder might add and must not.

**Size**
About N lines of code and M of tests.

**How to deliver**
(the block below, filled in)
```

- **Carry the architecture the task needs.** The document is at the address `mbi-merge-path`
  gives under *The architecture every project follows*. A builder run by `mbi-delegate` has
  no network, so quote the rules that bind these files word for word, with the address and
  the commit they were read at. Only those rules, never the whole document.
- **Spell out characters, ranges and edge cases.** "Spaces" is not a rule. Say U+0020
  only, or U+0020 and U+00A0, and what a tab or a line break does. Measured on
  2026-12-13: a task said "spaces" and "digits", the builder chose for itself, and every
  finding of the review that followed came from those two words, not from the builder.
- **Give no formatting rule the repository does not check,** such as a line width or
  where to wrap. Where the layout of a line matters, give the exact text, already
  wrapped. Measured on 2026-12-14: rules of "120 characters" cost GLM 10 of 16 searches
  in one Xadd-in task and about 12 of 38 in the next, and a rule of "92 characters" cost
  4 of 30 in mbi-skills (#102).
- **The Tests list is the whole test plan.** The builder writes the tests it names and no
  others. Before the issue goes up, take each numbered rule under **What to build** and
  name the test that fails when that rule breaks. A rule that applies to every state, row
  or kind gets a case for each one, not only for the ones whose values changed. A rule with
  a refusal gets a case for the refusal. And an input that a check earlier in the code
  would stop gets a case that reaches the rule under test. Measured on 2026-12-14: in three
  Xadd-in tasks, each case missing from the list was missing from the pull request, and its
  review ranked it should fix (#93).
- **Prescribe from the one source.** Before a task prescribes a value or a rule, search the
  code for the place that already holds it: a name, a limit, a sentence, the function that
  decides. The task names that place, and the code and the tests' expectations both use it.
  A test that types a copy fails the code that keeps the rule once the source changes, and
  passes the code that breaks it. Type a value only where the value itself is what was
  approved, such as a sentence the owner approved word for word. Even then, build any part
  the project renames in one place by design, such as the product name, from that place.
  Measured on 2026-12-14: three Xadd-in tasks asked for a typed copy of the product's
  name, and each review ranked it should fix (#92).
- **Name every invisible or look-alike character by its code point, and ask for it in the
  code the same way** (`chr(0xA0)` in Python), never as the character itself. Invisible
  is a no-break space, a direction mark or a zero-width space. A look-alike passes for a
  character the task must tell it from: U+2212 for a hyphen, or the Arabic-Indic U+0663
  for the Persian U+06F3, which share one glyph. Measured on 2026-12-13: GLM wrote a
  literal U+00A0 into the source, then spent 15 of its 43 edits on changes that came out
  identical, and built a backslash from `chr(92)`. Other Arabic, and any text that reads
  as itself, stays as it is written: the owner's projects hold Arabic.
- **Name each file under Files by its full path from the repository's root, one per
  line.** `mbi-delegate`'s launcher takes each name in backticks there as one whole path,
  so a folder or a bare file name matches nothing, and a build that changes such a file is
  refused. Measured on 2026-12-14: a **Files** list that named a folder, then bare file
  names, had a correct build refused after 62 turns (#91).
- **Name the check exactly as this repository runs it.** The builder runs it before it
  pushes, and CI runs it after.
- **Say what is out of scope,** or a diligent builder adds it.
- **Read the repository's `AGENTS.md` first.** Where its rules for a builder contradict
  the block below (one written for `mbi-delegate`'s launcher says the builder has no
  GitHub access), settle it with the owner before the issue goes up.

The block that ends every issue follows. Fill in `<check>`, and change `main` where the
repository's default branch has another name. `<N>` is the issue's own number: open the
issue, then put the number in with `gh issue edit`, because a guessed one can close
another issue.

```markdown
**How to deliver**
1. `git fetch origin`, then `git switch -c task/<N>-<two-to-four-words> origin/main`.
2. Change only the files under **Files**. If the task is unclear, or needs another file,
   save your work first, then ask in a comment on this issue (`gh issue comment <N>`) and
   stop. To save it: commit it, `git push -u origin HEAD`, and `gh pr create --draft --base
   main` with this issue's title. The body says `Waits on <owner>/<repo>#<N>: <what>`, lists
   what is not done yet, and ends with the two lines of step 4. With nothing changed yet,
   only ask.
3. Run `<check>` until it passes, and commit.
4. `git push -u origin HEAD`, then `gh pr create --base main` with this issue's title.
   The body says what changed and the check's result, and ends with two lines:
   `Closes #<N>` and `Builder: <your name and model>`. If your draft is already open, write
   its body again that way, and run `gh pr ready`.
5. Never merge, never push to `main`, never force-push, and never close an issue or a
   pull request.
```

The `Builder:` line tells a session asked to review the PR that a builder wrote it, and
which one.

## 3. What the owner is told the first time

- **In ZCode, open a clone that no Claude session works in.** The builder switches
  branches in its working tree, so a session sharing that tree would find its files
  changed under it.
- **The words to use:** «اشتغل على issue <N>» to build, and «صلّح تعليقات PR <N>» to
  answer a review. Not «راجع التعليقات»: a builder that has the owner's skills, as ZCode
  does once they are imported, also has `mbi-review`, so "review" can start a review instead
  of the fixes.
- **The builder works on GitHub as the owner,** through the owner's `gh` login. Private
  repositories on the free plan have no branch protection, so only the rules in the issue
  stop it from merging or pushing to `main`. Everything it reads goes to its provider's
  servers, so keep secrets and customer data out of its tasks.

## 4. Review the builder's pull request

When the owner asks for it («راجع PR <N>»):

1. **Run the `mbi-review` gate as it stands:** the record, the green by head SHA, reviewers
   by weight. The task issue, with the plan the owner approved, is the source the
   requirements dimension judges against. The PR body is the builder's claim. Post each
   reviewer's verdict and brief on the task issue, not on the PR: the builder reads the
   PR, and a verdict there hands it the reviewer's method.
2. **Post one review on the head SHA, with the event `COMMENT`.** The builder opened the
   PR under the owner's account, and GitHub refuses an approval or a request for changes
   on one's own PR.
   - Each finding goes on its line, and its comment opens with its rank: **must fix** or
     **should fix**. A finding with no line goes in the summary.
   - The **optionals** go in one issue, as `mbi-review` says. The summary links it, and the
     builder is not asked to fix them in this PR.
   - Each comment asks for the change and the test that proves it, and leaves out how the
     reviewer found it. Measured on 2026-12-13: a summary that said the reviewer had traced
     mutants by hand got a builder that wrote a mutation harness of its own, and its round
     ran out of turns before it made a single commit.
3. **The summary opens with the counts and the SHA,** like "must fix 1 · should fix 2 at
   `<sha>`", and ends with the block below.
4. **Clean is `mbi-review`'s: no must fix and no should fix.** The summary then says "Clean
   at `<sha>`". Who merges is `mbi-merge-path`'s *Who merges, and when*.

The block that ends a review that is not clean:

```markdown
**How to answer this review**
1. `gh pr checkout <N>`, then read every comment: `gh pr view <N> --comments`, and the
   comments on lines: `gh api --paginate repos/{owner}/{repo}/pulls/<N>/comments`.
2. For each **must fix** and **should fix**: fix it, or say why not. Answer in that
   comment's own thread:
   `gh api -X POST repos/{owner}/{repo}/pulls/<N>/comments/<id>/replies -f body="<answer>"`.
3. Run `<check>` until it passes, commit, and `git push` to the same branch. Open no new
   pull request.
4. Then post one comment on the pull request that says what changed. If you have to stop
   with a question, commit and push what you have first, then say in that comment what you
   ask and what is not done yet.
5. Never merge, never push to `main`, never force-push, and never close an issue or a
   pull request.
```

**The next round** reviews what the new commits changed, and each answer. An answer
closes its finding only with a fix or with a reason that holds. A reason for keeping a
departure from the owner's words, or from the plan they approved, goes to the owner, never
accepted for them. As `mbi-review` says, only the reader whose blocking finding the round
answers reads again, and only the new commits.

**Three rounds that end not clean: stop, and put it to the owner.** At that point the
task was too big or unclear. The cure is a smaller or a clearer task, not a fourth round.

## 5. Learn from every pull request

The owner's words, 2026-12-13: «لازم نطور المهارة باستمرار لتلاشى الاخطاء».

When a PR is clean, or stopped, add one comment to the builder's log: the issue
`Builder log: <builder>` in `muhammadbayoumi/mbi-skills`. Search for it first
(`gh issue list -R muhammadbayoumi/mbi-skills --state all --search "Builder log in:title"`),
and create it only once. The comment gives:
- the PR, the task's size, and the rounds it took to be clean;
- each must fix and should fix, with its cause:
  - **task**: the issue was unclear, wrong or incomplete;
  - **rule**: the builder broke the delivery block or the task's scope;
  - **size**: the task was too big;
  - **builder**: a plain mistake.

**Rounds to clean is the measure.** When it stays above two, the tasks get smaller. A
**task** or **rule** cause seen a second time is a signal for this skill. Record it with
`mbi-feedback`, so that the template or the delivery block gains the line that would
have prevented it.
