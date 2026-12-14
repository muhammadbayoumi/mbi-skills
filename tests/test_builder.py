"""The builder skeleton a skill ships for its drawn pages: it builds a page from a model,
it refuses a number the model did not give, and the page it writes carries the layout
check.

The builder is found by its shape, `skills/*/builder/build.py`, not by its skill's name,
so a rename of the skill is a `git mv` these tests follow. Each test builds a copy of the
skeleton in a temporary folder, the way every page starts, and writes nothing here.
"""
from __future__ import annotations

import importlib.util
import json
import pathlib
import re
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
BUILDERS = sorted((ROOT / "skills").glob("*/builder/build.py"))
SAMPLE = pathlib.Path(__file__).resolve().parent / "sample_model.py"
HARNESS = pathlib.Path(__file__).resolve().parent / "overlap_harness.js"


@pytest.fixture
def page(tmp_path: pathlib.Path) -> pathlib.Path:
    """A copy of the skeleton. A glob that found nothing would leave nothing to test, so
    it is an error here, not a skip."""
    assert len(BUILDERS) == 1, (
        f"found {[str(p.relative_to(ROOT)) for p in BUILDERS]}; these tests build the one "
        f"builder skeleton under skills/*/builder/")
    folder = tmp_path / "page"
    shutil.copytree(BUILDERS[0].parent, folder, ignore=shutil.ignore_patterns("__pycache__"))
    return folder


@pytest.fixture
def builder(page: pathlib.Path, tmp_path: pathlib.Path, monkeypatch):
    """The copied builder, imported here, so that its checks can be called one at a time.
    What it and the models it loads add to sys.path and sys.modules is taken away after."""
    monkeypatch.setattr(sys, "path", list(sys.path))
    before = set(sys.modules)
    spec = importlib.util.spec_from_file_location("builder_under_test", page / "build.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module            # its dataclass looks its module up there
    spec.loader.exec_module(module)
    yield module
    here = tmp_path.resolve()
    for name in set(sys.modules) - before:
        file = getattr(sys.modules[name], "__file__", None)
        if name == spec.name or (file and pathlib.Path(file).resolve().is_relative_to(here)):
            del sys.modules[name]


def build(folder: pathlib.Path, model: pathlib.Path = SAMPLE,
          out: pathlib.Path | None = None) -> tuple[subprocess.CompletedProcess, pathlib.Path]:
    out = folder / "index.html" if out is None else out
    run = subprocess.run(
        [sys.executable, "-I", str(folder / "build.py"), "--model", str(model), "--out", str(out)],
        capture_output=True, text=True, encoding="utf-8")
    return run, out


def sample(cover: float | None = None):
    """The sample model, imported here on its own: the numbers these tests expect come from
    the model, not from the builder under test."""
    spec = importlib.util.spec_from_file_location("sample_model_for_the_tests", SAMPLE)
    model = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(model)
    if cover is not None:
        model.COVER_MM = cover
    return model


def shown(html: str, key: str) -> list[str]:
    """The text of every element on the page that names `key`."""
    return re.findall(rf'data-key="{re.escape(key)}">([^<]*)<', html)


def rewrite(file: pathlib.Path, old: str, new: str) -> None:
    """Replace `old`, which must stand in `file` exactly once: a rewrite that found nothing
    would leave the test checking the skeleton as it was."""
    text = file.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{old!r} stands {text.count(old)} times in {file.name}"
    file.write_text(text.replace(old, new), encoding="utf-8", newline="\n")


def type_into_the_template(folder: pathlib.Path, typed: str) -> None:
    rewrite(folder / "page.html", "</main>", typed + "\n</main>")


def a_model(folder: pathlib.Path, files: dict[str, str]) -> pathlib.Path:
    """A model of one or more files, in a folder of its own; the first file is the model."""
    for name, text in files.items():
        (folder / name).parent.mkdir(parents=True, exist_ok=True)
        (folder / name).write_text(text, encoding="utf-8", newline="\n")
    return folder / next(iter(files))


# ---- the page ----------------------------------------------------------------------------

def test_the_skeleton_builds_from_a_tiny_sample_model(page: pathlib.Path):
    before = SAMPLE.read_bytes()
    run, out = build(page)
    assert run.returncode == 0, run.stderr
    html = out.read_text(encoding="utf-8")
    model, deeper = sample(), sample(cover=50)
    asked = json.loads(run.stdout)
    for (o, m, bars, bar), option in zip(
            (("A", model, 3, 20), ("B", model, 4, 16), ("C", deeper, 3, 20)), asked["options"]):
        gap, area = m.clear_gap_mm(300, bars, bar), m.area_mm2(bars, bar)
        assert shown(html, f"{o}.gap") == [f"{gap:,.0f}"] * 2, f"option {o}: drawing and text"
        assert shown(html, f"{o}.area") == [f"{area:,.0f}"], f"option {o}"
        assert shown(html, f"{o}.cover") == [f"{m.COVER_MM:,.0f}"] * 2, f"option {o}"
        # The question for the tool carries the same numbers as the option's card.
        assert (f"{area:,.0f} mm² of steel, {gap:,.0f} mm clear between the bars, under "
                f"{m.COVER_MM:,.0f} mm of cover.") in option["description"], option
        assert option["description"].endswith(f"Section {o} of the page."), option
    # The recommended option comes first, on the page and in the question for the tool,
    # and it alone carries the mark, its reason and what the reason rests on.
    assert re.findall(r'<article class="option( recommended)?" id="option-(\w)"', html) == [
        (" recommended", "A"), ("", "B"), ("", "C")]
    assert html.count('class="badge"') == 1 and html.count('class="why"') == 1
    assert ('<p class="why">As much steel as C, with a wider gap, at the cover the model '
            "already holds. The session's own recommendation: no source settles it.</p>") in html
    labels = [option["label"] for option in asked["options"]]
    assert labels == ["A · 3 Ø20 (Recommended)", "B · 4 Ø16", "C · 3 Ø20 under a deeper cover"]
    reason, own = "As much steel as C, with a wider gap", "The session's own recommendation"
    descriptions = [option["description"] for option in asked["options"]]
    assert reason in descriptions[0] and own in descriptions[0], descriptions[0]
    assert not any(reason in d or own in d for d in descriptions[1:]), descriptions
    # Option C was drawn from the model patched in memory; the model's file is as it was.
    assert SAMPLE.read_bytes() == before


def test_a_cited_source_stands_where_the_session_s_own_mark_would(page: pathlib.Path):
    rewrite(page / "build.py", 'option("A", recommended=True,',
            'option("A", recommended=True, source="EN 1992-1-1, 8.2",')
    run, out = build(page)
    assert run.returncode == 0, run.stderr
    html = out.read_text(encoding="utf-8")
    first = json.loads(run.stdout)["options"][0]["description"]
    assert "at the cover the model already holds. <cite>EN 1992-1-1, 8.2</cite></p>" in html
    assert "at the cover the model already holds. EN 1992-1-1, 8.2 Section A" in first, first
    own = "The session's own recommendation"
    assert own not in html and own not in first


def test_a_number_that_does_not_match_the_model_fails_the_build(page: pathlib.Path):
    """The model gives option A a clear gap of 70 mm, and the page says 75."""
    type_into_the_template(page, '<p>A clear gap of <span data-key="A.gap">75</span> mm.</p>')
    run, out = build(page)
    assert run.returncode == 1, run.stdout
    assert "'75' stands for A.gap, and the model gives 70.0" in run.stderr
    assert not out.exists()


def test_a_number_typed_into_the_page_fails_the_build_even_when_it_is_right(page: pathlib.Path):
    """70 mm is what the model gives today; typed in, nothing keeps it so tomorrow."""
    type_into_the_template(page, "<p>A clear gap of 70 mm.</p>")
    run, out = build(page)
    assert run.returncode == 1, run.stdout
    assert "'70' stands on the page with nothing tying it to the model" in run.stderr
    assert not out.exists()


def test_a_number_typed_into_an_option_s_card_fails_the_build(page: pathlib.Path):
    rewrite(page / "build.py", 'option("B"),', 'option("B", ", 12 bars in all"),')
    run, out = build(page)
    assert run.returncode == 1, run.stdout
    assert "'12' stands on the page with nothing tying it to the model" in run.stderr
    assert not out.exists()


def test_an_option_built_from_another_option_s_numbers_fails_the_build(page: pathlib.Path):
    """C's card drawn with A's outcome would show A's numbers under C's name."""
    rewrite(page / "build.py", "return Option(o, named(o) + more, outcome(o), section(v, o), **kw)",
            'return Option(o, named(o) + more, outcome("A" if o == "C" else o), section(v, o), **kw)')
    run, out = build(page)
    assert run.returncode == 1, run.stdout
    assert "option C shows A.area, which is option A's" in run.stderr
    assert not out.exists()


@pytest.mark.parametrize("fails, why", [
    ("in the check", "'70' stands on the page with nothing tying it to the model"),
    # Once the owner has chosen C, the model holds 50 mm and C's patch matches nothing.
    ("at the patch", "the patch 'COVER_MM = 40' matches 0 whole lines in the model, not one"),
])
def test_a_rebuild_that_fails_leaves_no_page(page: pathlib.Path, tmp_path: pathlib.Path,
                                             fails, why):
    """The layout pass and the publish read the page at --out; an old page left there
    would go out as if it were the new one."""
    model = tmp_path / "beam_model.py"
    shutil.copyfile(SAMPLE, model)
    run, out = build(page, model=model)
    assert run.returncode == 0 and out.exists(), run.stderr
    if fails == "in the check":
        type_into_the_template(page, "<p>A clear gap of 70 mm.</p>")
    else:
        rewrite(model, "COVER_MM = 40", "COVER_MM = 50")
    run, out = build(page, model=model)
    assert run.returncode == 1, run.stdout
    assert why in run.stderr
    assert not out.exists()


@pytest.mark.parametrize("target, why", [
    ("the model", "is not an .html page"),
    ("overlap.js", "is not an .html page"),
    ("build.py", "is not an .html page"),
    ("page.html", "is the model or one of the builder's own files"),
    ("sub/../page.html", "is the model or one of the builder's own files"),
])
def test_the_page_is_never_written_over_the_model_or_the_builder(page: pathlib.Path,
                                                                tmp_path: pathlib.Path,
                                                                target, why):
    model = tmp_path / "beam_model.py"
    shutil.copyfile(SAMPLE, model)
    (page / "sub").mkdir()
    out = model if target == "the model" else page / target
    before = out.read_bytes()
    run, _ = build(page, model=model, out=out)
    assert run.returncode == 1, run.stdout
    assert f"no page written: --out {out} {why}" in run.stderr
    assert out.read_bytes() == before


def test_a_model_and_a_page_given_the_wrong_way_round_leave_the_model_in_place(
        page: pathlib.Path, tmp_path: pathlib.Path):
    model = tmp_path / "beam_model.py"
    shutil.copyfile(SAMPLE, model)
    run, old_page = build(page, model=model)
    assert run.returncode == 0, run.stderr
    before = model.read_bytes()
    run, _ = build(page, model=old_page, out=model)
    assert run.returncode == 1, run.stdout
    assert "is not an .html page" in run.stderr
    assert model.read_bytes() == before


def test_a_warning_the_model_gives_reaches_the_page(page: pathlib.Path, tmp_path: pathlib.Path):
    """B and C come under the gap the model warns about; A does not. The warning stands on
    the page once, in the model's words; a library's note about its own code does not."""
    text = SAMPLE.read_text(encoding="utf-8")
    text = text.replace("import math\n", "import math\nimport warnings\n\nwarnings.warn("
                        "\"this model's names will change\", DeprecationWarning)\n", 1)
    old = "    return (inside - bars * bar_mm) / (bars - 1)\n"
    assert text.count(old) == 1
    text = text.replace(old, "    gap = (inside - bars * bar_mm) / (bars - 1)\n"
                             "    if gap < 65:\n"
                             "        warnings.warn(\"a clear gap is under 65 mm\")\n"
                             "    return gap\n")
    model = a_model(tmp_path / "warns", {"beam_model.py": text})
    run, out = build(page, model=model)
    assert run.returncode == 0, run.stderr
    html = out.read_text(encoding="utf-8")
    assert re.findall(r'<p class="warning" data-warning>([^<]*)</p>', html) == [
        "a clear gap is under 65 mm"]
    assert "names will change" not in html


def test_a_warning_the_model_gives_as_it_loads_reaches_the_page(page: pathlib.Path,
                                                                tmp_path: pathlib.Path):
    """C's patch sets the cover to 50 mm, and the model warns about it as it loads, before
    anything is measured. Only C's process hears it, and the page shows it."""
    text = SAMPLE.read_text(encoding="utf-8") + (
        "\nimport warnings\n\nif COVER_MM > 45:\n    warnings.warn(\"a cover over 45 mm\")\n")
    run, out = build(page, model=a_model(tmp_path / "warns", {"beam_model.py": text}))
    assert run.returncode == 0, run.stderr
    html = out.read_text(encoding="utf-8")
    assert re.findall(r'<p class="warning" data-warning>([^<]*)</p>', html) == [
        "a cover over 45 mm"]


def test_the_page_contains_the_overlap_check(page: pathlib.Path):
    run, out = build(page)
    assert run.returncode == 0, run.stderr
    html = out.read_text(encoding="utf-8")
    layout_check = (page / "overlap.js").read_text(encoding="utf-8").strip()
    assert "function checkLayout()" in layout_check
    assert 'window.addEventListener("load"' in layout_check
    scripts = re.findall(r"<script>(.*?)</script>", html, re.S)
    assert any(layout_check in script for script in scripts), (
        "the page does not carry overlap.js, as it stands, in a script of its own")
    assert '<p id="layout-check" role="status" hidden></p>' in html
    # Self-contained: the page fetches nothing, so the check runs wherever it is opened.
    assert not re.search(r'\b(?:src|href)="(?:https?:)?//', html)


def test_the_layout_check_marks_and_reports_what_overlaps(page: pathlib.Path):
    """The page's own copy of overlap.js, run under node against a stub page whose boxes
    are fixed numbers: what it marks, what it reports, and that it runs once the page and
    its fonts have loaded. The harness checks the pass, not a browser's text measurement."""
    node = shutil.which("node")
    assert node, "node runs the layout check here, as it does in CI; install node"
    run = subprocess.run([node, str(HARNESS), str(page / "overlap.js")],
                         capture_output=True, text=True, encoding="utf-8")
    assert run.returncode == 0, run.stdout + run.stderr
    assert re.search(r"^all \d+ cases hold$", run.stdout, re.M), run.stdout


# ---- the model, one process an option ---------------------------------------------------

AREA = "def area_mm2(bars, bar_mm):\n    return bars * math.pi * bar_mm ** 2 / 4\n"
GAP = ("def clear_gap_mm(width_mm, bars, bar_mm):\n"
       "    inside = width_mm - 2 * ({cover} + {link})\n"
       "    return (inside - bars * bar_mm) / (bars - 1)\n")
MODEL_SHAPES = {
    # A helper beside the model reads the model's constants back from it.
    "a helper reads the model back": {
        "beam_model.py": "import math\nCOVER_MM = 40\nLINK_MM = 10\nfrom beam_geometry import clear_gap_mm\n" + AREA,
        "beam_geometry.py": "import beam_model as m\n\n" + GAP.format(cover="m.COVER_MM", link="m.LINK_MM"),
    },
    # The same helper imports the model only when it is called.
    "a helper imports the model when it is called": {
        "beam_model.py": "import math\nCOVER_MM = 40\nLINK_MM = 10\nfrom beam_geometry import clear_gap_mm\n" + AREA,
        "beam_geometry.py": GAP.format(cover="m.COVER_MM", link="m.LINK_MM").replace(
            ":\n", ":\n    import beam_model as m\n", 1),
    },
    # The helper is a package of its own.
    "the helper is a package": {
        "beam_model.py": "import math\nCOVER_MM = 40\nLINK_MM = 10\nfrom beam_geometry import clear_gap_mm\n" + AREA,
        "beam_geometry/__init__.py": "import beam_model as m\n\n" + GAP.format(cover="m.COVER_MM", link="m.LINK_MM"),
    },
    # The helpers sit in a folder with no __init__.py, a namespace package.
    "the helpers are a namespace package": {
        "beam_model.py": ("import math\nimport beam_helpers.geometry\nCOVER_MM = 40\nLINK_MM = 10\n\n"
                          "def clear_gap_mm(width_mm, bars, bar_mm):\n"
                          "    return beam_helpers.geometry.clear_gap_mm(width_mm, bars, bar_mm)\n\n" + AREA),
        "beam_helpers/geometry.py": "import beam_model as m\n\n" + GAP.format(cover="m.COVER_MM", link="m.LINK_MM"),
    },
    # The model sets a module it shares with its helpers.
    "the model sets a shared module": {
        "beam_model.py": ("import math\nimport beam_rules\nCOVER_MM = 40\nbeam_rules.COVER_MM = COVER_MM\n"
                          "LINK_MM = beam_rules.LINK_MM\nclear_gap_mm = beam_rules.clear_gap_mm\n" + AREA),
        "beam_rules.py": "COVER_MM = 35\nLINK_MM = 10\n\n" + GAP.format(cover="COVER_MM", link="LINK_MM"),
    },
    # The model sets rules that sit one folder up, on a path it adds itself.
    "the model sets rules one folder up": {
        "app/beam_model.py": ("import math\nimport pathlib\nimport sys\n"
                              "sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))\n"
                              "import beam_rules\nCOVER_MM = 40\nbeam_rules.COVER_MM = COVER_MM\n"
                              "LINK_MM = beam_rules.LINK_MM\nclear_gap_mm = beam_rules.clear_gap_mm\n" + AREA),
        "beam_rules.py": "COVER_MM = 35\nLINK_MM = 10\n\n" + GAP.format(cover="COVER_MM", link="LINK_MM"),
    },
}


@pytest.mark.parametrize("shape", MODEL_SHAPES)
def test_a_patched_option_is_computed_apart_from_today_s_model(page: pathlib.Path,
                                                              tmp_path: pathlib.Path, shape):
    """Option C patches the cover to 50 mm. Its gap is the model's at 50 mm, and A's and
    B's stay the model's at 40 mm, whatever the shape of the model."""
    model = a_model(tmp_path / "model", MODEL_SHAPES[shape])
    run, out = build(page, model=model)
    assert run.returncode == 0, run.stderr
    html = out.read_text(encoding="utf-8")
    for o, m, bars, bar in (("A", sample(), 3, 20), ("B", sample(), 4, 16), ("C", sample(cover=50), 3, 20)):
        assert shown(html, f"{o}.cover") == [f"{m.COVER_MM:,.0f}"] * 2, f"option {o}"
        assert shown(html, f"{o}.gap") == [f"{m.clear_gap_mm(300, bars, bar):,.0f}"] * 2, f"option {o}"


@pytest.mark.parametrize("model_text, count", [
    ("COVER_MM = 45\n", 0),
    ("MIN_COVER_MM = 40\nCOVER_MM = 45\n", 0),              # only inside another name
    ("COVER_MM = 400\n", 0),                                 # only at the start of a line
    ("if True:\n    COVER_MM = 40\nelse:\n    COVER_MM = 40\n", 2),
])
def test_a_patch_must_match_one_whole_line(builder, tmp_path: pathlib.Path, model_text, count):
    model = a_model(tmp_path / "model", {"beam_model.py": model_text})
    with pytest.raises(builder.BuildError) as refused:
        builder.load(model, [("COVER_MM = 40", "COVER_MM = 50")])
    assert f"the patch 'COVER_MM = 40' matches {count} whole lines in the model, not one" in str(refused.value)


def test_a_patch_changes_its_own_line_and_no_other_name(builder, tmp_path: pathlib.Path):
    model = a_model(tmp_path / "model", {
        "beam_model.py": "MIN_COVER_MM = 40\nif True:\n    COVER_MM = 40   \nLINK_MM = 10\n"})
    before = model.read_bytes()
    variant = builder.load(model, [("COVER_MM = 40", "COVER_MM = 50")])
    assert (variant.COVER_MM, variant.MIN_COVER_MM, variant.LINK_MM) == (50, 40, 10)
    assert model.read_bytes() == before


def test_a_patch_that_matches_nothing_fails_the_build(page: pathlib.Path):
    """The refusal comes from the option's own process, and reaches the session."""
    rewrite(page / "build.py", 'deeper = [("COVER_MM = 40", "COVER_MM = 50")]',
            'deeper = [("COVER_MM = 45", "COVER_MM = 50")]')
    run, out = build(page)
    assert run.returncode == 1, run.stdout
    assert "no page written: measure(300.0, 3, 20) on the model as patched failed" in run.stderr
    assert "the patch 'COVER_MM = 45' matches 0 whole lines in the model, not one" in run.stderr
    assert not out.exists()


def test_a_model_that_fails_for_one_option_fails_the_build(page: pathlib.Path,
                                                           tmp_path: pathlib.Path):
    text = SAMPLE.read_text(encoding="utf-8")
    old = "    inside = width_mm - 2 * (COVER_MM + LINK_MM)\n"
    assert text.count(old) == 1
    text = text.replace(old, old + "    if bars == 4:\n        raise ValueError(\"four bars do not fit\")\n")
    run, out = build(page, model=a_model(tmp_path / "fails", {"beam_model.py": text}))
    assert run.returncode == 1, run.stdout
    assert "no page written: measure(300.0, 4, 16) on the model failed" in run.stderr
    assert "ValueError: four bars do not fit" in run.stderr
    assert not out.exists()


@pytest.mark.parametrize("prints", [
    "print('loading the beam model')\n",
    "import os\nos.write(1, b'loading the beam model\\n')\n",     # as a library in C does
])
def test_what_the_model_prints_stays_out_of_the_question(page: pathlib.Path,
                                                         tmp_path: pathlib.Path, prints):
    """A model that prints must not spoil an option's numbers, nor the question the build
    prints; what it printed is not lost either."""
    text = prints + SAMPLE.read_text(encoding="utf-8")
    run, out = build(page, model=a_model(tmp_path / "prints", {"beam_model.py": text}))
    assert run.returncode == 0, run.stderr
    assert "loading the beam model" not in run.stdout
    assert "loading the beam model" in run.stderr
    assert [o["label"][0] for o in json.loads(run.stdout)["options"]] == ["A", "B", "C"]


def test_a_model_that_ends_its_process_early_fails_the_build(page: pathlib.Path,
                                                             tmp_path: pathlib.Path):
    text = "import sys\nsys.exit(0)\n" + SAMPLE.read_text(encoding="utf-8")
    run, out = build(page, model=a_model(tmp_path / "exits", {"beam_model.py": text}))
    assert run.returncode == 1, run.stdout
    assert "no page written: measure(300.0, 3, 20) on the model ended without its numbers" in run.stderr
    assert not out.exists()


def test_a_measure_that_returns_no_names_fails_the_build(page: pathlib.Path):
    rewrite(page / "build.py", 'return {"cover": m.COVER_MM, "link": m.LINK_MM,',
            'return ("cover", m.COVER_MM), {"link": m.LINK_MM,')
    run, out = build(page)
    assert run.returncode == 1, run.stdout
    assert "not a dict of names and numbers" in run.stderr
    assert not out.exists()


def test_a_measure_its_process_cannot_find_is_refused(builder):
    """The option's process finds `measure` by its name at the top of build.py; a function
    made inside `question` would not be there."""
    with pytest.raises(builder.BuildError) as refused:
        builder.computed(SAMPLE, [], lambda m: {"cover": m.COVER_MM})
    assert "is not defined at the top of build.py" in str(refused.value)


# ---- the options -------------------------------------------------------------------------

def three(builder) -> list:
    """Three options that pass, A recommended."""
    return [
        builder.Option("A", '<span data-key="A.bars">3</span> bars', '<span data-key="A.gap">70</span> mm',
                       '<svg><text><tspan data-key="beam.width">300</tspan></text></svg>',
                       recommended=True, reason="The widest gap."),
        builder.Option("B", '<span data-key="B.bars">4</span> bars', '<span data-key="B.gap">45</span> mm', "<svg/>"),
        builder.Option("C", "a deeper cover", '<span data-key="C.gap">50</span> mm', "<svg/>"),
    ]


REFUSED = {
    "two options share a letter": (
        lambda o: setattr(o[2], "letter", "B"), "each option needs a letter of its own"),
    "there is no option": (lambda o: o.clear(), "each option needs a letter of its own"),
    "the recommended option is not first": (
        lambda o: o.reverse(), "exactly one option is recommended, and it comes first"),
    "two are recommended": (
        lambda o: setattr(o[1], "recommended", True), "exactly one option is recommended"),
    "none is recommended": (
        lambda o: setattr(o[0], "recommended", False), "exactly one option is recommended"),
    "the recommendation has no reason": (
        lambda o: setattr(o[0], "reason", "<b> </b>"), "the recommended option carries its reason"),
    "an outcome with no number from the model": (
        lambda o: setattr(o[1], "outcome", "45 mm"),
        "option B does not say with a number of its own"),
    "an outcome keyed another way": (
        lambda o: setattr(o[1], "outcome", '<span data-key="B_gap">45</span> mm'),
        "option B does not say with a number of its own, a key named B.<name>"),
    "another option's number in a title": (
        lambda o: setattr(o[2], "title", '<span data-key="A.bars">3</span> bars'),
        "option C shows A.bars, which is option A's"),
    "another option's number in an outcome": (
        lambda o: setattr(o[2], "outcome", '<span data-key="A.gap">70</span> mm'),
        "option C shows A.gap, which is option A's"),
    "another option's number in a drawing": (
        lambda o: setattr(o[1], "drawing", '<svg><text><tspan data-key="C.gap">50</tspan></text></svg>'),
        "option B shows C.gap, which is option C's"),
    "another option's number in the reason": (
        lambda o: setattr(o[0], "reason", 'As much steel as <span data-key="C.area">942</span>.'),
        "option A shows C.area, which is option C's"),
}


def test_options_that_keep_the_rules_pass(builder):
    builder.check_options(three(builder))


@pytest.mark.parametrize("case", REFUSED)
def test_options_that_break_a_rule_are_refused(builder, case):
    options = three(builder)
    change, why = REFUSED[case]
    change(options)
    with pytest.raises(builder.BuildError) as refused:
        builder.check_options(options)
    assert why in str(refused.value)


# ---- the check ---------------------------------------------------------------------------

def given(builder, **values) -> object:
    """`Values` holding each value under its key, with `__` written for the dot."""
    v = builder.Values()
    for key, value in values.items():
        v.put(key.replace("__", "."), value)
    return v


def refused_by_the_check(builder, page_text: str, v, heard=()) -> str:
    with pytest.raises(builder.BuildError) as refused:
        builder.check(page_text, v, heard)
    return str(refused.value)


def test_a_typed_number_in_a_card_or_its_drawing_fails_the_check(builder):
    card = ('<article><h2><span data-key="A.bars">3</span> Ø20</h2>'
            '<svg><text><tspan data-key="A.gap">70</tspan></text><text>25</text></svg>'
            '<p class="outcome"><span data-key="A.gap">70</span> mm clear, 942 mm² of steel</p></article>')
    said = refused_by_the_check(builder, card, given(builder, A__bars=3, A__gap=70))
    for typed in ("'20'", "'25'", "'942'"):
        assert f"{typed} stands on the page with nothing tying it to the model" in said
    assert "'70'" not in said and "'3'" not in said


@pytest.mark.parametrize("text, value, holds", [
    ("942", 942.477, True), ("942.5", 942.477, True), ("942.4", 942.477, False),
    ("943", 942.477, False), ("70", 70.4, True), ("70", 70.6, False),
    ("1,234", 1234, True), ("1,235", 1234, False), ("−5", -5, True), ("5", -5, False),
])
def test_a_number_is_checked_at_the_digits_it_shows(builder, text, value, holds):
    page_text = f'<p><span data-key="A.area">{text}</span> mm²</p>'
    v = given(builder, A__area=value)
    if holds:
        assert builder.check(page_text, v) == 1
    else:
        assert f"{text!r} stands for A.area" in refused_by_the_check(builder, page_text, v)


def test_a_key_the_model_never_gave_fails_the_check(builder):
    said = refused_by_the_check(builder, '<span data-key="D.gap">5</span>', given(builder, A__gap=70))
    assert "'5' names D.gap, which the model never gave" in said


def test_a_page_with_no_number_fails_the_check(builder):
    said = refused_by_the_check(builder, "<p>Which bars go across the beam?</p>", given(builder))
    assert "the page shows no number, so nothing was checked" in said


def test_a_source_a_name_and_a_date_are_not_read_as_numbers(builder):
    page_text = ('<p><span data-key="A.gap">70</span> mm, as <cite>EN 1992-1-1, 8.2</cite> asks, '
                 'from <code>COVER_MM = 40</code> on <time>2026-12-14</time>.</p>')
    assert builder.check(page_text, given(builder, A__gap=70)) == 1


def test_every_warning_the_model_gave_stands_on_the_page_and_no_other(builder):
    v = given(builder, A__gap=70)
    number = '<span data-key="A.gap">70</span>'
    warned = '<p data-warning>a clear gap is under 65 mm</p>'
    # Its words are the model's, so the numbers in them are not read.
    assert builder.check(number + warned, v, ["a clear gap is under 65 mm"]) == 1
    assert ("the model warned, and the page does not say so: 'a clear gap is under 65 mm'"
            in refused_by_the_check(builder, number, v, ["a clear gap is under 65 mm"]))
    assert ("the page shows a warning the model never gave: 'a clear gap is under 65 mm'"
            in refused_by_the_check(builder, number + warned, v))
