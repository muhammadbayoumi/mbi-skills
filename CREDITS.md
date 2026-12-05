# Credits

Some of the skills here carry text or structure taken from other people's work. Each
source is named below with what was carried over, and with its licence notice where the
licence asks for one.

## mattpocock/skills

`skills/diagnosing-bugs` is adapted from `skills/engineering/diagnosing-bugs` in
[mattpocock/skills](https://github.com/mattpocock/skills), read at commit `f3fc5632f401`
(2026-10-07). Carried over: the order of the phases (a feedback loop, reproduce and
minimise, ranked falsifiable hypotheses, one probe per prediction, the fix with a
regression test at a correct seam, the cleanup), the list of ways to build a loop, the
completion criterion for the loop, the tagged temporary logs, and the redaction rule.
Changed here: a stop for the owner's word between the diagnosis and the fix, loops only on
fixtures and stored data and never with the owner as a step, the loop run where the
symptom was seen, and a profile for each project's facts. Not carried over: the
human-in-the-loop script, and showing the ranked hypotheses to the user before testing
them. Here they reach the owner at the stop, each with what confirmed or killed it,
because a cause offered before its probe is advice that can be taken back an hour later.

The licence it was taken under:

```
MIT License

Copyright (c) 2026 Matt Pocock

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
