---
name: mbi-diagnose
description: How a bug, a wrong number or a slowdown is diagnosed before anything is fixed — a loop that goes red on the symptom, ranked hypotheses that each predict, one probe per prediction, and a stop for the owner's word before the fix. Use when something is broken, throwing, failing, flaky, wrong or slow; when asked to "diagnose", "debug" or "find out why"; and before changing code or a test to make a symptom go away.
---

# Diagnosing bugs

**The project's half of this skill is `.claude/mbi-diagnose-profile.md`, at the root of
the repository the bug is in. Read it first.** Where that file is absent, a project that
has not renamed it yet (muhammadbayoumi/mbi-skills#115) still keeps it under the skill's
old name, `.claude/diagnosing-bugs-profile.md`: read that one instead. It names the loops
the project has, what a loop never runs against, and where the evidence is. Its sections
are set out once, in `profile-template.md` beside this file
(`${CLAUDE_SKILL_DIR}/profile-template.md`). **A project with no profile is diagnosed on
what is here, and the report says so.**

**Nothing is fixed before the owner's word.** The diagnosis ends in a report — the cause,
its evidence, the proposed fix — and stops. The word is the owner's answer to that report:
a "just fix it" said before the diagnosis starts it, and does not answer it. Until a probe
has confirmed it, a cause is a **hypothesis**, and every sentence to the owner calls it
one. A fix built on a cause nobody confirmed is how a test gets "fixed" around a real
defect, and how advice given one hour is taken back the next.

The stop is for a symptom in what is merged, or in what the owner saw. A failure that is
red on the session's own branch, green on the trunk, and caused by a line the branch wrote
is part of that change, and is fixed there with no stop. One the branch only exposes, in
code already merged, takes the stop.

## 1 · A loop that goes red on the symptom

Without a pass/fail signal that goes red on *this* bug, no amount of reading code finds
the cause. Build one, in roughly this order:

1. a failing test at whatever seam reaches the bug;
2. a script against a server running on this machine;
3. a command run on a fixture, its output diffed against a known-good copy;
4. a headless browser driving a local build, asserting on the page, console or network;
5. a captured trace — a request, a payload, a log — replayed through the code path;
6. a throwaway harness: the smallest part of the system that reaches the code path;
7. many random inputs, when the bug is "sometimes wrong";
8. `git bisect run` over a check, when it appeared between two known states;
9. the same input through the old and the new version, outputs diffed.

**A loop runs only on what cannot change or be harmed under it**: fixtures, a frozen copy
of real input, data already stored — the profile names them. **Never against a live site
or a production system, and never with the owner as a step in the loop.** Asking the owner
once for a captured artifact is not a loop.

**The loop runs where the symptom was seen.** A sandboxed shell, another build or another
machine is another environment until the loop has gone red there on the symptom itself.
Where that is a live site, the loop runs on a frozen copy of what the site served.

Then tighten it: faster, a sharper assertion (the symptom, not "did not crash"), the same
verdict every run (pinned time, seeded randomness, no network). A bug that shows only
sometimes is looped until it shows often enough to debug against.

**Where no loop can be built, stop and say so**, list what was tried, and ask the owner
for one of: access to what reproduces it, a captured artifact with the secrets cut, or
leave to add temporary, tagged instrumentation to the build or system the owner names. No
hypotheses without a loop.

**Done when one command, already run and its output shown, is:** red on the owner's exact
symptom and able to go green once it is fixed; deterministic; seconds, not minutes; and
runnable unattended.

## 2 · Reproduce, then minimise

The loop must produce the failure the owner described, not a different one nearby — a
wrong bug gets a wrong fix. Capture the exact symptom: the message, the wrong value, the
timing. Then cut inputs, callers, config, data and steps **one at a time**, re-running
after each cut, until every element left is load-bearing: removing any one turns the loop
green.

## 3 · Three to five hypotheses, ranked, before testing any

One hypothesis tested at a time by reasoning anchors on the first plausible idea, and each
one that dies costs a round. Write them all first. Each states its prediction:

> If <X> is the cause, then changing <Y> makes the symptom disappear, and changing <Z>
> makes it worse.

A hypothesis without a prediction is discarded or sharpened.

## 4 · One probe per prediction

Change one variable at a time. A debugger first, then targeted logs at the boundaries that
tell the hypotheses apart; never "log everything and search". **Tag every temporary log
with one unique prefix**, so the cleanup is one search. For a slowdown, measure a baseline
first and bisect against it.

**A cause is confirmed when its probe moves the loop the way it predicted**, and the other
predictions fail. Code that looks wrong is not confirmation. The diagnosis can end in
"nothing is broken in the current code"; that goes to the owner the same way.

## 5 · The stop

The report, in the owner's language:

- the symptom, in the owner's words, and the command that reproduces it, with its output;
- the cause, and the probe that confirmed it; each hypothesis that died, and what killed
  it;
- the proposed fix and what else it touches; the regression test and its seam, or that no
  correct seam exists;
- one question per decision the fix needs (fix as proposed, another way, or leave it),
  each put as `mbi-ask` says.

**Nothing changes before the answer except what the diagnosis added**: the loop, its
fixtures and the tagged instrumentation, which stays until the cleanup whatever the answer
is. The code under diagnosis and its existing tests stay as they were.

## 6 · The fix, test first

The regression test comes before the fix, and only at a **correct seam**: one where the
test exercises the bug as it happens at the call site. A seam too shallow to replay the
chain that triggered it gives false confidence, and **no correct seam is itself a
finding**, recorded. At a correct seam: turn the minimised repro into a failing test,
watch it fail (a red forced by mutating code or a fixture is trusted only after a diff
against a pristine copy shows the mutation landed), fix, watch it pass, then re-run the
loop from step 1 on the original, unminimised scenario.

## 7 · Cleanup

- the loop from step 1 no longer goes red;
- the regression test passes, or the missing seam is recorded;
- no tagged log is left — search for the prefix;
- every throwaway harness is deleted;
- the commit or PR states the confirmed cause, and the hypotheses that died.

## Secrets

Commands, outputs and captured artifacts are shown, so **every secret is cut first** and
replaced with `<REDACTED>`. A loop reads credentials from the environment, never from
anything it prints. Quote only the lines that carry the signal: a captured request
carries its authorisation header.
