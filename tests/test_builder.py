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


def build(folder: pathlib.Path) -> tuple[subprocess.CompletedProcess, pathlib.Path]:
    out = folder / "index.html"
    run = subprocess.run(
        [sys.executable, "-I", str(folder / "build.py"), "--model", str(SAMPLE), "--out", str(out)],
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


def type_into_the_template(folder: pathlib.Path, typed: str) -> None:
    template = folder / "page.html"
    text = template.read_text(encoding="utf-8")
    assert text.count("</main>") == 1
    template.write_text(text.replace("</main>", typed + "\n</main>"), encoding="utf-8", newline="\n")


def test_the_skeleton_builds_from_a_tiny_sample_model(page: pathlib.Path):
    before = SAMPLE.read_bytes()
    run, out = build(page)
    assert run.returncode == 0, run.stderr
    html = out.read_text(encoding="utf-8")
    model, deeper = sample(), sample(cover=50)
    for o, m, bars, bar in (("A", model, 3, 20), ("B", model, 4, 16), ("C", deeper, 3, 20)):
        gap, area = m.clear_gap_mm(300, bars, bar), m.area_mm2(bars, bar)
        assert shown(html, f"{o}.gap") == [f"{gap:,.0f}"] * 2, f"option {o}: drawing and text"
        assert shown(html, f"{o}.area") == [f"{area:,.0f}"], f"option {o}"
    # The recommended option comes first, on the page and in the question for the tool.
    assert html.index('id="option-A"') < html.index('id="option-B"') < html.index('id="option-C"')
    asked = json.loads(run.stdout)
    labels = [option["label"] for option in asked["options"]]
    assert [label[0] for label in labels] == ["A", "B", "C"], labels
    assert labels[0].endswith("(Recommended)") and not any("Recommended" in x for x in labels[1:])
    assert all(f"Section {o} of the page." in option["description"]
               for o, option in zip("ABC", asked["options"]))
    # Option C was drawn from the model patched in memory; the model's file is as it was.
    assert SAMPLE.read_bytes() == before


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
