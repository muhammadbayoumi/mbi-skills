---
name: mbi-merge-path
description: How work reaches a project's trunk, set up on the project's first day and explained to every session after. Covers branch protection, and GitHub's merge queue where the repository can have one. Where it cannot, it covers the no-overlap rule. It also covers CI that skips the code suite on docs-only changes without leaving a required check pending, the guard on the trunk after each merge, who merges and when, and releases kept apart from merges. Use when a new project or repository starts («مشروع جديد», "new repo", "set up the repo"); when asked how work merges, or why pull requests keep chasing main; and before changing branch protection, a ruleset, a merge queue, or the triggers of the workflow a merge waits on.
---

# The merge path

**The project's half of this skill is `.claude/mbi-merge-path-profile.md`, at the root of
the repository. Read it first.** Its sections are set out once, in `profile-template.md`
beside this file. It names the trunk, the path the owner chose, the CI's required check,
who merges, and who releases. **A project with no profile is served on what is here, and
the session says so.** On a project's first day, the profile is the first thing this skill
builds: see *The first day*.

**Why this exists.** On 2026-12-17, Xadd-in's trunk took 73 merges in 24 hours, and CI
took about 5 minutes. Under `mbi-review`'s old rule, a head had to hold today's trunk
before it merged. So each pull request merged the trunk in, waited for green, and found
the trunk had moved again. One PR needed three tries. The owner approved a different path
(mbi-skills#183), and asked that every new project know it from the start: «عمل مهارة خاصة
بهذا الموضوع الغرض منها فى بداية اى مشروع جديد يفهم هذا المسار».

## The path, in order

1. **One change, one branch, one pull request.** Nothing is pushed to the trunk directly,
   except the guard's revert in step 5.
2. **CI runs on the pull request.** On a docs-only change it skips the code suite, and the
   required check still reports success. See *The CI a merge waits on*.
3. **The gate.** `mbi-review`'s merge gate, steps 0 to 5, ending clean.
4. **The merge.** One of these, as the profile says:
   - **Through GitHub's merge queue, where the repository has one.** Step 6's head check
     still runs first: the head must be the green SHA the gate reviewed. Then
     `gh pr merge <n> --match-head-commit <the green SHA>` adds that SHA to the queue
     ([gh pr merge](https://cli.github.com/manual/gh_pr_merge)). The queue tests each pull
     request on top of the trunk and on top of the entries ahead of it, then merges it, so
     it replaces only step 6's overlap list. Never pass `--admin`, which bypasses the
     queue, and never `--auto` on a head the gate has not passed.
   - **Where there is no queue,** `mbi-review`'s step 6, the no-overlap rule: merge on the
     green you have, unless the trunk has since changed one of the PR's files. Its
     commands and its cases are there, and are not repeated here.
5. **The guard.** `mbi-review`'s step 7: wait for CI on the trunk's merge commit, and if it
   is red, revert your own merge, or re-run once where that step allows it. With a queue,
   the guard should find green, because the queue already tested that exact commit. Red
   there means a flaky test or a push that bypassed the queue, and it is filed. Then steps 8
   and 9: the issues the merge finished, and the session's own size.
6. **No release.** A merge never releases. See *Releases are not merges*.

**Who merges, and when,** is the profile's section 4, and nowhere else: `mbi-delegate`
and `mbi-handoff` read it there (mbi-skills#186). Where the profile is silent, or there is
none, the owner merges, and a session tells the owner when a pull request is ready.

## Which path a repository can have

```bash
gh api repos/<owner>/<repo> --jq '.owner.type + " " + .visibility'
```

- **`Organization public`:** the merge queue is available on every plan, Free included.
  GitHub's words: "available in any public repository owned by an organization"
  ([Managing a merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)).
- **`Organization private`:** only on GitHub Enterprise Cloud (same page).
- **`User` (any visibility):** no merge queue. The path is the no-overlap rule.

A repository on a user account gets a queue only by moving into an organization. See
*Moving a repository to get a queue*.

## The CI a merge waits on

One workflow carries the check that branch protection requires. These rules come from
GitHub's documentation:

- **Triggers.** Push to the trunk, pull_request, workflow_dispatch, and, where there is a
  queue, `merge_group`. Without `merge_group`, "The merge will fail as the required status
  check will not be reported"
  ([Managing a merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)).
  Adding the trigger before a queue exists changes nothing, so a new project adds it on
  day one.
- **Docs-only is decided inside the workflow, never by `paths` or `paths-ignore`.** A
  workflow skipped by path filtering leaves its checks "Pending" and blocks merging, while
  a job skipped by an `if:` condition reports success
  ([Troubleshooting required status checks](https://docs.github.com/en/pull-requests/how-tos/merge-and-close-pull-requests/troubleshooting-required-status-checks)).
  So the first job lists the changed files and sets an output saying whether any of them
  is code. The suite runs with `if:` on that output. `actions/checkout` fetches one commit
  by default, so each event names the commits it compares, and the job fetches them:

  | Event | Compare | Fetch |
  |---|---|---|
  | `pull_request` | `HEAD^1` with `HEAD`: GitHub checks out the PR merged into the trunk, whose first parent is the trunk | `fetch-depth: 2` |
  | `push` | `github.event.before` with `github.event.after` | `git fetch --depth=1 origin <before>` |
  | `merge_group` | `github.event.merge_group.base_sha` with `github.event.merge_group.head_sha` | `git fetch --depth=1 origin <base_sha>` |

  The list is `git diff --name-only <first> <second>`. When it cannot be read, for example
  a `before` of all zeros on a new branch, the suite runs in full and the job prints a
  warning saying so. The profile names which files count as docs, and the tests that
  cover docs, which run either way.
- **Require one gate job, not every job.** A job whose `needs` failed is skipped, and a
  skipped job "may not block merging" (same troubleshooting page). The required check is
  therefore a last job that runs with `if: always()` and lists every other job in `needs`,
  the changed-files job included, because `needs` holds only direct dependencies
  ([Contexts reference](https://docs.github.com/en/actions/reference/workflows-and-actions/contexts#needs-context)).
  It fails when any of them failed or was cancelled, and whenever the changed-files job did
  not succeed. A skipped suite passes only when the changed-files job succeeded and said
  docs-only.
- **Concurrency.** Every merge commit on the trunk keeps its own run, because the guard in
  step 5 reads it. Turning `cancel-in-progress` off is not enough: in one shared group,
  a pending run is still dropped when a newer one queues (Xadd-in#742). So a pull request
  shares a group by its ref and cancels its superseded runs, and every other event gets a
  group of its own, keyed by its SHA:
  `group: ci-${{ github.event_name == 'pull_request' && github.ref || github.sha }}` and
  `cancel-in-progress: ${{ github.event_name == 'pull_request' }}`.

## Branch protection: the owner's action

A session never changes repository settings, branch protection or rulesets. It writes the
settings out for the owner and asks with `mbi-ask`: the recommended option first, and
"do nothing" among the options.

- **With a queue:** a repository-level ruleset on the trunk that requires a pull request,
  requires the gate check, and requires a merge queue. "Require merge queue" is not
  available in a ruleset created at the organization level. Its options are the merge
  method, the build concurrency, the minimum and maximum group size, the wait time to meet
  the minimum group size, "Require all queue entries to pass required checks", and the
  status check timeout
  ([Available rules for rulesets](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets#require-merge-queue)).
  With a branch protection rule instead, a queue cannot be required where the branch
  pattern uses `*` ([Managing a merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue)).
- **Without a queue:** a rule on the trunk that requires the gate check, **without**
  "require branches to be up to date". That setting brings back the chase this skill
  exists to end: it refuses a merge whose checks ran on a head behind the trunk, which is
  what `mbi-review`'s step 6 warns of.
- **No rule at all** is also a path: `mbi-review`'s steps 6 and 7 are then the only
  checks, and the profile says so.

## Releases are not merges

The owner's rule, 2026-12-14 (Xadd-in#358): «خلى الاصدارات لجلسة منفصلة … بحيث نقدر نعمل
اصدار عندما انا اطلب وليس مع كل pr».

- **A merge never bumps the version, tags, or runs the release workflow,** and a pull
  request takes no version number.
- **A release is cut only when the owner asks,** by the session the profile names, from
  whatever the trunk holds at that moment.
- **The release workflow triggers on `workflow_dispatch` or a tag, never on a push to the
  trunk.**
- **A pull request that changes what users see** adds its line, written for users, under
  the `## Unreleased` heading of the release notes the profile names. It adds the heading
  if it is missing. An unfinished feature merges hidden. Where there is no queue, that
  shared line would make two such pull requests overlap, so a new project names its
  release notes as the one file `mbi-review`'s step 6 exempts from its overlap list
  (mbi-skills#185).

## The architecture every project follows

One document holds the architecture of all the owner's projects: https://github.com/muhammadbayoumi/Xadd-in/blob/main/docs/platform/architecture.md.
Every agent reads it before it plans or builds, in any project, without being told each time.
The owner's words, 2027-01-02: «يكون فى مسار واضح بين كل مشاريعى مش كل مشروع انبه».

- **Each repository that builds a product points to it, and so does mbi-skills, whose skills
  send sessions there. None copies it.** The pointer is the document's full address in
  `AGENTS.md` at the repository's root, with the order to read it before planning or
  building. Codex and Antigravity read that file by themselves, and `mbi-delegate`'s
  launcher tells its builder to follow it.
- **Claude Code reads `AGENTS.md` by itself only where there is no `CLAUDE.md`**
  ([its memory page](https://code.claude.com/docs/en/memory), read 2027-01-02). A project
  with a `CLAUDE.md` puts the line `@AGENTS.md` in it, or, where `AGENTS.md` is generated
  from it, the address itself. A `GEMINI.md` is not needed.
- **A test in the project's own suite holds the pointer.** It is one of the tests that cover
  docs, so CI runs it on a docs-only change too: the change that deletes the pointer is one.
  It fails when `AGENTS.md` loses the address, or when an existing `CLAUDE.md` has neither
  the import nor the address. Watch it fail once. It needs no network, so it does
  not check that the document is still there.
- **`architecture_pointer.py` beside this file** checks one checkout (`--repo <folder>`), or
  every repository of a login (`--owner <login>`), which also finds a project that never had
  the pointer. It does not look for the project's test.
- **A builder with no network cannot open the address,** so its task carries the part it
  needs, as `mbi-handoff` says.

## The first day

A new project runs this once, in order. Each step that is a decision goes to the owner
through `mbi-ask`.

1. **Read what the repository can have,** with the command above.
2. **Add the architecture pointer to the skeleton,** before anything is planned, as *The
   architecture every project follows* says. `architecture_pointer.py --repo` exits 0 on it.
3. **Write the CI** as *The CI a merge waits on* says, with `merge_group` included, and the
   release workflow as *Releases are not merges* says. It runs the pointer's test.
   This is the project's first pull request after its skeleton.
4. **Put branch protection to the owner** as *Branch protection: the owner's action* says.
   Where the repository is on a user account, "move it into an organization" is among the
   options, with what the move changes. In the same `mbi-ask`, ask who merges a pull
   request once the gate is clean, and whether without waiting for the owner's word, and
   which session cuts releases. Those answers are the profile's sections 4 and 5.
5. **Write `.claude/mbi-merge-path-profile.md`** from the template, with the owner's
   answers. Also write the project's `mbi-review` profile, whose section on the merge
   names what else a head behind the trunk fails, and whose section 2 names the project's
   four parts.
6. **Add the dependency test before the first feature,** with a row for each assembly or
   package, as `mbi-review` sets out under *The four parts*. The CI of step 3 runs it. An
   older repository that has none adds it before its next feature.
7. **Put the path on the project's record,** as `mbi-record` says: an issue that states the
   path chosen and quotes the owner's answer word for word, linked from the profile.

## Moving a repository to get a queue

Creating an organization and transferring a repository are the owner's own actions,
never a session's. A session studies the move and puts it to the owner. The study saved
for Xadd-in is the worked example, and the path a project follows when it can have a
queue: Xadd-in#743, with its page under `docs/process/pages/2026-12-17-merge-queue-plan/`
in that repository. It holds the facts, the inventory, the steps, the rollback, the
measure that decides the move, and the owner's answer.
The checks, from
[Transferring a repository](https://docs.github.com/en/repositories/creating-and-managing-repositories/transferring-a-repository)
unless another source is named:

- **Covered by the redirect:** web links and git clone, fetch and push. Issues, pull
  requests, wiki, stars and watchers move with the repository. Secrets, webhooks and
  deploy keys stay with it.
- **Not covered:** GitHub Pages. A repository created later under the old name deletes the
  redirect. The documentation does not say whether `raw.githubusercontent.com` URLs or
  repository-level self-hosted runners survive, so they are checked after the move. A
  shipped product that reads raw URLs from a repository keeps that repository where it is.
  And GitHub "permanently retires the owner name and repository name combination" of a
  repository that "had more than 100 clones or more than 100 uses of GitHub Actions in the
  week prior to the transfer" (same page), so a busy repository's old name cannot be
  created again.
- **Breaks until the owner acts:** a new organization has OAuth app access restrictions
  "enabled by default"
  ([About OAuth app access restrictions](https://docs.github.com/en/organizations/managing-oauth-access-to-your-organizations-data/about-oauth-app-access-restrictions)).
  `gh` is an OAuth app, so sessions cannot write to the organization until the owner
  approves GitHub CLI there. Do the transfer and the approval together.
- **Inventory the repository itself:** search for its owner's name in URLs (`github.com/`,
  `raw.githubusercontent.com/`, `api.github.com/repos/`, `<owner>.github.io`). Check its
  workflows, secrets, runners, open pull requests, the clones on every machine, and the
  other repositories that point at it.
- **Rollback:** turning off "Require merge queue" is immediate. A transfer back is the
  undo of the move, but the page does not say it restores a retired name, so until it is
  tested the move is one-way for the old address, and links rely on the redirect.

## What this skill does not do

- It changes no repository setting, creates no organization, and transfers no repository.
  It writes them out for the owner.
- It does not restate `mbi-review`. The gate, the no-overlap rule and the guard are that
  skill's steps, pointed to by number. When they change, this file changes only if a
  number moves.
