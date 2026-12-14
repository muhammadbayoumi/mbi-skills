// Runs the builder skeleton's layout check, overlap.js, under node with no browser: a stub
// page whose boxes are fixed numbers. It checks the pass itself (what it marks, what it
// reports, when it runs), not the browser's measurement of text.
//   node overlap_harness.js <path to overlap.js>    exits 0 when every case holds
// tests/test_builder.py runs it against the skeleton's own copy.
"use strict";
const fs = require("fs");
const vm = require("vm");
const source = fs.readFileSync(process.argv[2], "utf8");

const assert = (ok, why) => { if (!ok) throw new Error(why); };
const box = (left, top, width, height) =>
  ({ left, top, width, height, right: left + width, bottom: top + height });

function label(text, where) {
  const classes = new Set();
  const el = {
    textContent: text, where,
    getBoundingClientRect: () => el.where,
    classList: { add: (c) => classes.add(c), remove: (c) => classes.delete(c), contains: (c) => classes.has(c) },
  };
  return el;
}

function drawing(name, where, labels) {
  return {
    getAttribute: (attr) => (attr === "aria-label" ? name : null),
    getBoundingClientRect: () => where,
    querySelectorAll: (sel) => { assert(sel === "text", "selector " + sel); return labels; },
  };
}

function load(drawings, fonts) {
  const report = { textContent: "", hidden: true };
  const listeners = {};
  const said = [];
  const document = {
    querySelectorAll(sel) {
      if (sel === "svg") return drawings;
      if (sel === "svg text.overlap") {
        return drawings.flatMap((d) => d.querySelectorAll("text")).filter((t) => t.classList.contains("overlap"));
      }
      throw new Error("selector " + sel);
    },
    getElementById: (id) => (id === "layout-check" ? report : null),
    documentElement: { dataset: {} },
    fonts,
  };
  const context = vm.createContext({
    document,
    window: { addEventListener: (type, fn) => (listeners[type] = listeners[type] || []).push(fn) },
    console: { warn: (m) => said.push(["warn", m]), info: (m) => said.push(["info", m]) },
    Promise,
  });
  vm.runInContext(source, context);
  return { context, document, report, listeners, said };
}

const settle = () => new Promise((resolve) => setImmediate(resolve));

async function fireLoad(page) {
  assert((page.listeners.load || []).length > 0, "nothing listens for load");
  page.listeners.load.forEach((fn) => fn());
  await settle();
}

const cases = [];
const when = (name, fn) => cases.push([name, fn]);
const sheet = () => box(0, 0, 300, 200);

when("on load, a clean drawing reports clean and keeps its report hidden", async () => {
  const page = load([drawing("option A", sheet(), [label("300", box(130, 2, 30, 12)), label("70", box(60, 120, 20, 12))])]);
  await fireLoad(page);
  assert(page.document.documentElement.dataset.layout === "clean", "data-layout is " + page.document.documentElement.dataset.layout);
  assert(page.report.hidden === true, "the report shows on a clean page");
  assert(page.report.textContent === "layout: clean, nothing overlaps in 1 drawing", JSON.stringify(page.report.textContent));
  assert(page.said.some(([level]) => level === "info"), "nothing said on the console");
});

when("on load, two labels that overlap are marked and reported", async () => {
  const a = label("70", box(60, 120, 20, 12)), b = label("300", box(70, 126, 30, 12));
  const page = load([drawing("option A", sheet(), [a, b])]);
  await fireLoad(page);
  assert(a.classList.contains("overlap") && b.classList.contains("overlap"), "the two labels are not marked");
  assert(page.report.hidden === false, "the report stays hidden");
  assert(page.report.textContent.includes('option A: "70" overlaps "300"'), JSON.stringify(page.report.textContent));
  assert(page.report.textContent.startsWith("layout: 1 to fix in 1 drawing"), JSON.stringify(page.report.textContent));
  assert(page.document.documentElement.dataset.layout === "to-fix", "data-layout is " + page.document.documentElement.dataset.layout);
  assert(page.said.some(([level]) => level === "warn"), "no warning on the console");
});

when("the pass waits for the fonts, which change every label's box", async () => {
  let loaded;
  const fonts = { ready: new Promise((resolve) => { loaded = resolve; }) };
  const page = load([drawing("option A", sheet(), [label("70", box(60, 120, 20, 12))])], fonts);
  await fireLoad(page);
  assert(page.document.documentElement.dataset.layout === undefined, "the pass ran before the fonts loaded");
  loaded();
  await settle();
  assert(page.document.documentElement.dataset.layout === "clean", "the pass did not run once the fonts loaded");
});

when("a label past its drawing's edge is marked and reported", async () => {
  const out = label("40", box(-10, 150, 20, 12));
  const page = load([drawing("option B", sheet(), [out])]);
  const report = page.context.checkLayout();
  assert(out.classList.contains("overlap"), "the label is not marked");
  assert(report.includes('option B: "40" runs past the edge of the drawing'), JSON.stringify(report));
});

when("a label past the right, the top or the bottom edge is marked and reported", async () => {
  for (const [side, where] of [["right", box(290, 50, 30, 12)], ["top", box(130, -6, 30, 12)],
                               ["bottom", box(130, 195, 30, 12)]]) {
    const out = label("40", where);
    const page = load([drawing("option B", sheet(), [out])]);
    const report = page.context.checkLayout();
    assert(out.classList.contains("overlap"), `the label past the ${side} edge is not marked`);
    assert(report.includes('option B: "40" runs past the edge of the drawing'), side + ": " + JSON.stringify(report));
  }
});

when("two labels in one column, apart, read clean", async () => {
  // The skeleton's width and bars labels share a centre line, one above the beam and one below.
  const page = load([drawing("option A", sheet(), [label("300", box(130, 2, 30, 12)), label("3", box(130, 170, 30, 12))])]);
  const report = page.context.checkLayout();
  assert(report === "layout: clean, nothing overlaps in 1 drawing", JSON.stringify(report));
});

when("two labels that overlap by 3 px each way are reported", async () => {
  const a = label("70", box(60, 120, 20, 12)), b = label("300", box(77, 129, 30, 12));
  const page = load([drawing("option A", sheet(), [a, b])]);
  const report = page.context.checkLayout();
  assert(report.includes('option A: "70" overlaps "300"'), JSON.stringify(report));
});

when("each drawing is checked on its own, and the report counts them", async () => {
  // The same box in two drawings is two labels in two places, not an overlap.
  const page = load([drawing("option A", sheet(), [label("70", box(60, 120, 20, 12))]),
                     drawing("option B", sheet(), [label("45", box(60, 120, 20, 12))])]);
  const report = page.context.checkLayout();
  assert(report === "layout: clean, nothing overlaps in 2 drawings", JSON.stringify(report));
});

when("labels that only touch are not reported", async () => {
  const page = load([drawing("option C", sheet(), [label("3", box(20, 20, 20, 12)), label("20", box(40, 20, 20, 12))])]);
  const report = page.context.checkLayout();
  assert(report === "layout: clean, nothing overlaps in 1 drawing", JSON.stringify(report));
});

when("a page with no drawing says so rather than reading clean", async () => {
  const page = load([]);
  const report = page.context.checkLayout();
  assert(report.includes("no drawing on the page to check"), JSON.stringify(report));
  assert(page.document.documentElement.dataset.layout === "to-fix", "data-layout is " + page.document.documentElement.dataset.layout);
});

when("a second pass clears the marks once the labels are apart", async () => {
  const a = label("70", box(60, 120, 20, 12)), b = label("300", box(70, 126, 30, 12));
  const page = load([drawing("option A", sheet(), [a, b])]);
  page.context.checkLayout();
  b.where = box(200, 20, 30, 12);
  const report = page.context.checkLayout();
  assert(!a.classList.contains("overlap") && !b.classList.contains("overlap"), "the marks stay after the fix");
  assert(report === "layout: clean, nothing overlaps in 1 drawing", JSON.stringify(report));
  assert(page.report.hidden === true, "the report still shows after the fix");
});

(async () => {
  let failed = 0;
  for (const [name, fn] of cases) {
    try { await fn(); console.log("ok    " + name); }
    catch (error) { failed += 1; console.log("FAIL  " + name + ": " + error.message); }
  }
  console.log(failed ? `${failed} of ${cases.length} cases fail` : `all ${cases.length} cases hold`);
  process.exit(failed ? 1 : 0);
})();
