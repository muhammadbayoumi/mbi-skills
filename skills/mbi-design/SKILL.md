---
name: mbi-design
description: How anything a user sees or does in a product is designed before it is built — a page, a control, a state, a sentence, the steps of a task. The project's design system at its pin is the base; every element is mapped to it, every departure is shown to the owner side by side, the proposal passes a critical review, and only then is it built and opened as a PR. Use before changing any screen, page, panel, dialog, menu or ribbon, or drawing a new one, a mock-up included; before writing interface copy; and whenever a design or UI review is asked for.
---

# Designing what the user sees and does

**The project's half of this skill is `.claude/mbi-design-profile.md`, at the root of the
repository the work is in. Read it before the first stage.** Where that file is absent, a
project that has not renamed it yet (muhammadbayoumi/mbi-skills#115) still keeps it under
the skill's old name, `.claude/design-the-experience-profile.md`: read that one instead.
It carries what this file cannot know. Its sections, and what goes in each, are set out
once, in `profile-template.md` beside this file
(`${CLAUDE_SKILL_DIR}/profile-template.md`). **A project with no profile has no design
system on record.** The session says so, offers to build the profile from the template,
and stops before stage 2: a reference map needs a reference, and which one is the owner's
decision.

One question, answered before any code: **what will the user see, what will they do, and
what does each part of it rest on?** The user is whoever the profile says uses the
surface; the owner is who chooses. A screen built from taste ships taste, and the next
session cannot tell a decision from an accident. A screen built through this skill carries
its reasons with it.

It covers the whole experience, not only the look:

- **the interface**: pages, components, colours, sizes, icons;
- **the work**: where a task starts, how many steps it takes, what each press does;
- **the words**: titles, labels, buttons, errors, empty states;
- **the states**: loading, empty, failed, the backend down, long text, real data in every
  script the project holds.

## The base, and the only three ways off it

**The design system the profile names, at its pin, is the base**, read in the order the
profile's sources document ranks them. An element leaves it for one of three reasons only,
and the reason is written beside the element:

| reason | when |
|---|---|
| **gap** | the design system does not cover the point, or does not cover it well enough |
| **the owner's preference** | the owner is not comfortable with a detail and wants another source to handle it |
| **study-backed proposal** | this session proposes a different answer, from a study it can show |

**What the profile keeps native, or translates because the platform imposes it, is the base
as it stands on this platform**, not a departure: its row cites the design system's element
and the profile's rule. Only the owner sets that boundary. A choice the platform does not
impose — a typeface, an accent, an overlay or a toast left out — is a departure.

**Every departure is shown to the owner before it is built**: where the design system
specifies the point, its version and the alternative side by side; for a gap, the proposal
and the source it rests on — as an image or an HTML page, with the measurements that
decide it (contrast, width, count of steps). The owner chooses from the picture, not from
a description, and the choice is put to them as `mbi-ask` says. A departure
the owner approves becomes a row in the record of departures the profile names: a gap row
or a mandate row, with its reason. A source the profile bars governs nothing the design
system covers.

The comparison is drawn the way the mock-up is: the whole surface, its frame included, at
every size the profile names for it, side by side, one image per option. A cropped strip
hides what the option does to the page. Where an option shortens text, a second image
shows where the full text appears: the tooltip open, the log expanded. The owner must be
able to read every word before choosing.

**A name or an icon is the owner's to choose**, on every path, the short one included: a
product's, a module's or a command's name, and the icon beside it. It goes to them as three
options, each drawn in place as a comparison is, put as `mbi-ask` says.
A name and an icon that a session picked and showed as done were struck on 2026-12-09: the
owner asked for three of each instead.

Nothing is final. When the pin moves, or the design system changes a rule, every departure
that rested on the old rule is re-opened and shown again.

## The stages

Each stage closes before the next opens. The record of each lives where the profile says
a study is recorded; nothing is recorded in a repository file but the record of departures
and the profile.

**The short path.** A change to copy, or to a value, inside a design that is already
approved runs three steps in place of stages 2 to 6, and only when it adds no new state,
no new flow, no new control and no new layout. Approved means the owner's confirmation
is recorded on the design's study record: a page with none, however long it has shipped,
takes every stage. These limits are the owner's: a change that goes past any of them, or
might, takes every stage.

1. **Intake**, as stage 1, naming the approved study the change sits inside.
2. **The words and every state it touches.** Each changed string is read against the
   writing guide the profile names, at 0, 1 and many where it counts. Each state where the
   change shows is drawn before and after, through the harness, at every size the profile
   names for the surface, with the longest real text, every script, and the contrast of
   each changed colour computed. A value the design system does not hold is a departure:
   it is shown side by side as the base requires, and its mandate row lands as stage 7
   says.
3. **The owner's confirmation** of those pictures, recorded on that study's record.
   Nothing is built before it.

Stages 7 and 8 then run as written, and the PR carries the same pictures.

### 1 · Intake

- Name the page or flow, and read its study record and everything it links.
- Read the owner's platform architecture, at the address `mbi-merge-path` gives under *The
  architecture every project follows*.
- List the open PRs, and the open studies, that touch its files or its decision. A page
  someone else is changing is not started.
- Read the code that draws it today, with `file:line`.

**Closes when** no open PR or open study collides, and the current behaviour is written
down.

### 2 · The reference map

Check out the design system at the pin, the way the profile says, and search it rather than
recalling it. For **every element** of the proposal, write one row: element · reference ·
class.

- **S**: a clause in the design system's documentation, a component in its library, or its
  own product's code at the pin, in the order the profile's sources document ranks them,
  cited the way the profile says. The design system's own product is often the best
  reference: a job list, a log, a settings page, a destructive menu item. Search it for the
  same problem before inventing an answer.
- **T**: the profile keeps the element native, or translates it as the platform imposes;
  cite the design system's element (or, where it has none, the platform's control) and the
  profile's rule.
- **M**: a mandate row in the record of departures already departs here, within its scope;
  cite the row.
- **R**: the design system is silent on the point, and a rule of the rules document the
  profile names decides it; cite the rule.
- **G**: the design system is silent, and a gap row in the record already names a source.
- **N**: the design system is silent, and no source is recorded yet.

The class is honest or it is useless. If only three of seven statuses come from the
reference, the row says three of seven.

**Closes when** every element has a row.

### 3 · Closing the gaps

Every **N**, and every departure not yet on the record, is resolved before the mock-up is
shown:

- **A gap** gets a source the profile's gap rule allows, cited with the reason it was
  chosen. Where the profile sets no gap rule: a widely followed official source — W3C
  (WCAG, WAI-ARIA, APG, CSS), ECMA-402, the platform's own guidance the profile names — or
  a published design system for vocabulary only. Its gap row lands as stage 7 says.
- **The owner's preference, or a study-backed proposal**, gets the side-by-side comparison
  described above. Its mandate row lands as stage 7 says.
- **An N that is a capability the backend lacks** is not a design gap. It goes to the owner
  as a decision, with the options and the measured cost of each, put as
  `mbi-ask` says, and the study waits for the answer.
- A design-system value that fails a WCAG criterion is **not** quietly replaced. First look
  for a composition that keeps the system's values and passes; only then offer a
  departure. For example, a warning colour that fails 4.5:1 as small text on white can go
  on the icon, which needs only 3:1, while the words take the foreground colour: every
  value stays the system's.

**Closes when** no **N** is left, and the owner has chosen every departure from its
picture.

### 4 · The mock-up

Built in the real harness, from the real parts. A mock-up that approximates approves a
screen that will not exist. Its code lives on a branch that never merges: there it may
change the shared components and tokens, but it never types a value into the mock's own
styles. "Nothing is built" in stage 6 means nothing merges.

- **Render it** through the harness the profile names for the surface, so the frame, fonts,
  tokens and theme are the shipped ones. Where the profile names no harness for a surface,
  the session says so and stops before the first picture of it: the harness comes first,
  as its own change the owner approves, and the profile names it when it lands. The host
  application running a development build counts as a harness when the profile says how
  each state is reached in it.
- **A picture is taken only for what neither the code nor the accessibility tree can
  say**, and the session names that question before it takes one. What the code holds is
  read from it: a string, the controls a state shows, whether a control has an icon, the
  colours of the product's own bitmaps. What is on screen is read from the tree, with
  names, sizes and states: UI Automation on Windows, the DOM in a page. A picture is left
  for what the owner chooses from, and for what the host draws or lays out where no tree
  reports it. A width where the host folds a group is found by a script that resizes and
  compares, never by a picture at each width; it goes on record in the profile, and is
  measured again only when the change touches what decides it. Pictures for the owner are
  captured by script, and the session looks at each composed image once before it is
  sent, not at each shot. A state the host will not show a scripted session, such as a
  tooltip that a synthetic hover does not open, is reported as not seen after two tries,
  with its words from the code. The owner set this on 2026-12-10, pictures where they are
  needed and not for everything, after two ribbon studies had looked at 761 pictures in
  about four hours, most of them of Excel, two in five measuring widths by eye, chasing a
  tooltip, or re-reading their own pictures.
- **Use the shared components** and their tokens.
- **Every size the profile names for the surface, and every theme on what the product
  draws or supplies.** A surface the host draws natively, such as an Office ribbon or a
  browser's toolbar, takes a theme pass only for what the product puts on it, such as its
  own bitmaps. A change to its words, or to the host's own icons, needs none.
- **Real data:** the project's own records, in every script and direction it holds, and the
  product's own strings — what the backend returns, or the client's copy as it ships —
  never prettier copy. A sentence the product does not produce is not shown.
- **Every state**:
  - the normal list;
  - filtered, and filtered to nothing: the empty list names which narrowing emptied it;
  - a menu open;
  - a dialog;
  - loading;
  - refresh in progress;
  - a failed read, and a press that fails or gets no answer;
  - empty;
  - the backend down;
  - the longest real text;
  - each transitional status;
  - the limit or paging case;
  - a live tick: what the user selected, typed, focused or opened survives the redraw;
  - the shortest height the profile names for the surface: the last element of the page can
    be reached;
  - every optional block absent at once: what was on either side of them is not left
    touching;
  - where the change moves *when* a sentence is said rather than its words, the same
    instant before and after;
  - where a page's words depend on something that can change while it is open, the page
    left open across that change, as well as entered after it;
  - every answer that can arrive after the page stopped waiting for it, and our own code
    failing while it handles one: each is drawn as the same answer on time would be, and
    focus lands on a control that is still there;
  - every state the profile adds for its platform.
- **Numbered markers** on the elements, and **one reference sheet**: marker · element ·
  reference · class. Each image shows every size side by side.
- Send the images to the owner, and post the sheet on the study record.

**Closes when** every state is rendered at every size, in every theme the list above asks
for.

### 5 · The critical review

The session that drew the mock-up does not review it alone. An independent reviewer (a
subagent given only the mock-up, the sheet, this skill and the project's profile) attacks
it on every axis. It reports each finding as *must fix*, *should fix* or *optional*, the
way the `mbi-review` skill does:

1. **References.** Is each class true? Is anything claimed as S or T that is really the
   proposal's own idea?
2. **Values.** Do sizes, colours, radii and type come from the shared components and the
   design system's tokens, or from the platform where the profile keeps a control native,
   or were they typed?
3. **Accessibility, measured.**
   - Contrast computed from the drawn colours: 4.5:1 for text, 3:1 for icons and borders.
   - Keyboard path and focus order.
   - Menu and dialog keyboard models, and how each overlay closes: Escape, focus leaving
     it, a press outside it, and a press on its own labels, which must not.
   - Live regions, or the platform's equivalent, for changes.
   - Touch targets.
4. **States.** Is any state from stage 4 missing, the profile's included?
5. **Honesty of the data.** Does every sentence and number exist in what the backend
   returns? Does a state claim a cause it cannot know? Where a shared component draws a
   record the row only matched, each field it shows is checked for whose it is.
6. **The project's rules**: no control without its capability, and no control drawn for a
   route or command that does not exist; one feature in one place; no silent failure; a
   plan is not an approval.
7. **Words.** Every string against the writing guide the profile names, and every count at
   0, 1 and many.
8. **The smallest size and every script.** Nothing that identifies a row is cut at the
   smallest size the profile names for the surface. Bidirectional text holds.
9. **Cost.** Requests added to the backend, polling, and anything that needs a backend
   change or a release. A live page is also measured where it runs: what each tick
   redraws, and the longest task it costs at the largest real list.
10. **Collisions.** Open PRs, studies and issues on the same files or the same decision.
11. **The project's own axes**: every check the profile adds.

Every *must fix* and *should fix* returns the proposal to the stage it came from.

**Closes when** a review returns none.

### 6 · The owner's confirmation

The owner sees:
- the images;
- the reference sheet;
- the departures with their comparisons;
- the review's result.

The answer is recorded on the study record. **Nothing is built before it.** A question of
how the interface behaves is not handed to the owner to answer; the study answers it from
the sources, and the owner reviews the answer. A name or an icon is the owner's, as the
base says.

### 7 · Building it

- Size the build before the first edit. Over the `mbi-review` skill's split threshold it is
  split into parts the owner approves, each a PR that merges on its own: assets and rules
  first, then the page, then what narrows it.
- Place each new piece in its part before the first edit, as `mbi-review` sets out under
  *The four parts*: the page and its view are interface, and a rule or a calculation the
  page shows is core. Before a new feature, a repository with no dependency test gets one,
  as that section says.
- Tests first, which fail on today's code:
  - tests through the same harness, at every size;
  - the contrast of every state colour;
  - each control's route or command;
  - a state read while a request is in flight holds the request until the test releases
    it, with the pointer off the control: a timer lets a fast machine finish first, and
    hover brings back the style the test reads.
- Then the change, using the shared components. Then break the fix on purpose and watch the
  tests fail.
- The gap and mandate rows from stage 3 land in the record of departures through this PR.
  Where the profile puts that record in another repository, they land through a PR there
  that links this one and merges before it.

### 8 · The PR

The body carries:
- the reference table;
- before and after images at every size;
- the departures, each with its picture;
- each new piece with its part, from stage 7;
- the review's result.

It merges through the `mbi-review` skill's gate, like any other change.

### 9 · Teaching this skill

Each run ends by asking **what this skill missed**: a state nobody listed, an axis the review
did not have, a source that should have been searched first. A lesson about this project
goes into its profile, in the same PR — a state or a review check in the place the template
gives it. A lesson that would hold in any project is recorded with the `mbi-feedback`
skill: this file is shared, and it changes only in its own repository.
