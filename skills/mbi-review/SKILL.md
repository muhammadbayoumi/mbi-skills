---
name: mbi-review
description: How a change is reviewed, and the gate it passes before it merges. Use before merging any code, tests or workflow change, and whenever a review is asked for by name or by description ("review this", "what is wrong with this PR", "is this ready", «مراجعة», «مراجعة نقدية لكل pr»). Also use before adding an assembly, a package or a feature, to place each piece of it: its section *The four parts* keeps core, project file, host adapter and interface separate in every project.
---

# Review

**The project's half of this skill is `.claude/mbi-review-profile.md`, at the root of the
repository the change is in. Read it first.** Where that file is absent, a project that
has not renamed it yet (muhammadbayoumi/mbi-skills#115) still keeps it under the skill's
old name, `.claude/review-profile.md`: read that one instead. It carries what this file
cannot know. Its sections, and what goes in each, are set out once, in
`profile-template.md` beside this file (`${CLAUDE_SKILL_DIR}/profile-template.md`); a
project without a profile builds one from a copy of that template. **A project with no
profile is reviewed on what is here and the report says so**, naming each section of the
template it could not ground — left unsaid, the performance dimension judges against
nothing and comes back clean.

The trunk is the branch pull requests merge into; the commands below write `main`.

Five dimensions, and every review covers all five, whether three readers share them, one
reader takes them all, or the session reads its own diff: *What a pass may spend* says
which.

- **architecture** — boundaries, coupling, data flow, bottlenecks, single points of
  failure, the security surface. Name the controls you opened the lines for: the
  profile's, and the four that hold everywhere — untrusted input reaching a query
  unparameterised, a swallowed error, a second writer to a single-writer resource, a
  secret in code. Then hold the change to *The four parts* below. A piece in the wrong
  part is a finding, and so is a new assembly or package with no row, a row loosened
  without the owner's recorded word, or a feature in a repository with no dependency test.
- **code quality** — module structure, DRY as the rules document defines it, error
  handling and the edge cases it misses, over- and under-engineering.
- **tests** — coverage gaps, assertion strength, missing edge cases, untested failure
  paths. The strongest finding here is a vacuous guard: a test that still passes when the
  code it claims to protect is deleted or inverted. Name the mutation that survives.
  Where the weight calls for broken guards (*What a pass may spend*), run the mutants with
  the runner beside this file, `${CLAUDE_SKILL_DIR}/mutants.py`, never a loop written by
  hand. Its table is the PR's kept-failures table, and goes in the PR body: one row for
  each mutant listed, with its outcome. A KILLED row is a test seen failing; every other
  row says why its mutant showed nothing. A survivor is called equivalent only after a
  search for every reader of the value it changes, each shown not to reach an output.
  Two weak guards to name as such: a test that only asserts a string appears in a source
  file catches the string's deletion, never the string ceasing to take effect; and a
  browser test that reads an animated or measured value once (a colour under a
  transition, a size before layout settles) passes on a fast machine and fails on a slow
  one, so it waits, with a bound, for the expected value instead.
  **A test the PR deletes is named in the PR, with where its behaviour is pinned now,** or
  with the source that removes the behaviour. The reader lists the deleted tests itself,
  from the whole PR's diff, and a fix that brings a behaviour back brings its test back: on
  Xadd-in#1626 nobody looked, and the gap was found after the merge (#229).
- **performance** — N+1 and query patterns, memory, caching, slow paths. Judge against
  the profile's real scale, never a fixture.
- **requirements** — whether the change does what was asked: all of it, and nothing
  nobody asked for. Judge it against the source of the request, never the PR body's
  account of it, which carries any misreading with it. The source is an approved plan
  (mbi-record says how one is told apart), or the owner's own words, word for word, where
  they are recorded or in the conversation they were said in. A reviewer cannot read
  another session's conversation, so the merging session hands it the source, never its
  own summary. Name the words the change departs from and each done criterion it leaves
  false. A departure is fixed or put to the owner, never accepted for them. A change with
  no source to judge against is reported unchecked, never clean, and put to the owner too.

Rank every finding, and **report nothing rather than pad it**. A padded review spends a
pass and teaches the next session to discount the output. **Only a fault the user or the
next task would meet blocks a merge** (the owner's gate, 2026-12-23 and 2026-12-26,
Xadd-in#328), so the rank says who meets it:

- **must fix** — the user meets it: a wrong number or drawing, a crash, lost input, a wrong
  refusal, a licence or access check that lets through what it must refuse, a secret or
  private data exposed, or a page that departs from what the owner approved.
- **should fix** — the next task meets it: a guard that protects nothing, a second place
  that decides the same rule, a piece in the wrong one of *The four parts*.
- **optional** — anything else, such as naming, structure or wording. It starts no round.
- **not an issue.**

A reviewer reads the diff and the repository. The PR body is a claim to check against
them, never a defence that settles a finding.

## The four parts

The owner's rule for every project, 2026-12-26 (mbi-skills#231): «طريقة البناء الموحدة برده
لازم تبقى عامة على كل المشاريع فكرة الفصل الى حددناه علشان متتنسيش بالخطا». Before code is
added or moved, each piece is placed in one part: **core**, **project file**, **host adapter**
or **interface**, or one of the shared parts the document below adds to these four, such as its
drawings and its data.

**What each part holds and never holds is not written here.** It is in the owner's platform
architecture: https://github.com/muhammadbayoumi/Xadd-in/blob/main/docs/platform/architecture.md.
Read it before you plan or review a feature, a new assembly or package, or a change that
moves code between parts, and answer the questions it opens with. The law behind it is
*Separation* in that repository's `CLAUDE.md`. Where the texts disagree, that `CLAUDE.md`
wins, then the document, then this section, and the difference is recorded with
`mbi-feedback`. With no network, hold the change to the rules its task quotes, and say in the
review that the document was not read.

This section adds what a review needs beside it:

- **The interface part is `mbi-design`'s to apply:** the design system the project's design
  profile pins, native controls and approved departures included. A project whose profile
  does not name Oxygen yet follows its profile; moving it is its own task.
- **A project's own names for the parts are in its profile's section 2.** A part it does not
  have is named there as absent, never built to fill the set. A piece that fits no part
  in the document either stays out of the core, and where it goes is put to the owner; the
  answer is written there too.

**A dependency test holds the rule, not memory.** It has one row for each production assembly
or package, naming everything that one may reference, the standard library included. It fails
on a reference its row does not allow, on an assembly or package with no row, and on one
product referencing another. The model is `tests/Modules.Tests/DependencyRuleTests.cs` in
`muhammadbayoumi/Xadd-in`. It reads the built assemblies; elsewhere the test reads the
imports or the package manifests. An assembly CI cannot build is held by a check on its
source instead.

References do not show everything. A second check reads each core's source and refuses file
and network calls (the model is `tests/RebarX.Core.Tests/CoreRuleGuardTests.cs` there), and
the reviewer looks for a rule or a calculation in the wrong part.

- **A repository with no such test gets one before its next feature,** as a PR of its own. The
  first rows record what the code references today. A reference the architecture forbids, one
  product's to another included, passes only by a mark in its row that names the issue that
  will remove it. The same PR fills the profile's section 2.
- **A new assembly or package gets its row in the PR that adds it.** Loosening a row, or
  removing or skipping the test, needs the owner's word.
- **Code from before the rule moves in a task of its own,** never as a side change.
- **A repository that builds no product,** such as one of documents or skills, needs no test,
  and its profile says so.

## When the owner asks for one

One dimension at a time, stopping after each for their word. Each issue is put to them as
`mbi-ask` says, with:

- the problem, with `file:line`
- two or three options, **including "do nothing"**, the recommended one first, its reason
  mapped to the preferences in the rules document
- per option: the effort, the risk, the blast radius, the maintenance burden

## The merge gate

**Green is not mergeable.** Run it before every merge of a code, test or workflow change.

0. **Read the record before you spawn anything.** The open issues, the branch's own PRs,
   and the comments on them — `gh issue list --search`, or whatever the profile names.
   The most expensive finding of the study that wrote this section was already written
   down: one `gh issue list` surfaced a recorded *must fix* that fourteen reviewer
   sessions had not found, because it was recorded rather than hidden in the code.

   **And search the whole tree for the change's twin.** For every rule, mapping, key,
   API path, status name or config value the change decides, search every surface the
   profile names, and the generated copies, for another place that decides the same
   thing. A second decider that disagrees, or can drift apart, is a *should fix* named
   with both `file:line`: one piece of knowledge has one source of truth. If the change
   does not touch the twin, file it as an issue. A reviewer reads the diff, so a twin
   outside the diff is found here or nowhere.
1. **Identify the green by head SHA, never by a tally.** A recorded green expires — a
   commit can land after the green that produced it. And a row count is an artifact of
   the CI config, not a number of checks: `gh pr checks` prints a row per run, so an
   unfiltered `on: push` doubles most rows, and it exits non-zero while any duplicate is
   still pending, which reads as red on a head that is green. Take `headRefOid`, then
   read the check-runs for that exact SHA and require each context by name.
2. **Reviewers after the green, never before it, and only as many as the change's weight
   earns** — see *What a pass may spend*. Each asks its own question of the same diff. A
   panel launched at a head whose CI then goes red bought nothing.
3. **Every finding on important work is tried before it is believed.** The merging session
   tries it, or an adversary agent where the session cannot. Whoever tries it opens every
   cited `file:line`, kills what the line does not support, and demands a demonstration for
   every blocking finding. It records **every kill with its reason**: the kill list is the
   only record of a true finding thrown away. **At every weight**, a finding that something is
   unused, dead or has no caller is believed only after a search of the whole tree — every
   surface the profile names, the authored sources and their generated copies, and the
   later branches of a stack — because a reviewer reads the files around the diff, and the
   caller is often on another surface.
4. **Fix what survives, push, review again.** On a branch that is not yours, what the
   pass finds goes back to its author; the merging session pushes no behaviour change it
   did not write.
5. **Clean means no must fix and no should fix.** A round that ends with neither ends the
   gate. The *optionals* go in one issue for the whole PR, never in a fix in the same PR.
6. **Merge on the green you have, unless the trunk has since changed one of the PR's
   files.** The owner chose this rule on 2026-12-17 («اوافق», mbi-skills#183). Xadd-in's
   trunk had taken 73 merges in a day, and a head that had to hold today's trunk kept
   chasing it. Right before merging, run this block whole, in one Git Bash call, with
   `green` set to the full SHA step 1 proved green:

   ```bash
   green=<the SHA step 1 proved green>
   git fetch origin
   git fetch origin "+refs/pull/<n>/head:refs/remotes/origin/pr/<n>"
   head=$(gh pr view <n> --json headRefOid -q .headRefOid)
   if [ "$head" != "$green" ] || [ "$(git rev-parse origin/pr/<n>)" != "$green" ]; then
     echo "the head is not the green SHA: back to step 1"; exit 1
   fi
   ci_base=$(git merge-base "$green" origin/main)
   comm -12 <(git diff --name-only --no-renames "$ci_base" "$green" | sort) \
            <(git diff --name-only --no-renames "$ci_base" origin/main | sort) \
     | { grep -vxF 'RELEASE_NOTES.md' || true; }
   ```

   Without the first fetch, `origin/main` is as old as the clone's last fetch, and the
   check passes on a trunk that has moved. A head that is not the green SHA stops the
   block: a commit pushed after step 1 is untested and unreviewed.
   - **`ci_base` is the merge base of the head and the trunk:** the newest trunk commit
     the head holds. The green of step 1 ran on the head, or, on a `pull_request` event,
     on the head merged with a trunk at least that new. So the second list holds every
     file the trunk changed that CI may not have tested with the PR. Never use the PR's
     recorded base SHA instead: it says what the trunk was when the PR was opened, not
     what the head holds.
   - **Every path counts:** added, changed and deleted files, and both paths of a rename
     (`--no-renames`). This holds whatever the file is: code, tests, docs, a workflow or a
     generated copy. One file is exempt: `RELEASE_NOTES.md` at the repository's root
     (the owner, 2026-12-17, «استثنِ RELEASE_NOTES», mbi-skills#185). Nearly every PR a
     user sees adds a line to it, so without the exemption nearly every such PR would
     count as overlapping. Lines that clash in it are still caught: git refuses the merge
     on a text conflict, and the merge runs CI again on the trunk (step 7). A file of the
     same name anywhere else, or a project's notes file under another name, still counts.
   - **If the block prints nothing,** merge on the existing green, without merging the trunk
     in: `gh pr merge <n> --merge --match-head-commit <the green SHA>` (`--squash` where
     the repository squashes). `--match-head-commit` refuses the merge if a push landed
     after the block above ran.
   - **If it prints any file,** merge `origin/main` into the head, push, wait for green
     on the new SHA, and run this step again on it.
   - **This path is open only where the trunk runs CI on every push.** Step 7 catches what
     no file list can: a clash between files that do not overlap, such as an API one side
     changes and the other calls. Check that the trunk's tip has a push run:
     `gh run list --branch main --event push --commit "$(git rev-parse origin/main)"
     --json databaseId -q length`. If it prints `0`, the trunk has no guard. Merge the
     trunk into the head as above, whatever the block printed, and say why in the report.
   - **A branch rule that requires an up-to-date head** refuses the merge whatever this
     step finds ("N of N required status checks are expected"). There, too, merge the
     trunk into the head as above. The profile names what else a head behind the trunk
     fails.
7. **After every merge, wait for CI on the trunk's merge commit. If it is red, and not
   only from a known flake, revert your own merge at once.** Each Bash call starts a fresh
   shell, so this block sets every name it uses. Run it whole:

   ```bash
   merge=$(gh pr view <n> --json mergeCommit -q .mergeCommit.oid)
   head=$(gh pr view <n> --json headRefOid -q .headRefOid)
   git fetch origin
   ci_base=$(git merge-base "$head" "$merge^1")
   echo "merge $merge  ci_base $ci_base"
   gh run list --commit "$merge" --event push --json databaseId,name,status,conclusion
   ```

   Wait on each run as the rule on waiting below says:
   `timeout 3600 gh run watch <id> --exit-status`, in the background.
   - **Every run green:** the merge stands.
   - **A run cancelled,** for example by a newer push in the same concurrency group:
     do not re-run it first, because a re-run in that group cancels the newer merge's
     run in turn. Wait for the same workflow's run on the newest trunk commit that holds
     yours (`git merge-base --is-ancestor "$merge" <its sha>`). Its green covers your
     merge. If it ends red or cancelled, `gh run rerun <your run's id>` and decide on that
     run.
   - **No run after 10 minutes** (this rule's own figure; a push run is usually listed
     within seconds): the guard did not run. File that as an issue and say so in the
     report.
   - **A run red, and every failure in it is on the project's known-flake list:** re-run it
     once, `gh run rerun <id> --failed`, and wait again. Green, and the merge stands. Red
     again, and it is the next case. The owner chose this on 2026-12-23, «موافق على تلات
     مراجعين وإعادة الفحص مرة واحدة» (Xadd-in#328): a known crash of the test host had
     reverted a merge whose tree was the green head's own, at about 40 minutes (#228). The
     profile says where the list is kept. Where it does not, search the project's record for
     the list before reading that as none. A test, or a crash, joins it only with an open
     issue of its own.
   - **Any other run red, or a project with no such list:** revert before doing anything
     else, whatever ran red before yours:

     ```bash
     git fetch origin
     git switch --detach origin/main
     git revert --no-edit -m 1 <merge>   # no -m 1 where <merge> has one parent (squash)
     git push origin HEAD:main
     ```

     Push the revert straight to the trunk. A revert PR would wait for its own CI while
     every other head is tested against a red trunk. If a branch rule refuses the push,
     open the revert as a PR and merge it as soon as it is green. If the push is refused
     because the trunk moved, `git rebase origin/main` and push again. If the revert
     conflicts, because a later merge builds on yours, do not force it: put it to the
     owner, naming both PRs. Then file the red run as an issue. Give the run's link, the
     failing job and test, your PR, and the merges the red commit holds that your PR's
     green did not: `git log --oneline <ci_base>..<merge>^1`, with the two SHAs the block
     above printed. The PR comes back as a new PR that reverts the revert, and passes
     this gate again.
   The guard is part of the merge. A session that hands over before it ends puts the
   merge commit and its runs in the handover, and the next session finishes the guard.
8. **Once the trunk is green, close what the merge finished.** The owner asked for a skill
   to do this on 2026-12-23, «اقفلهم مع تنبيه فى skill بعمل هذا الدور», when five finished
   issues were found still open (#226). Read every issue the PR names, and each one's parent:
   - **Its last part has merged:** close it, with a comment that lists each part and its
     merge SHA.
   - **A planned part is still to come:** the issue stays open. Once all that is left is a
     leftover, that moves to an issue of its own, which the closing comment names.
   - **An umbrella** closes when every issue it lists is closed.
9. **Then read the session's own size before taking the next PR.** One that needs what this
   conversation holds, as the parts of one stack do, is the same piece of work and is merged
   here at any size. Any other goes to a new session, as `mbi-record` sets out under *The
   session's own size*. Counted on 2026-12-13: one session that merged PR after PR ran 3,061
   turns, its context reached 966k, and it spent 1.33 billion tokens.

Rules that decide the outcome:

- **The report names each reviewer and its verdict, as a comment on the PR the moment
  each pass returns.** A verdict held only in a session's context dies with the session,
  and the next one runs the gate again. For one that returned no verdict, the report
  says which of three it was: it died, it timed out, or it was **refused before it
  started**. A report that cannot is a **failed pass, not an empty one** — all three read
  as "this dimension found nothing", and a refusal never reaches the runner at all, so
  the dimensions most likely to be blocked are the ones that touch secrets and identity.
- **A judging agent's full verdict goes to the PR from a file; the session keeps a
  summary.** The owner asked for this on 2026-12-17 («طبّق الإصلاح»). The evidence is on
  mbi-skills#132: sessions that owned a PR handed over after one or two steps, with five full
  verdicts in their context. #638's fourth owner stopped at 156k after one merge and one
  5-reviewer gate. The rule changes where the words are kept. It does not change what the
  gate checks: each dimension, rank and demonstration stays as it is.
  - **One file per agent.** The file is `verdict-<agent>.md` in the review pack, where
    `<agent>` is the reader (`user`, `code`, `tests`, or `all` where one reader takes the
    three), `adversary-<finding id>`, or `cold-read`. Re-runs and
    adversaries never share a file.
  - **A fixed shape.**
    - The first line is `verdict: <agent> · <model> · head <sha>`.
    - Each finding opens with a heading line that is exactly `### MUST-<n>`,
      `### SHOULD-<n>` or `### OPTIONAL-<n>`, with nothing after the number. The title goes
      on the next line. No other line in the file starts with `#` and a rank word.
    - The last line is `end of verdict`.
  - **The summary.** It carries:
    - the counts by rank;
    - one line for every MUST and SHOULD, by its id, giving the file and line, the defect
      and the demonstration;
    - the file's path.

    No cap applies to those lines. Anything else is kept to a few lines.
  - **The check, before the summary is believed.** The orchestrator runs two counts:
    - strict, `grep -E '^### (MUST|SHOULD)-[0-9]+$' <file>`;
    - loose, `grep -iE '^#+ *(must|should)' <file>`.

    The two counts must be equal. The ids the strict count prints must match the ids the
    summary lists, one by one. The first line's head must be a prefix of the full head SHA
    the pack was built from, and the last line must be `end of verdict`. If anything
    differs, the orchestrator reads the file in full.
  - **A missing verdict file, or one for an old head, means no verdict was returned.**
    The report says why, as for the three causes above.
    - A pass that died or timed out runs again once, and the re-run counts toward the
      agent ceiling below. If it fails again, its question is reported as failed.
    - A pass refused before it started is not re-run as it was. The report names the
      refusal, the same way as for the three causes above.
    - A file with no `end of verdict` from a reviewer that spent its hour budget is that
      reviewer's partial report. It is read in full, never restarted, as the budget rule
      below says.
    - A file with no `end of verdict` for any other reason is a dead pass.
  - **Posting.**
    - The comment is made by a script, without reading it into context: a header naming the
      reviewer and the model, then the brief, then the verdict file.
    - The script cuts private paths from all three. It replaces the scratchpad, the
      worktree and the home folder prefixes with `<scratchpad>`, `<worktree>` and `~`.
    - It is posted with `gh pr comment <n> --body-file`.
  - **What the session reads.** It reads only the MUST and SHOULD sections it acts on: the
    ones it fixes on its own branch, or quotes into the fix list on a builder's PR.
    - Optionals are filed by a script that copies the `### OPTIONAL-` sections into the
      issue, unread.
    - A reader that came back clean needs nothing more than its posted comment.
  - **Not for a run-only agent.** An agent whose task is to run what its brief lists (the
    cheaper model below) still returns its output whole. The orchestrator checks that
    output for itself.
- **A finding advances only with a demonstration**: a failing test, a quoted line whose
  own text shows the defect, or a counted query. Undemonstrated, it drops one rank and is
  filed.
- **Wait for a check without polling it.** Each look is a turn, and each turn reads the
  whole context again: counted on 2026-12-13, sessions had run 1,739 `sleep`s, 78 of them
  in one merging session. Where the app watches the PR and wakes the session, let it;
  otherwise run one bounded wait in the background — `timeout 3600 gh pr checks <n>
  --watch` (Git Bash) — and let its exit wake the session. The wait only wakes it: the
  green is still read by head SHA, as step 1 says. Before the wait starts, the work is on
  GitHub with what it waits on, as `mbi-record` says under *Before any wait*.
- **Review a part of a stack where it will run.** A part that nothing loads yet — a
  renderer, a stylesheet, a module the next part wires in — passes every test at its own
  head, because no test reaches it. Its reviewers also run their probes against the top
  of the stack, rebuilt on today's trunk, and a guard that only bites there is added in
  this part when it can be written here, or else in the part that wires it in.
- **Split before the review, not after.** Over 1,000 changed lines outside the tests and
  fixtures, split first. Five passes that do not converge say the same thing too late.
- **A split leaves a stack, and a squash merge breaks it.** Merging the parent collapses
  its commits into one, so the child's `git rebase` fails outright — *"Could not apply"* —
  because its commits correspond to nothing in the trunk's history. Do not force it past
  that. Rebuild the child on the trunk from its own commits, in this order:
  1. **Find them: `git cherry -v <parent-branch> <old-child>`.** A parent rebased after
     the child branched leaves the child holding stale copies of its commits, and both
     `git log <parent-branch>..<old-child>` and `git diff <parent-branch>...<old-child>`
     include them. `git cherry` marks each unchanged copy `-` and every other commit `+`.
     A `+` is still a copy, one the rebase changed, when
     `git log --format='%ad %s' <parent-branch>...<old-child> | sort | uniq -d` (Git Bash)
     prints its author date and subject. Do not decide it from `git range-diff`: it pairs
     by likeness, and calls a small own commit a copy. A merged parent's deleted branch
     is still on the remote:
     `git fetch origin pull/<parent>/head:refs/remotes/origin/pr/<parent>`, then use
     `origin/pr/<parent>`; a bare fetch lands only in `FETCH_HEAD`, which the next fetch
     overwrites.
  2. **`git switch -c child-v2 origin/main`, then `git cherry-pick` the child's own
     commits in the order `git cherry` prints them.** Never
     `git checkout <old-child> -- <files>`: a file the parent changed again after the
     child branched comes back in its old version, silently. The cherry-pick stops on
     that file instead; keep the trunk's side and re-apply the child's change to it, and
     a resolution that picks a behaviour goes back to the author. Resolve only the
     authored file: a conflict in a generated copy is settled by regenerating the copies
     with the repository's own tool — the profile names it — never by editing them.
     Before `git cherry-pick --continue`, prove no conflict marker is left —
     `git diff --check` prints any, and `git diff --cached --check` once they are staged
     — because a scripted resolution that fails without stopping the script leaves the
     markers in, and `git add -A` commits them.
  3. **Read it: `git range-diff --creation-factor=100 <parent-branch>..<old-child>
     origin/main..HEAD`.** Each `<` must be a copy step 1 found. Each own commit shows
     `=`, or `!` where every changed patch line (`-` or `+` in the second column) is a
     conflict you resolved; a changed context line (blank second column) is the trunk
     moving beside it, and a `Commit message` hunk is your own edit.
  4. **Retarget, then push**: `gh pr edit <n> --base main`, then
     `git push --force-with-lease=<branch>:<old-child> origin HEAD:<branch>`, the lease
     pinned to the SHA it replaces. Pushed first, the head is tested against the parent's
     branch, or not at all when it conflicts with it. And the retarget itself starts no
     run of a workflow that listens to `pull_request` with GitHub's default activity
     types: a base change arrives as `edited`, which those defaults leave out.

## What a pass may spend

A review is paid for in tokens, and an agent that reads the wrong tree — or a tree CI is
about to reject — buys nothing. These counts are the rule, not a target to reach.

**Before any fan-out the orchestrator proves the environment once, itself, cheaply:** the
head SHA it means to review, where the package under review resolves from — the profile
names the check — and a symbol the change itself added. The first catches a misdirected
import and never a misdirected edit, so it takes both. Seconds, and no tokens — and it is
the whole distance between a pass and eight green mutations that measured nothing.

**The orchestrator runs the repository's check once, on the head SHA, and every agent
reads its output.** The output goes in the review pack beside the diff, with the command,
the SHA and the exit code. No agent runs the whole check again on the unchanged code: the
tests reviewer runs the mutants, and the runner's own baseline of each test it targets.
An agent that doubts the recorded output says why in its verdict, and the orchestrator
runs the check again itself. Measured on 2026-12-14 (#131): the test reviewers were the
costliest agents, 4.2 to 8.2M input-token equivalents each, and each ran the suite again.

**Then it reads what the owner's plan has left**, with the session's own usage tool where
it has one. **At 75% of the 5-hour window or of the weekly one, no agent or workflow
starts.** That level is the owner's, set on 2026-12-10, after they had stopped fan-outs for
it four times in three sessions. The merging session then does what it can without agents:
the record, the twin search, the green and its own read. The report names each dimension
that waits and the reset it waits for, and the owner's word starts them sooner. A session
with no usage tool says so in the report.

**How strong, from the work's weight, not its line count.** The owner, 2026-12-26
(Xadd-in#328): «المراجعة على حسب الشغل يعنى شغل مهم لازم مراجعة قوية شغل بسيط مراجعة بسيطة».
It replaces the count of reviewers by changed lines:

| weight | what it is | review |
|---|---|---|
| **important** | a licence or an access check; saving or reading the user's project or data; a calculated result; a number or a dimension put in an output; what opens a page inside a host program, or closes and restores the program; a shared part others build on; whatever else the profile names | **three readers** — user, code, tests. Each finding is tried (step 3), the guards are broken on purpose, and the affected cases are compared before and after |
| **ordinary** | a new page or control, a warning, a settings row, a move of code that changes no result | **one reader** for all three questions |
| **simple** | about 50 changed lines or fewer with no change to a result; words, documents or tests only | **none** — the session reads its own diff once |

- **In doubt, take the heavier one.** The PR says its weight in one line, with the reason.
- **The three questions, over the five dimensions:**
  - **user** — requirements: does the change do what its source asked, in the product as
    the user meets it?
  - **code** — architecture, code quality and performance, read for faults that reach the
    user or the next task. Seven of the 21 serious user-facing faults of 2026-12-21 to 23
    were found only by a code quality or architecture reviewer (Xadd-in#328).
  - **tests** — is each such behaviour pinned by a test, seen red first, and what did the
    PR delete?
- **Who the readers are is the project's:** Claude agents, unless the profile or the record
  names another tool the owner chose. Whoever reads, the session checks each claim before
  it acts on it.
- Over 1,000 changed lines, split first, by the rule above.

**The weight sets the readers and nothing else.** Steps 0 and 1 — the record, the twin
search, and the green proved by head SHA — run at every weight, **simple** included: they
are the cheapest checks in the gate, and no reviewer buys any of them. At the **simple**
weight the merging session runs the twin search itself, before its own read.

**A cold read is for a change that crosses a surface** — the profile names them — not
for every pass.

**No agent without a falsifiable question and a demonstration it must run.** "Review this"
is not a question, and what comes back from one cannot be ranked.

**Each brief tells its agent to read the ranges the diff touches, and the code those lines
call or that calls them, never whole files**, as `mbi-record` says under *The session's
own size*: it searches for a name, then reads a range around each hit. A whole file is
read only when the file is itself the question, such as a file the PR adds or a rules file
under review. Measured on 2026-12-14 (#131): each reviewer grew from about 50k to 260–366k
context, reading the same files whole.

**Each brief is written to a file before its agent starts, and posted with that agent's
verdict.** A brief that lives only in the call that launched it is lost when the session's
context is summarised; five were lost that way on 2026-12-09. Once a brief is lost, the
re-run after a fix, the adversary, and a session that takes the gate over can only guess
what the first pass was asked. A re-run resumes the same agent where it can, and otherwise starts from
the same brief, never from a summary of it. Private paths are cut from a brief before it
is posted.

**Each agent starts from its brief, never from a copy of this conversation.** A forked
agent carries the session's whole context into every turn of its own, and it reads the
change through the orchestrator's account of it — the view a review exists to get away
from. The brief file already holds what the agent needs.

**Every agent reads the change from one review pack, which the orchestrator builds once,
after the green and before the first agent starts.** The pack is a folder beside the
briefs. It holds the diff at the head SHA (`gh pr diff <n>`), and the list of the files
the diff touches with each hunk's line range. Each brief names the pack's folder and the
head SHA, and tells its agent to start from the pack, never to fetch the diff or list the
files again. A head that moves after the pack is built gets a new pack before any agent
reads it. Measured on 2026-12-14 (#131): five reviewers of one PR each read the same diff
and files on their own, and one round cost 14 to 17M input-token equivalents.

**The model follows the question, never the budget.** The owner set this on 2026-12-14,
asking for criteria rather than one cheaper model for every reviewer:
- **Opus 5.5, the model the owner chose for judgment on 2026-12-14,** for every
  reader, and for an adversary or the cold read where step 3 or the profile calls for
  one. Each of them judges, and a miss there is the one the gate exists to catch.
- **A cheaper one (Sonnet)** only for an agent whose whole task is to run what its brief
  lists — a set of mutants, a count, a search — and to report the output as it came,
  which the orchestrator checks for itself before believing it. The table counts it like
  any other agent.
- A cheaper pass that comes back failed, unsure, or with a finding it cannot demonstrate
  is run again on Opus 5.5, not argued with.
- Each verdict comment names the model it came from, so that a later sweep can count
  what the cheaper one missed.

**Every reviewer is given a time budget — about an hour — and told to report what it has
when it is spent.** A mutation pass has no natural end and will run for hours; one that
overruns is asked to report its results so far, never restarted, and its unrun mutations
are listed in its verdict.

**No mutation raises a window on the owner's screen.** A mutant of UI code whose failure
opens a modal dialog, such as WinForms' unhandled-exception box, holds the test until a
person answers it. On the owner's desktop it also interrupts them: one pass on 2026-12-06
put eight such dialogs there. Run these mutants on a desktop of their own, with a kill
timeout, the way the profile describes. Where the profile describes none, list each one
as not run, with the reason: its `not_run` in the runner's mutants file.

**A picture only for what neither the code nor the accessibility tree can say.**
`mbi-design` sets the rule out in full, and it binds a reviewer as it binds a
designer: name the question before the picture, read strings, controls and states from
the code and the tree, and take no picture of what a test or a query answers. Every
picture stays in the context and is read again on every later turn; counted on
2026-12-13, one review dry run held over 500.

**After a fix, only the reader whose blocking finding it answers reads again, and it reads
the fix's commits, not the whole PR:** the diff from the SHA it reviewed to the new head,
with the answer to each of its findings, in a pack built as the first one was. The pack
carries the whole PR's list of deleted tests again, marking each whose behaviour the fix
brings back: the fix's own diff cannot show them (#229). Every other question is the merging
session's own read of the same commits, and it starts that reader's agent again only when
the commits change behaviour the agent judged and the session cannot demonstrate the result
itself. Measured on 2026-12-14 (#131): after one fix round, a tests re-run over the whole PR
cost 8.2M input-token equivalents, and a code quality re-run 3.3M. In the rules files named
at the end of this section, **a fix of 50 changed lines or fewer is read by the merging
session itself**, which says so in a comment on the PR, and no agent runs again; above 50,
the cold read runs again only when the fix changes what a rule tells a session to do, not
only its words. The owner set this on 2026-12-14, «أيوه، بعد #67»: on #67, the re-runs after
fixes of 2 to 58 lines spent more tokens than the two first passes.

**Eight agents is the ceiling for one PR.** Needing more is evidence the change is too big
to review — the same answer the line-count rule already gives. What the readers and the
cold read leave is for adversaries, and more findings than that are shared among them.

Documentation-only changes are exempt — **except the rules document, every `SKILL.md` and
every `.claude/<skill>-profile.md`**. Those are rules a session obeys, not documentation, and
deleting one is a change to them. The table above does not weigh them: whatever their size,
they take one pass, not the loop. That pass is the merging session's own read
up to 50 lines and one reviewer above that, and it asks:
- does it do what its source asked, and nothing else?
- does the edit weaken a control?
- does each added line earn its place by changing what a session does?
- does each removed rule still live where a session will read it?
