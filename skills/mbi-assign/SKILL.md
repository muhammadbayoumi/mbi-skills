---
name: mbi-assign
description: Which model does a task - study, plan, build, small mend, review, mechanical work, reading pictures, Arabic text for the owner - at which effort, who stands in when that one is at its limit or its place is taken, and what may never be sent to it. It keeps one table, and a ledger of finished tasks that the table learns from. Use before naming a builder or a reader for any task; when a builder's limit runs out and its work needs another; when the owner asks who should do something («مين ينفذ», «انهى موديل», «يبنيها مين», «مين يراجع»); and when a task's pull request merges, to add its line to the ledger.
---

# Who does a task

The owner asked for it on 2027-01-02 (#238): «نبنى skill اثناء العمل ونطورها … تحدد modell الى
هينفذ سواء البناء او المراجعة». This skill chooses. How the work is then done is elsewhere:
`mbi-handoff` writes the task, `mbi-delegate` runs GLM, `mbi-review` is the gate.

Choose in this order: what is forbidden, then the table, then who is free.

## 1. What no result can change

- **No Claude session builds.** Claude studies, plans, writes the task and reviews; one agent
  builds (the owner, 2027-01-02). Claude makes a **small mend** itself: two files at most,
  about 30 lines, no design choice. Anything bigger goes back to the builder.
- **Who built it never gives the verdict,** and never counts as one of its readers.
- **What a model reads leaves the computer:** ChatGPT's goes to OpenAI, GLM's to Z.ai,
  Antigravity's to Google, which may use it to improve its products. So none of them gets a
  secret, a customer's data, the owner's own files or pictures, or a folder that holds one.
  Such a task stays with Claude, and what has to be built from it is described with made-up
  values.
- **No builder merges, pushes to the trunk, or gets a flag that turns its permission checks off.**
- **A Claude model that costs more than the session's own** only when the owner asks for it.
- **Neither quality nor tokens is traded for the other** without the owner's choice.

## 2. The table

| kind in the ledger | first | when that one is not free | effort | reading of the result |
|---|---|---|---|---|
| `study`, `plan` | Claude, the session that holds the task | wait, or the coordinator names another session | the session's own | the owner, where a choice is theirs |
| `build`, ordinary | ChatGPT | GLM | `medium` | one reader |
| `build`, important, or more than one part of the code | ChatGPT, split to one goal each | GLM, split smaller | `high` | three readers |
| `build`, up to about 150 lines in 8 files, every case written out, no picture to look at, tests that the session can run in minutes | GLM or ChatGPT, whichever is free; Antigravity when both are busy | the other two | Antigravity `high` | by its weight, and the session runs the build and the tests |
| `mend`, small (section 1) | Claude, the session that reviewed | none needed | the session's own | the session's own read |
| `mend`, bigger | the builder that built it, in the same conversation | another builder, with the findings as a written task | as the build | the reader whose finding it answers |
| `review` | Claude | the gate waits; ChatGPT's read never replaces it | `mbi-review`, *The model follows the question* | each finding is tried against the code |
| `review`, a second reader on important work | ChatGPT, read-only, when it did not build it | a second Claude reader | `high` | the same |
| `mechanical`: run a list, count, search, and report | a script; else the cheaper Claude model that `mbi-review` names | the session itself | `low` | the session checks the output |
| `picture`: read a screenshot or a sheet | Claude | none: not measured for the others | the session's own | the owner, for a look |
| `arabic`: text for the owner | Claude | none: not measured for the others | the session's own | the owner |

**The weight** is the owner's (2026-12-26): important work has three readers, ordinary work
one, simple work its session's own read. `mbi-review` says which is which.

**What each row rests on,** so that nobody takes a habit for a measurement:

- **ChatGPT before GLM for builds, for its time and not for its code.** In the first ledger (34
  and 62 builds) the median build took ChatGPT 14 minutes and GLM 31, and GLM loses a run that
  reaches its turn limit before it commits. Most faults of both came from the task's text. Of
  the builder's own, ChatGPT had more: 0.5 a task against 0.1. So GLM is a full stand-in, and
  the better first choice where time does not press. **Do not compare their `first time` numbers:** in mid-December a finding went back
  to GLM, and later the reviewer mended it on the branch. Only `blocking`, `own` and `minutes`
  compare.
- **ChatGPT at `medium`.** Every ChatGPT build in the first ledger whose effort is known ran at
  it. Nothing in the ledger says yet what `high` or `xhigh` buys. So name the effort in the
  command: a default in a settings file changes unseen.
- **ChatGPT is checked closely** all the same («راجع ورا chatgpt كتير لانه بيسهو»). Two builds of
  more than a thousand lines, not finished when this was written, came back with eight and
  twelve findings (Xadd-in#3205, Xadd-in#3208). That is why a large build is split.
- **Antigravity last, and small.** Two tasks: 81 and 144 seconds, nothing that blocked, and 7 %
  and 12 % of its weekly limit. It edits files and runs nothing, so a fault that only a run
  shows is the session's to find.
- **The makers' words,** read on 2027-01-02, are weaker than the ledger. Anthropic starts Opus
  5.6 at `medium` and recommends it for complex agentic coding, and Sonnet 5.6 for well-scoped
  work ([choosing a model](https://platform.claude.com/docs/en/about-claude/models/choosing-a-model),
  [effort](https://platform.claude.com/docs/en/build-with-claude/effort)). Google describes
  Gemini Helium as its fast model for focused execution
  ([models](https://antigravity.google/docs/models)). Z.ai names long tasks as GLM-5.4's
  strength ([GLM-5.4](https://docs.z.ai/guides/llm/glm-5.4)). No OpenAI page that compares its
  efforts for this work was found.
- **`study`, `plan`, `mechanical`, `picture`, `arabic`:** not measured yet. Those rows are the
  owner's rules and today's practice.

## 3. Who is free

Look it up each time. No limit or reset date is written here, because it is wrong a week later.

- **Claude:** the session's usage tool. `mbi-review` says what stops at 75 %.
- **GLM:** `mbi-delegate`'s launcher waits for a place and names the reset when the quota is used up.
- **Antigravity:** `agy usage --json`. Compare what is left with what the last tasks took.
- **ChatGPT:** the limit its app shows.
- **Places on the computer,** for all sessions together: the project's coordinator holds the
  count. With no place free the task waits; ask the coordinator, and never start one more.

## 4. Say the choice

One line, where the task is recorded: kind, model, effort, stand-in, readers, and the reason
when it departs from the table. A departure is allowed; an unexplained one teaches nothing.

## 5. The ledger

`ledger.csv` beside this file holds one line for each finished task, and only numbers: no
title, no path, nothing of a project but its pull request's number. The findings in words go in
the builder's log, as `mbi-handoff` section 5 says.

**The session that held the task writes the line when its PR merges or stops,** at the end of
that same log comment, in backticks. For a review or other work with no log, the comment goes
on #238:

`ledger: 2027-01-02,Xadd-in#3238,build,gemini-helium,high,162,1,1,0,0,0,mended`

The columns are `date,pr,kind,model,effort,lines,minutes,rounds,must,should,own,result`:

- **An empty value means not measured.** Never guess one.
- `lines`: added and removed, tests included. `minutes`: the model's runs, added up.
- `rounds`: 1 when nothing went back to a builder, and one more for each time it did.
- `must`, `should`: the blocking findings of its review. In a `review` line, those the reader
  gave that held. `own`: how many were the builder's own fault and not the task's.
- `result`: `clean`; `mended`, by the reviewer on the branch; `returned`, to a builder;
  `stopped`, with nothing merged.

**Never add to the live clone.** Lines are gathered into the file on a branch of
`muhammadbayoumi/mbi-skills`, when five or more wait or the steward sweeps:

```
gh api repos/muhammadbayoumi/mbi-skills/issues/<log>/comments --paginate -q '.[].body' | python skills/mbi-assign/ledger.py add
python skills/mbi-assign/ledger.py table
```

A line that is there already is passed over, so the whole log can be given each time. One bad
line stops them all, and the message says which to mend.

## 6. When the table changes

- **Only when the ledger shows it,** and the change carries the count beside it. A row that the
  script marks `hint` rests on fewer than 10 tasks (this skill's own figure): it may move who
  is tried next, never who is trusted with important work.
- **Read the causes first.** When the faults are the task's, a better task is the cure, not
  another model.
- **Compare like with like:** the same kind, about the same size, the same rule for who mends.
- Section 1, and a new builder, are the owner's to change.
