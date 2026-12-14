// The layout check, inlined into every page by build.py and run once the page and its
// fonts have loaded. Every <text> in every <svg> is a label. A label whose box overlaps
// another label's in the same drawing, or runs past the edge of its drawing, is marked
// on the page and reported as text: in #layout-check, which shows only when there is
// something to report, and on the console. A session reads the report without a
// screenshot, through the browser's JavaScript tool: `checkLayout()` runs the pass
// again and returns it.
function checkLayout() {
  const found = [];
  document.querySelectorAll("svg text.overlap").forEach((el) => el.classList.remove("overlap"));
  const drawings = [...document.querySelectorAll("svg")];
  const mark = (...labels) => labels.forEach(({ el }) => el.classList.add("overlap"));
  drawings.forEach((svg, n) => {
    const name = svg.getAttribute("aria-label") || `drawing ${n + 1}`;
    const edge = svg.getBoundingClientRect();
    const labels = [...svg.querySelectorAll("text")]
      .map((el) => ({ el, box: el.getBoundingClientRect(), text: el.textContent.trim() }))
      .filter(({ box }) => box.width > 0 && box.height > 0);
    labels.forEach((a, i) => {
      if (a.box.left < edge.left - 0.5 || a.box.right > edge.right + 0.5 ||
          a.box.top < edge.top - 0.5 || a.box.bottom > edge.bottom + 0.5) {
        found.push(`${name}: "${a.text}" runs past the edge of the drawing`);
        mark(a);
      }
      labels.slice(i + 1).forEach((b) => {
        const across = Math.min(a.box.right, b.box.right) - Math.max(a.box.left, b.box.left);
        const down = Math.min(a.box.bottom, b.box.bottom) - Math.max(a.box.top, b.box.top);
        if (across > 1 && down > 1) {
          found.push(`${name}: "${a.text}" overlaps "${b.text}"`);
          mark(a, b);
        }
      });
    });
  });
  // A page with no drawing checked nothing, and says so rather than reading as clean.
  if (!drawings.length) found.push("no drawing on the page to check");
  const counted = `${drawings.length} drawing${drawings.length === 1 ? "" : "s"}`;
  const report = found.length
    ? `layout: ${found.length} to fix in ${counted}\n${found.join("\n")}`
    : `layout: clean, nothing overlaps in ${counted}`;
  const out = document.getElementById("layout-check");
  if (out) {
    out.textContent = report;
    out.hidden = found.length === 0;
  }
  document.documentElement.dataset.layout = found.length ? "to-fix" : "clean";
  (found.length ? console.warn : console.info)(report);
  return report;
}

window.addEventListener("load", () => {
  (document.fonts ? document.fonts.ready : Promise.resolve()).then(checkLayout);
});
