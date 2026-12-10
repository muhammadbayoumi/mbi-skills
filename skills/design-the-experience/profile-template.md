# Design profile — <project>

<!-- The template for a project's half of the `design-the-experience` skill. Copy this file
     to `.claude/design-the-experience-profile.md` at the root of the project's
     repository, replace every <…> and every instruction in italics, and delete these
     comment lines. If the repository's .gitignore ignores `.claude/`, change that line to
     `.claude/*` and add `!.claude/design-the-experience-profile.md` after it: a negation
     under an ignored directory has no effect, and git never tracks the file.

     The numbered sections are the contract the skill reads: keep all seven, with these
     headings and this numbering. A section that does not apply stays, and says "None"
     with the reason. Which design system a project uses, what stays native and what is a
     departure are the owner's decisions; this file records them, it does not make them.

     Standing facts only. A study, a finding or a decision in progress goes in the
     project's record (section 6), never here. A point the owner has not decided yet says
     "Not on record —" and the question, and the question goes to that record. A rule whose
     home is another document is pointed to, not restated. No `file:line`, no path from
     one machine, no secret.

     When this template changes, every project's profile is brought into line with it;
     the skills session's sweep compares each profile's headings with these. -->

The project's half of the `design-the-experience` skill. The skill is the same file in
every project and carries the stages, the three reasons for a departure, the states and
the review. This carries what it cannot know, and nothing else.

## 1. The design system and its pin

*The design system the owner chose as the base, the exact commit or version it is pinned
to, the file that names the pin (and its licence notice, where one is kept), and the
command that checks it out for searching. Where another project owns the pin, say which,
and whether this project follows it or holds its own. The citation form a reference row
uses (for example `path@<pin>:line`).*

## 2. Its sources, in order, and the record of departures

*The document that ranks the design system's own sources when they disagree — point to it,
do not restate it. The file that records departures, and where in it gap rows and mandate
rows go; where it is in another repository, which one, and how a row lands there. Any
source barred from governing what the design system covers. The project's
rules document, which an R row cites.*

## 3. The surfaces and the harness

*Every surface a user sees — a web page, a side panel, a dialog, a native menu or ribbon —
and for each: who uses it (where the owner is the only user, say so); the harness that
renders a mock-up from the shipped parts — or the host application running a development
build, with how each state is reached in it — or "None" with the reason; and the shared
components and tokens it must use, by their authored files. For the host application:
how a script reads what it shows without a picture, such as its accessibility tree, and
the widths where it folds the product's parts, with the change they were last measured
at. What "the backend" and "a release" are here.*

*Where the design system is written for another platform: which native controls stay
native, and how elements are translated as the platform imposes. Where the project draws
its own version of a control the platform offers natively, which is the base: the native
control, or the design system's element translated. A translation is only what the
platform imposes. A choice it does not impose — a typeface, an accent, an overlay or a
toast left out — is a departure, and goes in the record of departures, not here.*

## 4. Sizes, themes, data, states and checks

*For each surface in section 3, every size a mock-up is drawn at and why. The smallest is
the floor the platform sets: WCAG's reflow width for a web page; for a desktop surface, its
narrowest width at the largest display and text scale it supports. The shortest height.
Every theme that counts here for what the product draws or supplies — the host's, the
operating system's (its contrast themes among them), the design system's — and which. The real data to draw with, its scripts and directions, and where it comes
from. The states this platform adds to the skill's list, and any check this project adds
to the critical review.*

## 5. The writing guide

*The guide every string is read against, at its pin, and where the project says how to
apply it.*

## 6. Where a study is recorded

*Where a page's study and the owner's answer live, how a session finds the study for a
page (a milestone, an issue per page, a label), and what happens when a page's study is
already closed.*

## 7. Gap sources for this platform

*The gap rule here, where it differs from the skill's: which kinds of source a gap may
take, and whether a part may be borrowed or only its vocabulary. Then the official
guidance this platform adds — a browser extension API, an operating system's or host
application's interface guidelines — and where the gaps already named, with the sources
each is studied against, are listed.*
