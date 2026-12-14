---
name: mbi-delegate
description: How Claude hands a task to a builder agent from inside this session, and reviews its pull request until it is clean. The builder is GLM today, run in Claude Code on the owner's GLM Coding Plan. Claude plans, writes the task as the issue `mbi-handoff` describes, and runs the launcher beside this file in the background. The launcher gives the builder a worktree and no credentials, checks its work, and opens the PR. Claude reviews it and runs the builder again on the review, until nothing is left. Use when the owner asks, inside a session, to give work to GLM («ادّي الشغل ده لـ GLM», «خلّي GLM يعمله», «شغّل GLM على issue رقم كذا», "delegate this"), and when a builder run started here ends.
---

# Delegating to a builder from inside the session

The owner's words, 2026-12-13: «ام الحالة الاولى ان من داخل جلسة كلود يمكنه العمل». In
this way of working Claude runs the builder itself. In the other way, the owner runs it
outside; that is `mbi-handoff`, which this skill shares its issue and its review with.

- **Claude** plans with the owner, writes the tasks, runs the builder, and reviews.
- **The builder** builds one task at a time, in a worktree of its own, and never touches
  GitHub. The launcher reads the task, pushes the builder's commits, opens the PR, and
  posts the builder's answers.
- **The owner** decides and merges.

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
  the builder cannot reach git credentials or the `gh` login, that the key has the right
  shape, and that the model's server answers.

## 2. Plan, then write the tasks

- Plan with the owner, and put each open decision to them as choices.
- Split the work and write each task exactly as `mbi-handoff` says. The same issue works
  both ways, so a task can go to the builder here or outside.
- Pass the task's check to the launcher as `--test`: the command under **Done when**.

## 3. Run the builder

In the background (`run_in_background`), because a task takes minutes:

```
python "${CLAUDE_SKILL_DIR}/run_builder.py" --repo <clone> --gh-user <login> --issue <N> --test "<check>"
```

- `--repo` is a local clone of the target repository. `--gh-user` is the GitHub login the
  launcher acts as. It is pinned for that one process, so never `gh auth switch`.
- `--dry-run` stops before the builder works. Add it the first time.
- **One run per issue.** The launcher works in `.claude/worktrees/builder-<N>` of the
  clone, and refuses to start when that folder is already there.
- **Before it pushes, the launcher checks:**
  - questions from the builder are posted, and nothing is pushed;
  - only the task's **Files** changed, and nothing under `.github/` or `.claude/`, and
    neither `AGENTS.md` nor `CLAUDE.md`;
  - the check passes on a clean checkout of exactly the commit it would push.

What each exit code means, and what to do next:

| code | meaning | next |
|---|---|---|
| 0 | the PR is open, or the answers are pushed | review it (section 4) |
| 3 | the builder asked questions, posted on the issue or the PR | on an issue, answer in the issue's text, because the builder reads only that; on a PR, answer in a comment. Then run again |
| 4 | it changed files outside the task | the task missed a file, or the builder broke scope: log it as **task** or **rule** |
| 5 | the check fails on its commit | the output is posted. Run again with the failure as a review comment, or split the task |
| 6 | no commit, an error, the turn limit, or the time limit | read the log the launcher names. Do not run it again unchanged |
| 7 | the isolation check failed: an MCP server, or not the builder's model | stop, and tell the owner. No more runs until it is fixed |
| 8 | the model's server refused: the key, the plan or its quota | tell the owner which one |
| 1, 2 | set-up | the message says what |

Exit 6 deserves the log. Measured on 2026-12-13: the first build of a task took 20
turns and 11 minutes, and it was clean on its first push. Its fix round ran into the
turn limit at 61 turns and 40 minutes, with no commit. Both causes were in what Claude
had written, and `mbi-handoff` now has a rule for each.

## 4. Review, and run again

- **Review the PR exactly as `mbi-handoff` says.** Its "How to answer this review" block
  can be left out here, because the launcher tells the builder how to answer.
- **Not clean:** run the builder on the review, with the same command and `--pr <M>` in
  place of `--issue`. It reads each comment posted since its last answered round, and
  the launcher posts its answers on the PR. A round that pushed nothing leaves the
  review for the next one, and that round's own post comes along as context.
- **Clean:** tell the owner it is ready for their merge. Claude merges only on their word.
- **Three rounds that end not clean go back to the owner,** and the PR goes on the
  builder's log, as `mbi-handoff` says.

## 5. What the builder can reach, and what it cannot

- **No credentials.**
  - Its environment is built from a short list, not copied from the session's.
  - Its Claude Code config folder is its own: no Claude login, no MCP server, and none of
    the owner's skills. Claude Code's co-author line is off, and its commits carry its
    own name.
  - Its `gh` config is empty, it has no git credential helper, and its git push, `gh`
    and web tools are denied.
  - The launcher stops it at once if its first line shows an MCP server, or a model that
    is not the builder's.
- **But its code runs on this machine as the owner's user,** through the tests it writes
  and the launcher's check. Credentials stay out of its environment, but this is not a
  sandbox. Keep repositories with secrets or customer data away from it.
- Everything it reads goes to Z.ai's servers.
- The Coding Plan serves Z.ai's supported tools only. The builder runs in Claude Code,
  which is one of them, and the launcher makes no model call of its own, the dry run
  included.

## 6. Whose usage

The builder spends the Coding Plan's quota, not Claude's. That plan has a 5-hour and a
weekly quota of its own (z.ai, Coding Plan, Usage). The review is Claude's own work, and
`review`'s 75% rule holds for its agents.
