---
name: mbi-record
description: Where work is kept — the gh and git command for each kind of record and each kind of question, and when a session hands its work over to the record. Use when recording a finding, a plan, a handover or progress; when a session publishes an artifact page, which is kept on GitHub too («اى artifact لازم يتحفظ على gitthub»); when a piece of work ends and the next would start in the same session; when asked what is open, in flight, or how many («عاوز اعرف اى open»); and when digging for why a line exists, what an old requirement or decision number cited in a code comment means, or whether something was already decided.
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
  of the same plan is a separate piece unless the last bullet of this list keeps it here.
  Its handover names the plan, the merged PR and the next part; with no branch yet, it is
  titled `HANDOVER <date> · no branch yet: <the next part>`. The owner's words, 2026-12-14:
  «أنهِ الـ PR رقم 330 ثم أغلق الجلسة. أي مهمة بعده في جلسة جديدة».
- **At the first stopping point after about 300k, the session decides: compact or hand
  over.** It hands over when the next step needs nothing only this conversation holds,
  and compacts and goes on when it does. Either way the record is current first. A
  session cannot compact itself: only the user types `/compact`. So to compact, it asks
  the owner in one line to type `/compact`, and stops until they do; if they choose
  otherwise, it hands over. The owner raised the limit from about
  200k on 2026-12-17, to have fewer sessions: «ارفع الحد بحيث ننقلل عدد الجلسات يصل الى
  300 الف وفى هذه المرحلحة نحدد هل نعمل COMPACT ولا ننقل الشغل»
  (muhammadbayoumi/mbi-skills#132).
- **A hard piece that does need it** — a diagnosis half-way through, a design whose
  decisions are still being made with the owner — goes on here, once every decision so
  far is in the record word for word, so that a compaction loses nothing the record
  lacks.

**Above about 300k, whatever the topic, the session starts no new piece of work and waits
on nothing** — not CI, a run or another session. The waiting goes to a fresh session.
**A session that size left idle longer than the prompt cache lasts — an hour in the
desktop app, less on extra usage — hands over before it goes on:** the first turn after
the cache lapses writes the whole context again, which costs many times what reading it
does.

**The decision is taken at the first stopping point after about 300k** (a step ended, a
push, a posted review), so the context never fills to a compaction the session did not choose.
A compaction costs a full pass over the context, keeps a summary the session did not
write, and the session then reads again what it lost; a handover keeps every decision in
the record. So a session compacts only with the record current, and says so first on the
issue it owns, or, owning none, to the owner. Measured on 2026-12-14 (#132): 37 compactions
in one day, and a call above 250k cost 2.5 times one at 100k.

**A session does not see its context grow inside a turn, so a hook tells it.**
`tools/context_line.py`, installed in the user's settings, reads the last call's context
after each tool call and each prompt. Past about 300k it tells the session once, and again
every 25k. That message is the first stopping point's signal: the session finishes the
step it is in, then hands over or asks for `/compact`, as above. Measured on 2026-12-18 and
12-19 before the hook existed (#198): no session stopped at 300k, and all 23 compactions
were the automatic one, at a median of 368k. The owner's choice, 2026-12-19: «طبّق الخيار
الموصى به في #198».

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
