---
name: mbi-delegate
description: How Claude hands a task to a builder agent from inside this session, and reviews its pull request until it is clean. The builder is GLM today, run in Claude Code on the owner's GLM Coding Plan. Claude plans, writes the task as the issue `mbi-handoff` describes, and runs the launcher beside this file in the background. The launcher gives the builder a worktree, keeps the session's credentials out of its tools, checks its work, and opens the PR. Claude reviews it and runs the builder again on the review, until nothing is left. Use when the owner asks, inside a session, to give work to GLM («ادّي الشغل ده لـ GLM», «خلّي GLM يعمله», «شغّل GLM على issue رقم كذا», "delegate this"), and when a builder run started here ends.
---

# Delegating to a builder from inside the session

The owner's words, 2026-12-13: «ام الحالة الاولى ان من داخل جلسة كلود يمكنه العمل». In
this way of working Claude runs the builder itself. In the other way, the owner runs it
outside; that is `mbi-handoff`, which this skill shares its issue and its review with.

- **Claude** plans with the owner, writes the tasks, runs the builder, and reviews.
- **The builder** builds one task at a time, in a worktree of its own, and never touches
  GitHub. The launcher reads the task, pushes the builder's commits, opens the PR, and
  posts the builder's answers.
- **The owner** decides. Who merges is `mbi-merge-path`'s *Who merges, and when*.

## 1. Before the first run

- **The key is the owner's to set, never the session's, and never through the chat.** A
  key pasted in the chat is exposed, and the owner must make a new one. It goes in the
  user environment variable `ZAI_API_KEY`, from the owner's own terminal:
  ```powershell
  [Environment]::SetEnvironmentVariable("ZAI_API_KEY", [Net.NetworkCredential]::new("", (Read-Host "GLM key" -AsSecureString)).Password, "User")
  ```
  The key comes from z.ai, API Keys, the **Personal Coding Plan** tab. Measured on
  2026-12-13: a key from the **Standard** tab authenticated, and then every model call
  answered 429 with code 1113, because Z.ai keeps the two kinds of key apart.
- **Never edit `~/.claude/settings.json` for the builder, and never run Z.ai's
  `coding-helper`.** Both switch every Claude session on the machine to GLM. The launcher
  gives the builder a config folder of its own instead.
- **Claude Code needs no install.** The launcher uses it from PATH, or the copy inside
  the Claude app (2.1.345 on 2026-12-13).
- **The first run on a machine or a repository is a dry run** (section 3). It shows that
  the builder's own tools cannot reach git credentials or the `gh` login, that the key
  has the right shape, and that the model's server answers through Claude Code. It exits
  0 only when all of that holds.
- **Before the first run on a repository, read its `AGENTS.md` and `CLAUDE.md`.** The
  launcher tells the builder to follow the first, and Claude Code loads the second. A rule
  there that needs GitHub, the network, or a command outside section 5's list is one the
  builder here cannot follow: settle it in the task, or give that task to a builder outside.
- **Another builder** is an entry in the launcher's `BUILDERS`: its key, its model and its
  server. One that speaks Anthropic's API runs in Claude Code, as GLM does. One with a CLI
  of its own, Codex for one, needs an adapter the launcher does not have yet.

## 2. Plan, then write the tasks

- Plan with the owner, and put each open decision to them as choices.
- Split the work and write each task exactly as `mbi-handoff` says. The same issue works
  both ways, so a task can go to the builder here or outside. Keep its **How to deliver**
  steps: the launcher tells the builder here to skip them, and pushes and opens the PR itself.
- The task's check is decided once, under **Done when**: the launcher takes its first
  command in backticks, as `mbi-handoff`'s template writes it. The builder may run it,
  and the launcher runs it again before it pushes. `--test` is only for a task that names
  none, and the launcher refuses a `--test` that differs from the task's.

## 3. Run the builder

In the background (`run_in_background`), because a task takes minutes:

```
python "${CLAUDE_SKILL_DIR}/run_builder.py" --repo <clone> --gh-user <login> --issue <N>
```

- `--repo` is a local clone of the target repository. `--gh-user` is the GitHub login the
  launcher acts as. It is pinned for that one process, so never `gh auth switch`. The
  launcher takes a task only from an issue that login opened, and reads on a pull request
  only what that login wrote.
- `--dry-run` stops before the builder works. Add it the first time.
- **One run per issue at a time.** The launcher works in `.claude/worktrees/builder-<N>`
  of the clone, `<N>` being the issue, in a `--pr` round too. It removes that folder and
  its branch when it ends, and refuses to start while the folder is there. It keeps both in
  one case: a builder stopped with questions, and its work is not on GitHub.
  When the launcher stops the builder, at its time limit or for a refusal, it stops the
  processes the builder started too. When the builder ends on its own, a process it left
  running may survive: on Windows the builder has usually exited before the launcher acts.
- **The launcher waits for a slot.** No more runs than `~/.claude-builders/<builder>/cap.txt`
  holds go at once, across every session and repository on the machine: 3 for GLM, the
  owner's choice of 2026-12-14 (#129). A review round goes ahead of a new build, and then
  the oldest goes first. While it waits, the launcher prints how many runs are ahead and
  how many are running. A run holds its slot until its launcher exits, however it exits,
  so nobody queues by hand.
  - It also waits while any run's log shows a 429 in the last 10 minutes: on 2026-12-14,
    429s came with only 2 or 3 runs live (#129). After a run that ended on the plan's
    5-hour quota (`[1308]`), it waits until the time the server named.
- **A task built on an open pull request's branch:** `--issue <N> --pr <M>`. The first run
  builds task N on M's branch: the builder reads the task only, and the launcher pushes to
  M's branch and posts on M that it built #N. The same command again is that task's review
  round, which reads only what was posted on M after that post. With `--pr <M>` alone, or
  with the issue M itself builds, it is a review round, as before. This is also how a fix list
  reaches the builder on a pull request it did not open: write the fixes as a task, and
  build it on that branch.
- **A folder a process still holds is named on stderr.** Stop only a process whose command
  line names that folder, found with `Get-CimInstance Win32_Process`, by its id. Never stop
  every process of one name: other sessions and the owner's tools run the same programs. If
  none names the folder, ask the owner, who can find the holder in Resource Monitor. Then
  delete the folder.
- **A builder that stops with questions keeps its work** (#222). The launcher commits what the
  builder left uncommitted in the task's **Files**, and pushes it: a build gets a draft pull
  request, and a run with `--pr` pushes to that pull request's branch. What it waits on and
  what is not done yet are written there. Work that may not be pushed, by the first two checks
  below, stays in the worktree, and the post says so.
- **Any other stop still deletes the work:** exit codes 4, 5 and 6 (#234). Add `--keep` to a
  long build, and remove its worktree once its work is on GitHub. Measured on 2026-12-20 and
  12-27, builds of 47, 19 and 50 minutes were deleted (#213, #214, #234).
- **Before it pushes, the launcher checks:**
  - the builder added commits, and rewrote none that was already there;
  - only the task's **Files** changed, a rename counting as a deletion and an addition,
    and nothing the launcher's `PROTECTED` names (`.github/`, `.claude/`, `AGENTS.md` and
    `CLAUDE.md` today);
  - the check passes on a clean checkout of exactly the commit it would push, within
    `--check-timeout-min`. Unfinished work may fail it, so with questions its result is only
    written down, under *Not done yet*.

What each exit code means, and what to do next:

| code | meaning | next |
|---|---|---|
| 0 | the PR is open, or the answers are pushed; after `--dry-run`, every check passed | review it (section 4); after a dry run, run it for real |
| 3 | the builder asked questions. Its work so far is pushed, or the post says why not. The last line on stdout gives the pull request, or null where there is none | questions on a PR, the new draft included: answer in a comment there, then run with `--pr <M>`. Questions on the issue: answer in the issue's text, because the builder reads only that, then run the same command again. First do what the post asks: open the draft GitHub refused, or save the work that was kept and remove its worktree |
| 4 | it changed files outside the task, or rewrote commits already there | the task missed a file, or the builder broke a rule: log it as **task** or **rule** |
| 5 | the check fails on its commit, or runs past its time | the output is posted. On an issue, put the failure in the issue's text, or split the task; on a PR, post it as a review comment. Then run again |
| 6 | no commit, an error, the turn limit, or the time limit | read the log the launcher names, and change what it shows went wrong: the task, a review comment, or the size. Never run it again unchanged |
| 7 | the isolation check failed: an MCP server, or not the builder's model | stop, and tell the owner. No more runs until it is fixed |
| 8 | the model's server refused: the key (401 or 403), or every one of Claude Code's retries of a 429. The message names which: `[1113]` in the server's text is a key that is not a Coding Plan key; `[1308]` is the plan's 5-hour quota, used up until the UTC time the message names; `[1310]` is its weekly or monthly limit, and the message names that time too: no run works before it; anything else is too many builds at once, or the plan's quota | a key: tell the owner. Otherwise run it again once fewer builds run; refused again, tell the owner the plan's quota may be used up |
| 1, 2 | set-up, a failed dry run, or GitHub refused a push, a post or the pull request | the message says what. A refused push is also posted where the round was. A pull request refused after its push is posted on the issue with the command that opens it |

Exit 6 deserves the log. Measured on 2026-12-13: the first build of a task took 20
turns and 11 minutes, and it was clean on its first push. Its fix round ran into the
turn limit at 61 turns and 40 minutes, with no commit. Both causes were in what Claude
had written, and `mbi-handoff` now has a rule for each.

## 4. Review, and run again

- **Review the PR exactly as `mbi-handoff` says, and leave out its "How to answer this
  review" block:** the builder here has no GitHub, and the launcher tells it how to answer.
  It answers each must fix and should fix, and leaves an optional alone.
- **Not clean:** run the builder on the review, with the same command and `--pr <M>` in
  place of `--issue`; for a task built on a pull request's branch, the same command it was
  built with. It reads each comment posted since its last answered round, and the launcher
  posts its answers on the PR. A round that pushed nothing leaves the review for the next
  one, and that round's own post comes along as context.
- **A draft that questions opened** is finished by a later round, and the launcher leaves it a
  draft. Before its review, write its body again, with no *Waits on* and no *Not done yet*, and
  run `gh pr ready <M>`.
- **Clean:** who merges is `mbi-merge-path`'s *Who merges, and when*. Either way, put the PR on the builder's log, as `mbi-handoff` says.
- **Three rounds that end not clean go back to the owner,** and the PR goes on the
  builder's log, as `mbi-handoff` says.

## 5. What the builder can reach, and what it cannot

- **No credentials in its tools.**
  - Its environment is built from a short list, not copied from the session's.
  - Its Claude Code config folder is its own: no Claude login, no MCP server, and none of
    the owner's skills. Claude Code's co-author line is off, and its commits carry its
    own name.
  - Its `gh` config is empty, it has no git credential helper, and its git push, `gh`
    and web tools are denied.
  - Its shell runs the task's check, `python -m pytest`, git's status, diff, add, commit,
    log and show, `ls` and `mkdir`, and the read-only commands Claude Code runs without
    asking, such as `cat`, `grep` and `find`. Nobody is there to approve another command,
    so Claude Code refuses it.
  - The launcher stops it at once if its first line shows an MCP server, or a model that
    is not the builder's.
- **But its code runs on this machine as the owner's user,** through the tests it writes
  and runs, and the launcher's check. That code reaches what the owner's account can: the
  GitHub login in Windows' credential store, and the model key in the user environment.
  This is not a sandbox. Keep repositories with secrets or customer data away from it. A
  real boundary, such as another Windows account, is the owner's decision.
- Everything it reads goes to Z.ai's servers.
- The Coding Plan serves Z.ai's supported tools only. The builder runs in Claude Code,
  which is one of them, and the launcher makes no model call of its own: the dry run's one
  request goes through Claude Code too.

## 6. Whose usage

The builder spends the Coding Plan's quota, not Claude's. That plan has a 5-hour and a
weekly quota of its own (z.ai, Coding Plan, Usage). The review is Claude's own work, and
`mbi-review`'s 75% rule holds for its agents.
