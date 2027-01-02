---
name: mbi-record
description: Where work is kept — the gh and git command for each kind of record and each kind of question, and when a session hands its work over to the record. Use when recording a finding, a plan, a handover or progress; when a session publishes an artifact page, which is kept on GitHub too («اى artifact لازم يتحفظ على gitthub»); when a piece of work ends and the next would start in the same session; before a session waits for reviewers, CI, another merge or the owner's answer, or stops with work unfinished; right after a merge; when asked what is open, in flight, or how many («عاوز اعرف اى open»); and when digging for why a line exists, what an old requirement or decision number cited in a code comment means, or whether something was already decided.
---

# The tools, not the files

**The project's half of this skill is `.claude/mbi-record-profile.md`, at the root of the
repository the work is in. Read it before the first command.** Where that file is absent,
a project that has not renamed it yet (muhammadbayoumi/mbi-skills#115) still keeps it
under the skill's old name, `.claude/record-it-profile.md`: read that one instead. It
carries what this file cannot know — where the record lives, how the project records, its
legacy records, and where its artifact pages go — in the sections `profile-template.md`
beside this file (`${CLAUDE_SKILL_DIR}/profile-template.md`) sets out. Where the profile
puts the record in another repository, every command below takes that repository (`-R
<owner>/<repo>`, or `GH_REPO=<owner>/<repo>` for `gh api`); where it names another tool,
that tool's commands replace the table's.

**A project with no profile keeps its record in its own repository's issues, by the
defaults below.** Before trusting that, look at the repository's root and under `docs/`
for a markdown backlog, plan or review: if there is one, the project has legacy records,
and the session says so and builds the profile from the template.

**Work is never recorded in a repository markdown file.** A finding, a plan, a handover
and progress each have a home in the record, and every kind of question has a command. A
markdown backlog, plan or review a project already has is a legacy record. What is still
open in it is carried into the record first — an issue per item, or one issue listing
them — and then nothing is added to it, and its profile says where it is.

The commands are for a POSIX shell (bash, Git Bash). Windows PowerShell 5.1 strips a `"`
inside a quoted argument, so there a `git log -S` or a phrase search that holds one
matches something else without saying so.

| need | use |
|---|---|
| the open work | `gh issue list --limit <above the total>` — see *Counting, not listing* |
| record something you are not fixing now | `gh issue create`, one issue per finding unless the profile says otherwise |
| wait, or stop for now | push first, with what is missing — see *Before any wait* |
| close what a merge finished | `mbi-review`'s step 8 |
| hand over unfinished work | push the branch first, then `gh issue create` titled `HANDOVER <date> · <branch>: <what is left>`, naming the branch, its head SHA and the next step; the session that reads it closes it — unless the profile says otherwise |
| a plan and its progress | a milestone — `gh api --paginate 'repos/:owner/:repo/milestones?state=all&per_page=100'` |
| keep an artifact page | `commit_to_branch.py` beside this file, to the docs branch and the path the profile names — see *Artifact pages* |
| what is in flight | `gh pr list` |
| the argument behind a change | `gh pr view <n>` — the argument is in the body, beside its diff |
| why one line exists | the comment beside it, then `git log -S '<the line>'` |
| what a legacy number means | where the profile says that kind of number lives, then its commits — see the second bullet below |
| whether it was already decided | `gh pr list --state all --limit <above its count> --search '"<the phrase>"'`, then the same with `gh issue list` |

**A plan says what done means and what is out of scope**, and each done criterion is false
at the commit the work starts from: one already true there proves nothing. A plan is
approved only where the record holds the owner's word on it: in the form the profile
names, or else their own words quoted. **The owner's words that set a requirement go into
the record word for word, with their date** — in the issue, or in the PR where there is
no issue — because the review judges the change against them, and no reviewer can read
the conversation they were said in.

## The three that are not obvious

- **`git log -S '<the line>'`** finds the commit that introduced or removed a line, which
  is how you reach the argument behind it. The comment beside the line comes first; the
  PR that added it comes second.
- **`git log -E --grep='(^|[^A-Za-z0-9])<the number>([^0-9]|$)'`** is the bridge from a
  legacy number cited in a code comment to the commits that touched it. Bound the number
  on both sides like that: a bare `--grep=A-23` also matches `XA-23` and `A-230`. Where
  commits never named the number, the profile's route to the legacy record is the only
  one.
- **`gh pr list --state all --search`** answers "was this already decided", which is the
  question that saves a session from re-litigating a closed argument. Quote a number or a
  phrase inside the term, or GitHub matches its parts anywhere.

## Artifact pages

**A page published from a session is also committed, with whatever builds it, to the
repository its work belongs to, at the path the profile names** — the owner's rule of
2026-12-09: no page is kept only on the machine that made it. The record comment that
cites the artifact links the committed file, and the decision itself stays in the record,
because the page is its evidence. **Before the commit, two things are cut from the page
and from what builds it, because a pushed commit cannot take them back:** a secret — a
key, a token, a path from one machine — and the personal data of anyone but the owner,
such as a supplier's name and phone number. The record says what was cut. Nothing else
keeps a page off GitHub, by the owner's choice of 2026-12-14: screenshots are committed,
the owner's and the session's, and so are pictures of a host program such as Excel. A
page with nothing left after the cut stays private, and the record says why. The files
come from the disk where the session rendered them, and are never fetched back through a
tool that shows each image: such a tool once showed a session 548 images only so they
could be copied. Where they are no longer on disk, the record names the files that are
missing, and fetching them is the owner's call. The commit goes to the profile's docs
branch through `commit_to_branch.py` beside this file
(`python "${CLAUDE_SKILL_DIR}/commit_to_branch.py" --help`), with `--root` naming the
folder the page was rendered in, so each file keeps its place under it and the page's
links still resolve. The session's worktree is never touched; made by hand, the same
commit once pushed an emptied file.

## Counting, not listing

**`gh issue list` and `gh pr list` stop at 30 rows or at `--limit N`, `gh api` stops at
one page unless `--paginate`, and none of them says so.** A count taken from a list is a
floor, never a total: it once reported 250 open issues against a real 520, and the wrong
number reached a report before it was caught. The same cut hides the one match a search
was run to find. For a total, ask for one:

```bash
gh api graphql -F owner='{owner}' -F name='{repo}' -f query='query($owner:String!,$name:String!){repository(owner:$owner,name:$name){issues(states:OPEN){totalCount} milestones(states:OPEN){totalCount}}}'
```

and for "how many match X", the search gh's own `--search` runs:

```bash
gh api graphql -F q='repo:{owner}/{repo} is:issue <X>' -f query='query($q:String!){search(query:$q,type:ISSUE_ADVANCED){issueCount}}'
```

(`is:pr` for pull requests). Use a list to enumerate, never to total — set its limit above
the total you just fetched. A list that returns exactly its limit was cut: raise the
limit and run it again.

**Asked what is open, a session also looks for what is finished:** an open issue whose every
linked pull request has merged is closed as `mbi-review`'s step 8 says, or listed for the
session that owns it.

## Before any wait

The owner's rule, 2026-12-22 (#222): «مفيش جلسة تخلص شغلها وتتركه بدون حفظ على github يعنى لا
تنتظر المراجعة ولا تنتظر ci ولا تنتظر جلسة اخرى تحفظ او تدمج شغلها كلالشغل يحفظ بتوثيق ما ينقصه
او ما ينتظره حتى لا ينسى». A wait is any of these: reviewers, CI, another session's merge, the
owner's answer. Before one, and at every stopping point, the session:

1. **commits and pushes its branch,** and opens a draft pull request if it has none. Work is
   never held only on the machine: one session held two written tests uncommitted while it
   waited on two other pull requests.
2. **writes what is missing where the work is,** in the PR body or on the issue it owns: one
   line for each wait, `Waits on <owner>/<repo>#<n>: <what>`, and a short *Not done yet* list.

A push is not a merge: merging still goes through `mbi-review`'s gate.

## The account behind the command

- **A private repository the active token cannot see answers 404, not 403**, so a wrong
  account reads as a deleted repository: `Repository not found`. Ask `gh auth status`
  before believing it.
- **Where more than one account is logged in, `gh auth switch` is global** and repoints
  every other session, which then fails mid-run. Scope the account to one command instead
  — `GH_TOKEN=$(gh auth token --user <the account that can see the repository>) gh …` —
  which `gh` obeys over the active account. Every command is a new process, so put it in
  front of each, and never park a token in a file to make it last.
- **A scoped `GH_TOKEN` reaches `git` only through gh's credential helper.**
  `git config --get-urlmatch credential.helper https://github.com` names the helper `git`
  uses for github.com (`--get-all credential.helper` can hide it). If it is not gh's —
  `gh auth setup-git` installs gh's — `git push` runs as the helper's own stored account,
  whatever `GH_TOKEN` says.
- **`gh` finds the repository from the current directory.** Outside a clone, pass
  `-R <owner>/<repo>` to `gh issue` and `gh pr`, and set `GH_REPO=<owner>/<repo>` for
  `gh api`.

## The session's own size

**A session is the costliest place work is kept: everything in it is read again on every
turn.** At 500k of context one `ls` costs 500k. Counted on 2026-12-13 over every
transcript since September, 97% of all tokens were context read again, and 74% of the
main sessions' tokens were spent with the context above 300k. The session reads its size
with its own usage tool, which in the desktop app reports the context as well as the plan.

**At the end of each piece of work, the session reads its size and decides.** The owner
set this on 2026-12-14 as a judgment by topic, not a fixed cut, because a hard topic may
need a larger context:
- **The next piece is separate:** a new session, whatever the size. Hand over by the
  table's row above, and say so. **A merged pull request ends a piece,** and the next part
  of the same plan is a separate piece unless it needs what only this conversation holds.
  Its handover names the plan, the merged PR and the next part; with no branch yet, it is
  titled `HANDOVER <date> · no branch yet: <the next part>`. The owner's words, 2026-12-14:
  «أنهِ الـ PR رقم 330 ثم أغلق الجلسة. أي مهمة بعده في جلسة جديدة».
- **The piece is not done:** it is finished here, through as many automatic compactions as
  it takes. The owner chose «Auto compact» on 2026-12-22 (#220), because some lanes had
  passed through 8 to 10 sessions: «… الجلسة تنهى عملها لا تسلمه لاكتر من جلسة …». It hands
  over only when its piece is done.

**At the first stopping point after about 300k** (a step ended, a push, a posted review),
**the session makes the record current, then goes on working:** every decision so far word
for word, the exact next step, and the branch pushed. The app then compacts on its own. A
compaction keeps a summary the session did not write, so what only the conversation held is
what it loses. Above that size the session starts no new piece of work. The session that
coordinates the others has one piece, the coordination: at each warning it makes its record
current and goes on, up to the 500k the owner gave it.

**A hook tells the session, because it does not see its context grow inside a turn.**
`tools/context_line.py`, installed in the user's settings, reads the last call's context
after each tool call and each prompt. Past about 300k it says so once, and again every 25k.

**The line has to sit below the point where the app compacts,** about 33k under the
session's window: near 367k for 400k, and 267k for 300k. With the window at 300k, sessions
went into a compaction with no warning, and had little room to work: measured on 2027-01-02,
a session came out of one compaction at about 153k and reached the next 17 calls later. That
day the owner set 400k for Opus 5.6 sessions. For the one that coordinates the others, asked
with 300k and 1M as the other choices, they chose «500 ألف (موصى به)».

**The window is the owner's to set, and where it is set matters.** A session keeps the window
it started with, so a change to `autoCompactWindow` in the user's settings reaches only
sessions that start later. `/autocompact <tokens>`, which only the owner types, changes the
session it is typed in once the running turn ends, and writes the user's settings too. So
after one session is given a window of its own, the settings are put back to the window the
owner set for the rest. **A session that compacts again and again and does nothing else has
a window smaller than what it holds after a compaction.** On 2027-01-02 one had 100k, and
held about 210k after each. Its window is read with the usage tool, and the cure is a larger
one.

**What a large context costs:** a call above 250k cost 2.5 times one at 100k (#132), and the
first turn after the prompt cache lapses — an hour idle in the desktop app, less on extra
usage — writes the whole context again. Neither is a reason to hand over an unfinished
piece. They are the reason to keep what enters the context small, as the last two rules of
this section say.

**One live session owns an issue.** The owner set this on 2026-12-14
(muhammadbayoumi/mbi-skills#142): «جلسة حية واحدة لكل issue (مُوصى به)».
- **Taking an issue:** the session writes on it `Owner: <session title> (local_…)`. Before
  it starts, it reads the issue's latest `Owner:` line; where another live session owns
  the issue, it asks the owner's coordinating session instead of starting.
- **Handing an issue on**, to a successor or a child: the session first writes the new
  owner on the issue, then stops acting on it. Once the new session confirms it has
  started, the old one detaches it with `detach_session`, or is archived, so that the new
  session's reports no longer wake it.
- **Reports** go to the issue and, for anything between sessions, to the coordinating
  session, never to the session that handed the work on. Each report wakes the session it
  reaches at its whole context: counted on 2026-12-14, 259 wake-ups and 139 turns started
  by messages cost about 10% of the day's spend.
- **Files** stay as `mbi-handoff` says: a file is in one open task at a time.

**Right after it merges a pull request in the skills repository, the merging session pulls
the clone the skills are served from:** `git -C <that clone> pull --ff-only`. `~/.claude/skills`
is a junction into that clone's `skills` folder, so the pull is what brings the merge to
every session. If the pull is refused, for local changes or anything else, the session
changes nothing and tells the owner; no session edits that clone in any other way. The
owner's answer on muhammadbayoumi/mbi-skills#141, 2026-12-14: «أيوه، pull بعد الـ merge».

**A file is read for the part the task needs:** search it, or read a range. A large file
is read whole only when it is itself the subject — the document being compared or
reviewed. Counted on 2026-12-13, one session reached 251k in 16 turns and another 532k in
99, reading large files whole.

**Commands that only read, and do not depend on each other, go in one call:** ten in one
call are one turn, ten calls are ten.
