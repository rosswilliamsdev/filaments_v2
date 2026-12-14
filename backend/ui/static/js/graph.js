// The tag graph, on /graph (step 20) and in the home page's empty pane (step 21): while a
// tag is hovered or keyboard-focused, keep it, its edges and the tags it shares notes
// with at full strength and fade the rest. No framework; listeners sit on the document,
// so the graph can be swapped in by HTMX without rebinding. The page works fully without
// this script.
(() => {
  const nodeOf = (target) => target instanceof Element && target.closest(".graph-node");

  function clear(svg) {
    svg.removeAttribute("data-highlighting");
    for (const el of svg.querySelectorAll("[data-lit]")) el.removeAttribute("data-lit");
  }

  function highlight(node) {
    const svg = node.closest("[data-graph]");
    if (!svg) return;
    clear(svg);
    const name = node.dataset.tag;
    const lit = new Set([name, ...(node.dataset.neighbours || "").split(" ").filter(Boolean)]);
    for (const other of svg.querySelectorAll(".graph-node")) {
      if (lit.has(other.dataset.tag)) other.setAttribute("data-lit", "");
    }
    for (const edge of svg.querySelectorAll(".graph-edge")) {
      if (edge.dataset.a === name || edge.dataset.b === name) edge.setAttribute("data-lit", "");
    }
    svg.setAttribute("data-highlighting", "");
  }

  function leave(event) {
    const from = nodeOf(event.target);
    if (!from || from.contains(event.relatedTarget)) return;
    const svg = from.closest("[data-graph]");
    if (svg) clear(svg);
  }

  document.addEventListener("pointerover", (event) => {
    const node = nodeOf(event.target);
    if (node) highlight(node);
  });
  document.addEventListener("focusin", (event) => {
    const node = nodeOf(event.target);
    if (node) highlight(node);
  });
  document.addEventListener("pointerout", leave);
  document.addEventListener("focusout", leave);
})();
