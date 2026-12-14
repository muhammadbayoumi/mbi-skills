---
name: mbi-ask
description: How an open decision goes to the owner — as choices, the recommended one first with its reason and its source, each saying with numbers what the output becomes; a choice the owner has to see is drawn first, on a page built from the project's own model, every number asserted and the layout checked by script; then it is asked with the question tool, and the answer is recorded word for word. Use before putting any open question to the owner; when the owner asks for the open questions as choices («اعرضها باختيارات», «الاختيار الموصى»); and when they cannot follow the choices («فهمنى بمثال artifact»).
---

# Putting a decision to the owner

**The project's half of this skill is `.claude/mbi-ask-profile.md`, at the root of the
repository the work is in. Read it before the first page.** Where that file is absent, a
project that has not renamed it yet (muhammadbayoumi/mbi-skills#115) still keeps it under
the skill's old name, `.claude/put-it-to-the-owner-profile.md`: read that one instead. It
names the model a page is built from, the drawing kinds, the drawing style, and where
pages go. Its sections are set out once, in `profile-template.md` beside this file
(`${CLAUDE_SKILL_DIR}/profile-template.md`). **A project with no profile is served on
what is here, and the session says so**: it names the model it built the page from, and
offers to build the profile from the template.

**The owner chooses from what they can see, and every number they see comes from the
project.** On 2026-12-09 the owner asked for every open question as choices, with the
recommended one marked: «كمل واى اسئلة معلقة اعرضها باختيارات وضع الاختيار الموصى». Four
engineering questions then went to them as text with choices, and they answered «انا مش
فاهم الاختيارات فهمنى بمثال artifact». From then on each engineering choice went to them
as a page drawn from the project's own model, and they answered every question put to
them that way.

## Every open question, as choices

Every open question goes to the owner as choices, whichever skill raised it. This skill
says how a question is put. A skill that owns a kind of question says what goes into it,
and points here:

- `mbi-design`: a departure from the design system, as its side-by-side
  comparison; a name or an icon, as three options drawn in place; a capability the
  backend lacks, with the measured cost of each option.
- `mbi-review`, when the owner asks for a review: "do nothing" among the options, and each
  option's effort, risk, blast radius and maintenance burden.
- `mbi-diagnose`: fix as proposed, another way, or leave it.

Whatever the kind:

- **The recommended choice comes first, with its reason.**
- **Each choice says, with numbers, what the output becomes**: the bars, the widths, the
  counts, the warnings it gives. Its name alone says nothing the owner can weigh. A name
  or an icon has no numbers; it is drawn in place instead.
- **The source of each recommendation is cited**: the clause, the project's rule, a
  measurement, the owner's earlier answer. A recommendation that no source settles is
  marked as the session's own.

## A choice the owner has to see is drawn first

An engineering choice, a layout, or anything with dimensions gets a drawn page before the
question is asked, and so does any choice the owner says they cannot follow. Each option
is drawn side by side, in the drawing kinds and the style the profile names: for
reinforcement, an elevation, sections and a bar schedule; for a UI, windows to scale. A
choice that its own skill draws, a departure's side-by-side comparison or a name or an
icon in place, is drawn and checked as that skill says; the page and the builder below
are for the rest.

- **Built from the project's own model; only its inputs are typed.** The builder imports
  the model the way the profile says. What the question is about and what each option
  sets, such as the beam and the bars, are given to the model by name. Every number that
  follows from them is put from what the model returns, never typed. For an option the
  model does not hold yet, the builder patches the model in memory; the model's file does
  not change before the owner has chosen.
- **Checked by its builder.** The builder asserts every number the page shows against
  the values it put: the model's, and the inputs. It writes no page while a number
  differs from its value, while a number stands on the page with nothing tying it to a
  value, or while a warning the model gave is missing from the page. It cannot tell a
  value typed in place of the model's from an input; the rule above is the session's to
  keep.
- **Checked for layout by script, not by looking at screenshots.** When the page loads,
  a bounding-box pass runs over every drawing. It marks each label that overlaps another
  or runs past the edge of its drawing, and reports them as text. The session reads that
  report through the browser's JavaScript tool, and the page goes to the owner only when
  it reports none. The pass was added on 2026-12-09, after two level labels were found
  overlapping on an elevation.
- **The session looks at the rendered page once**, before it is published. The script
  measures boxes; it cannot tell whether the drawing shows what the question asks.

`builder/` beside this file (`${CLAUDE_SKILL_DIR}/builder/`) is the skeleton: the page
template, in light and dark; `build.py`, which imports the model, computes each option,
asserts each number shown, writes the page, and prints each option's line for the
question from the same numbers; and the overlap check the page runs on load. A page
starts as a copy of that folder, in a folder of its own outside the repository, and is
built and rendered there. `mbi-record` keeps it from that folder, and the session's
worktree is never touched.

## Asking

The session publishes the page and gives its link. Then it asks with its question tool:
the recommended option first and marked as recommended, each option with its numbers, and
each pointing at its section of the page, so the owner reads every choice beside its
drawing. A question that needs no page is asked the same way, without one.

## Recording

The answer goes on the record of the study the question belongs to, word for word, with
its date, as `mbi-record` says. The page and its builder are kept as `mbi-record` says.

## What is not put to the owner

**A question the sources settle.** The session answers it from them, and cites them
instead of asking. A question of how an interface behaves is one of these:
`mbi-design`'s study answers it, and the owner reviews the answer.
