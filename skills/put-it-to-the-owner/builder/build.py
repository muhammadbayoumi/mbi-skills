"""Build a page that puts one decision to the owner, drawn from the project's own model.

    python -I build.py --model <the model's .py file> --out index.html

A skeleton. A page starts as a copy of this folder, in the place the project keeps its
pages. The part marked QUESTION is then rewritten for the decision at hand, and the rest
stays as it is. The standard library only.

Every number the page shows comes from the model through `Values`: `put` keeps a value
the model gave, or was given, and `show` writes it into an element that names it. Before
anything is written, `check` reads the finished page back and stops the build when a
number differs from its value at the digits shown, or when a number stands on the page
with nothing tying it to the model. A number typed into the page is the defect this
exists for, even when it happens to be right: nothing keeps it right when the model
changes. Text inside <cite>, <code> and <time> is a source, a name or a date, and is not
read for numbers.

On success it prints the question for the question tool, as JSON: the options in the
page's order, the recommended one first, each with its numbers and its section.
"""
from __future__ import annotations

import argparse
import html
import importlib.util
import itertools
import json
import math
import pathlib
import re
import sys
import types
from dataclasses import dataclass
from html.parser import HTMLParser

HERE = pathlib.Path(__file__).resolve().parent
TEMPLATE = HERE / "page.html"
LAYOUT_CHECK = HERE / "overlap.js"


class BuildError(Exception):
    """Why the page was not written."""


# ---- the model ---------------------------------------------------------------------------

def _beside(path: pathlib.Path) -> None:
    """Put the model's folder on the path, so the model's own imports of its neighbours work."""
    if str(path.parent) not in sys.path:
        sys.path.insert(0, str(path.parent))


def load(path: pathlib.Path) -> types.ModuleType:
    """The project's model, imported from its file under its own name. It is registered
    before it runs, as Python's own import does: a model's dataclasses look their module
    up there, and fail without it."""
    path = pathlib.Path(path).resolve()
    _beside(path)
    spec = importlib.util.spec_from_file_location(path.stem, path)
    if spec is None or spec.loader is None:
        raise BuildError(f"cannot import a model from {path.name}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_PATCHES = itertools.count(1)


def patched(path: pathlib.Path, edits: list[tuple[str, str]]) -> types.ModuleType:
    """The model with `edits` made in memory, for an option the model does not hold yet.
    Its file is never written. Each edit must match exactly once: an edit that matched
    nothing would patch nothing, and the page would draw today's model under the option's
    name."""
    path = pathlib.Path(path).resolve()
    _beside(path)
    source = path.read_text(encoding="utf-8")
    for old, new in edits:
        count = source.count(old)
        if count != 1:
            raise BuildError(f"the patch {old!r} matches {count} times in the model, not once")
        source = source.replace(old, new)
    name = f"{path.stem}_patched_{next(_PATCHES)}"
    module = types.ModuleType(name)
    module.__file__ = str(path)
    sys.modules[name] = module
    exec(compile(source, f"{path.name} (patched)", "exec"), module.__dict__)
    return module


# ---- the numbers -------------------------------------------------------------------------

class Values:
    """Every number the page may show, by key, as the model gave it or was given it."""

    def __init__(self) -> None:
        self._values: dict[str, float] = {}

    def __contains__(self, key: str) -> bool:
        return key in self._values

    def put(self, key: str, value) -> float:
        try:
            number = float(value)
        except (TypeError, ValueError):
            raise BuildError(f"{key} is {value!r}, not a number the page can show") from None
        if isinstance(value, bool) or not math.isfinite(number):
            raise BuildError(f"{key} is {value!r}, not a number the page can show")
        if key in self._values and self._values[key] != number:
            raise BuildError(f"{key} is given twice: {self._values[key]!r} and {number!r}")
        self._values[key] = number
        return number

    def get(self, key: str) -> float:
        if key not in self._values:
            raise BuildError(f"{key} is drawn or written, and the model never gave it")
        return self._values[key]

    def show(self, key: str, digits: int = 0, tag: str = "span") -> str:
        """The value of `key` to `digits` places, in an element that names the key: a
        <span> in the page's text, a <tspan> inside an SVG <text>."""
        return f'<{tag} data-key="{key}">{self.get(key):,.{digits}f}</{tag}>'


NUMBER = re.compile(r"[-−]?\d[\d,]*(?:\.\d+)?")
NOT_READ = {"head", "script", "style", "cite", "code", "time"}


class _Numbers(HTMLParser):
    """Every number in the text of a finished page, with the key of the innermost element
    around it that names one."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.open: list[tuple[str, str | None]] = []
        self.found: list[tuple[str | None, str]] = []

    def handle_starttag(self, tag, attrs):
        self.open.append((tag, dict(attrs).get("data-key")))

    def handle_endtag(self, tag):
        for i in range(len(self.open) - 1, -1, -1):
            if self.open[i][0] == tag:
                del self.open[i:]
                return

    def handle_data(self, data):
        if any(tag in NOT_READ for tag, _ in self.open):
            return
        key = next((key for _, key in reversed(self.open) if key), None)
        self.found += [(key, match.group()) for match in NUMBER.finditer(data)]


def check(page: str, values: Values) -> int:
    """Stop the build unless every number on the page is a value the model gave, at the
    digits shown. Returns how many numbers it read."""
    reader = _Numbers()
    reader.feed(page)
    reader.close()
    wrong = []
    for key, text in reader.found:
        if key is None:
            wrong.append(f"{text!r} stands on the page with nothing tying it to the model")
        elif key not in values:
            wrong.append(f"{text!r} names {key}, which the model never gave")
        else:
            shown = float(text.replace(",", "").replace("−", "-"))
            value = values.get(key)
            if abs(shown - value) > 0.5 * 10 ** -len(text.partition(".")[2]) + 1e-9 * max(1, abs(value)):
                wrong.append(f"{text!r} stands for {key}, and the model gives {value!r}")
    if not reader.found:
        wrong.append("the page shows no number, so nothing was checked")
    if wrong:
        raise BuildError("the page does not match the model:\n  " + "\n  ".join(wrong))
    return len(reader.found)


# ---- the options -------------------------------------------------------------------------

@dataclass
class Option:
    letter: str               # its section's id on the page, and what the question points at
    title: str                # what the option is; numbers through `show`
    outcome: str              # what the output becomes, with numbers through `show`
    drawing: str              # its drawing: an SVG, numbers through `show(..., tag="tspan")`
    recommended: bool = False
    reason: str = ""          # why it is recommended
    source: str = ""          # what the recommendation rests on; empty, the session's own


def plain(fragment: str) -> str:
    return html.unescape(re.sub(r"<[^>]*>", "", fragment)).strip()


def check_options(options: list[Option]) -> None:
    letters = [o.letter for o in options]
    if not options or len(set(letters)) != len(letters):
        raise BuildError(f"each option needs a letter of its own: {letters}")
    if sum(o.recommended for o in options) != 1 or not options[0].recommended:
        raise BuildError("exactly one option is recommended, and it comes first")
    if not plain(options[0].reason):
        raise BuildError("the recommended option carries its reason")
    for o in options:
        if 'data-key="' not in o.outcome:
            raise BuildError(f"option {o.letter} does not say with a number what the output becomes")


def card(o: Option) -> str:
    badge = f'<p class="badge">{WORDS["recommended"]}</p>' if o.recommended else ""
    why = ""
    if o.recommended:
        source = f"<cite>{o.source}</cite>" if o.source else WORDS["own"]
        why = f'<p class="why">{o.reason} {source}</p>'
    return (f'<article class="option{" recommended" if o.recommended else ""}" id="option-{o.letter}">'
            f'{badge}<h2>{o.letter} · {o.title}</h2><figure>{o.drawing}</figure>'
            f'<p class="outcome">{o.outcome}</p>{why}</article>')


def for_the_question(title: str, options: list[Option]) -> dict:
    return {"question": plain(title), "options": [
        {"label": f"{o.letter} · {plain(o.title)}"
                  + (f" ({WORDS['recommended']})" if o.recommended else ""),
         "description": f"{plain(o.outcome)} {WORDS['section'].format(letter=o.letter)}"}
        for o in options]}


# ---- QUESTION: rewrite this part for the decision at hand --------------------------------
# The example asks how to set one row of bars across a beam, from the tiny model the tests
# use. A real page imports the model the project's profile names, draws the kinds it
# names, in its style, and writes in the owner's language.

LANG, DIR = "en", "ltr"
WORDS = {
    "recommended": "Recommended",
    "own": "The session's own recommendation: no source settles it.",
    "section": "Section {letter} of the page.",
}


def question(model_path: pathlib.Path, v: Values) -> tuple[str, str, list[Option]]:
    """The question, the line under it, and the options, the recommended one first."""
    model = load(model_path)
    # Option C asks for a cover the model does not hold yet, so it is drawn from the model
    # patched in memory.
    deeper = patched(model_path, [("COVER_MM = 40", "COVER_MM = 50")])
    width = v.put("beam.width", 300)    # the beam the question is about, given to the model
    for o, m, bars, bar in (("A", model, 3, 20), ("B", model, 4, 16), ("C", deeper, 3, 20)):
        v.put(f"{o}.bars", bars)
        v.put(f"{o}.bar", bar)
        v.put(f"{o}.cover", m.COVER_MM)
        v.put(f"{o}.link", m.LINK_MM)
        v.put(f"{o}.gap", m.clear_gap_mm(width, bars, bar))
        v.put(f"{o}.area", m.area_mm2(bars, bar))

    def named(o: str) -> str:
        return f"{v.show(o + '.bars')} Ø{v.show(o + '.bar')}"

    def outcome(o: str) -> str:
        return (f"{v.show(o + '.area')} mm² of steel, {v.show(o + '.gap')} mm clear between "
                f"the bars, under {v.show(o + '.cover')} mm of cover.")

    options = [
        Option("A", named("A"), outcome("A"), section(v, "A"), recommended=True,
               reason="As much steel as C, with a wider gap, at the cover the model already holds."),
        Option("B", named("B"), outcome("B"), section(v, "B")),
        Option("C", f"{named('C')} under a deeper cover", outcome("C"), section(v, "C")),
    ]
    title = "Which bars go across the beam?"
    lead = (f"One row of bars across a beam {v.show('beam.width')} mm wide, drawn to scale. "
            "Every number and every drawing on this page comes from the model.")
    return title, lead, options


def section(v: Values, o: str) -> str:
    """The example's drawing: the row of bars across the beam, to scale, with the width,
    the clear gap and the cover dimensioned, and the bars marked."""
    width, cover, link, bars, bar, gap = (v.get(key) for key in (
        "beam.width", f"{o}.cover", f"{o}.link", f"{o}.bars", f"{o}.bar", f"{o}.gap"))
    k = 0.8                                     # px per mm
    x0, y0, depth = 40.0, 30.0, 150.0           # the left face, the cut, and the depth drawn
    x1, y1 = x0 + width * k, y0 + depth * k
    inset = (cover + link / 2) * k              # to the link's centre line
    r = bar / 2 * k
    cy = y1 - (cover + link + bar / 2) * k
    xs = [x0 + (cover + link + bar / 2) * k + i * (gap + bar) * k for i in range(int(bars))]

    def label(key: str) -> str:
        return v.show(key, tag="tspan")

    return "".join([
        f'<svg viewBox="0 0 {x1 + 20:.0f} {y1 + 34:.0f}" role="img" aria-label="option {o}">',
        f'<rect class="concrete" x="{x0:.1f}" y="{y0:.1f}" width="{width * k:.1f}" '
        f'height="{depth * k:.1f}"/>',
        f'<path class="link" stroke-width="{link * k:.1f}" '
        f'd="M{x0 + inset:.1f} {y0:.1f}V{y1 - inset:.1f}H{x1 - inset:.1f}V{y0:.1f}"/>',
        *(f'<circle class="bar" cx="{x:.1f}" cy="{cy:.1f}" r="{r:.1f}"/>' for x in xs),
        f'<line class="dim" x1="{x0:.1f}" y1="18" x2="{x1:.1f}" y2="18"/>',
        f'<text x="{(x0 + x1) / 2:.1f}" y="13" text-anchor="middle">{label("beam.width")}</text>',
        f'<line class="dim" x1="{xs[0] + r:.1f}" y1="{cy:.1f}" x2="{xs[1] - r:.1f}" y2="{cy:.1f}"/>',
        f'<text class="measure" x="{(xs[0] + xs[1]) / 2:.1f}" y="{cy - r - 6:.1f}" '
        f'text-anchor="middle">{label(o + ".gap")}</text>',
        f'<line class="dim" x1="{x0 - 8:.1f}" y1="{y1:.1f}" x2="{x0 - 8:.1f}" y2="{y1 - cover * k:.1f}"/>',
        f'<text x="{x0 - 12:.1f}" y="{y1 - cover * k / 2 + 4:.1f}" '
        f'text-anchor="end">{label(o + ".cover")}</text>',
        f'<text x="{(x0 + x1) / 2:.1f}" y="{y1 + 22:.1f}" text-anchor="middle">'
        f'{label(o + ".bars")}Ø{label(o + ".bar")}</text>',
        "</svg>",
    ])


# ---- writing it --------------------------------------------------------------------------

def build(model: pathlib.Path, out: pathlib.Path) -> dict:
    """Write the page, checked, and return the question that goes with it."""
    values = Values()
    title, lead, options = question(model, values)
    check_options(options)
    page = TEMPLATE.read_text(encoding="utf-8")
    for name, text in {
        "LANG": LANG, "DIR": DIR, "PAGE_TITLE": html.escape(plain(title)),
        "TITLE": title, "LEAD": lead, "OPTIONS": "".join(card(o) for o in options),
        "LAYOUT_CHECK": LAYOUT_CHECK.read_text(encoding="utf-8").strip(),
    }.items():
        if "{{" + name + "}}" not in page:
            raise BuildError(f"the template has no {{{{{name}}}}}")
        page = page.replace("{{" + name + "}}", text)
    left = sorted(set(re.findall(r"\{\{\w+\}\}", page)))
    if left:
        raise BuildError(f"the template still holds {left}")
    check(page, values)
    pathlib.Path(out).write_text(page, encoding="utf-8", newline="\n")
    return for_the_question(title, options)


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--model", type=pathlib.Path, required=True,
                        help="the model's .py file, as the project's profile names it")
    parser.add_argument("--out", type=pathlib.Path, required=True,
                        help="the page to write, beside this builder")
    args = parser.parse_args(argv)
    try:
        asked = build(args.model, args.out)
    except BuildError as error:
        print(f"no page written: {error}", file=sys.stderr)
        return 1
    print(json.dumps(asked, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
