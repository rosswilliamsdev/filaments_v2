// The tag graph, on /graph (step 20) and in the home page's empty pane (step 21).
//
// 1. Neighbour highlighting: while a tag is hovered or keyboard-focused, keep it, its
//    edges and the tags it shares notes with at full strength and fade the rest.
// 2. The entrance animation (step 22): each time a graph appears, its dots flicker and
//    scale in theme by theme, then its edges draw between them. Any click, wheel or key
//    press finishes it. Reduced motion gets a 300ms fade of the whole graph instead.
// 3. The idle drift (step 23): after the entrance, every dot floats very slightly on its
//    own slow loop, edges following; labels stay still. None under reduced motion.
//
// No framework; listeners sit on the document, so the graph can be swapped in by HTMX
// without rebinding. Loaded without `defer`: it marks <html> before the first paint so CSS
// hides a graph until its animations hold their start state. The page works fully without
// this script (nothing is hidden unless it runs).
(() => {
  // --- Neighbour highlighting --------------------------------------------------------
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

  // --- Entrance animation ------------------------------------------------------------
  // The user's parameters (openspec/specs/tag-graph: "The graph draws itself in").
  const DOTS = { spreadMs: 1500, durationMs: 1090, jitter: 0.7 };
  const LINES = { startAfterDotsMs: -1400, spreadMs: 1650, durationMs: 1930 };
  const BACK_OUT = "cubic-bezier(0.34, 1.7, 0.64, 1)"; // easeOutBack, overshoot ~1.7
  const OUT_CUBIC = "cubic-bezier(0.33, 1, 0.68, 1)";
  const RIPPLE_MS = 900;
  const LABEL_FADE_MS = 400;
  const REDUCED_FADE_MS = 300;
  const SVG_NS = "http://www.w3.org/2000/svg";

  if (typeof Element.prototype.animate !== "function") return; // no WAAPI: drawn at once

  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  const running = new Set(); // every animation still playing, for skip

  const slotOf = (el) => {
    const match = el.getAttribute("class").match(/\bslot-(\d+)\b/);
    return match ? Number(match[1]) : null;
  };

  // Dots in entrance order: one group per theme (slot order), then unthemed, then loose;
  // document (server) order within a group.
  function dotGroups(svg) {
    const themes = new Map();
    const unthemed = [];
    const loose = [];
    for (const node of svg.querySelectorAll(".graph-node")) {
      const slot = slotOf(node);
      if (node.classList.contains("graph-loose")) loose.push(node);
      else if (slot === null) unthemed.push(node);
      else themes.set(slot, [...(themes.get(slot) || []), node]);
    }
    const ordered = [...themes.keys()].sort((a, b) => a - b).map((slot) => themes.get(slot));
    return [...ordered, unthemed, loose].filter((group) => group.length);
  }

  // When each dot starts, in ms from the start of the animation.
  // `groups` is dotGroups(svg): arrays of node <g>s in entrance order.
  // Returns a Map from node to its start time. The dots' starts span DOTS.spreadMs.
  function dotStarts(groups) {
    const nodes = groups.flat();
    const gap = nodes.length > 1 ? DOTS.spreadMs / (nodes.length - 1) : 0;
    const starts = new Map();
    nodes.forEach((node, i) => {
      // Jitter relative to the gap: each dot moves at most ±jitter/2 of a gap (±0.35), so
      // neighbours never swap and themes still arrive one after another, but the rhythm
      // isn't mechanical. A new pattern each time the graph appears.
      const jitter = (Math.random() - 0.5) * DOTS.jitter * gap;
      starts.set(node, Math.max(0, i * gap + jitter));
    });
    return starts;
  }

  function track(animation, svg) {
    running.add(animation);
    const done = () => running.delete(animation);
    animation.graph = svg;
    animation.addEventListener("finish", done);
    animation.addEventListener("cancel", done);
    return animation;
  }

  function animateDot(svg, node, start) {
    const circle = node.querySelector("circle");
    const label = node.querySelector("text");
    const timing = { delay: start, duration: DOTS.durationMs, fill: "backwards" };
    track(circle.animate([{ transform: "scale(0)" }, { transform: "scale(1)" }], { ...timing, easing: BACK_OUT }), svg);
    // Flicker: blink while it grows, then hold.
    track(
      circle.animate(
        [
          { opacity: 0, offset: 0 },
          { opacity: 1, offset: 0.12 },
          { opacity: 0.25, offset: 0.22 },
          { opacity: 1, offset: 0.34 },
          { opacity: 0.55, offset: 0.46 },
          { opacity: 1, offset: 0.6 },
          { opacity: 1, offset: 1 },
        ],
        timing,
      ),
      svg,
    );
    if (label) {
      track(
        label.animate([{ opacity: 0, offset: 0 }, { opacity: 0, offset: 0.6 }, { opacity: 1, offset: 1 }], timing),
        svg,
      );
    }
    // Ripple: a ring behind the dot that grows and fades as the dot settles; removed after.
    const ripple = document.createElementNS(SVG_NS, "circle");
    for (const attr of ["cx", "cy", "r"]) ripple.setAttribute(attr, circle.getAttribute(attr));
    ripple.setAttribute("class", "graph-ripple");
    ripple.setAttribute("aria-hidden", "true");
    ripple.style.opacity = "0"; // until its delay ends (no fill, so it never lingers)
    ripple.style.transformBox = "fill-box";
    ripple.style.transformOrigin = "center";
    node.prepend(ripple); // behind the dot, outside the link
    const ring = track(
      ripple.animate(
        [
          { transform: "scale(1)", opacity: 0.6 },
          { transform: "scale(3)", opacity: 0 },
        ],
        { delay: start + DOTS.durationMs * 0.45, duration: RIPPLE_MS, easing: "ease-out" },
      ),
      svg,
    );
    ring.addEventListener("finish", () => ripple.remove());
    ring.addEventListener("cancel", () => ripple.remove());
  }

  // Edges follow the dots: each starts after its later endpoint appears, in that order,
  // and draws from the endpoint that appeared first.
  function animateEdges(svg, starts) {
    const byTag = new Map([...starts].map(([node, t]) => [node.dataset.tag, t]));
    const dotsEnd = Math.max(0, ...byTag.values()) + DOTS.durationMs;
    const linesStart = Math.max(0, dotsEnd + LINES.startAfterDotsMs);
    const edges = [...svg.querySelectorAll(".graph-edge")].map((line) => {
      const a = byTag.get(line.dataset.a) ?? 0;
      const b = byTag.get(line.dataset.b) ?? 0;
      return { line, arrival: Math.max(a, b), fromB: b < a };
    });
    edges.sort((x, y) => x.arrival - y.arrival);
    const gap = edges.length > 1 ? LINES.spreadMs / (edges.length - 1) : 0;
    edges.forEach(({ line, arrival, fromB }, k) => {
      const x1 = Number(line.getAttribute("x1"));
      const y1 = Number(line.getAttribute("y1"));
      const length = Math.hypot(Number(line.getAttribute("x2")) - x1, Number(line.getAttribute("y2")) - y1);
      // One dash the length of the line and a long gap. Offsetting by more than the line
      // (plus its round cap) hides it; a positive offset grows it from (x1, y1), a negative
      // one from (x2, y2). No fill forwards: when it ends, the line is plain again.
      const hidden = length + Number(line.getAttribute("stroke-width") || 1) * 2;
      const dash = `${length} ${length * 3 + 10}`;
      track(
        line.animate(
          [
            { strokeDasharray: dash, strokeDashoffset: fromB ? -hidden : hidden },
            { strokeDasharray: dash, strokeDashoffset: 0 },
          ],
          {
            delay: Math.max(linesStart + k * gap, arrival),
            duration: LINES.durationMs,
            easing: OUT_CUBIC,
            fill: "backwards",
          },
        ),
        svg,
      );
    });
  }

  function animateThemeLabels(svg, groups, starts) {
    const groupStart = new Map();
    for (const group of groups) {
      const slot = slotOf(group[0]);
      if (slot !== null && !group[0].classList.contains("graph-loose")) {
        groupStart.set(slot, Math.min(...group.map((node) => starts.get(node))));
      }
    }
    for (const label of svg.querySelectorAll(".graph-theme-label")) {
      const delay = groupStart.get(slotOf(label)) ?? 0;
      track(label.animate([{ opacity: 0 }, { opacity: 1 }], { delay, duration: LABEL_FADE_MS, fill: "backwards" }), svg);
    }
  }

  function animate(svg) {
    if (reducedMotion.matches) {
      track(svg.animate([{ opacity: 0 }, { opacity: 1 }], { duration: REDUCED_FADE_MS, easing: "ease-in-out" }), svg);
      return;
    }
    const groups = dotGroups(svg);
    const starts = dotStarts(groups);
    for (const [node, start] of starts) animateDot(svg, node, start);
    animateThemeLabels(svg, groups, starts);
    animateEdges(svg, starts);
  }

  // --- Idle drift (step 23) -----------------------------------------------------------
  // Once a graph has drawn itself in, every dot floats very slightly around the place the
  // server gave it, each on its own slow loop (a translate on its <circle>), and edges are
  // re-pointed at their moved ends. Labels stay still: moving text by fractions of a pixel
  // makes it shimmer, so only the dots move. One
  // requestAnimationFrame loop for every graph, so a hidden tab costs nothing.
  // The clock of each graph only runs while it drifts: it stands still while a tag is
  // highlighted (so a dot never slides out from under the pointer) and while the graph is
  // off screen or hidden (display:none below 768px), when no frames are drawn for it.
  const DRIFT = { amplitude: 2, minPeriodMs: 14000, maxPeriodMs: 20000, easeInMs: 2000, maxStepMs: 100 };
  const drifting = new Map(); // svg -> { elapsed, visible, nodes, edges }
  let driftFrame = 0;
  let lastFrame = 0;

  const kickDrift = () => {
    if (!driftFrame) {
      lastFrame = performance.now();
      driftFrame = requestAnimationFrame(driftStep);
    }
  };
  const onScreen = new IntersectionObserver((entries) => {
    for (const entry of entries) {
      const state = drifting.get(entry.target);
      if (state) state.visible = entry.isIntersecting;
    }
    kickDrift();
  });

  const randomPeriod = () => DRIFT.minPeriodMs + Math.random() * (DRIFT.maxPeriodMs - DRIFT.minPeriodMs);
  const randomPhase = () => Math.random() * 2 * Math.PI;

  function startDrift(svg) {
    if (reducedMotion.matches || drifting.has(svg) || !svg.isConnected) return;
    const nodes = new Map();
    for (const node of svg.querySelectorAll(".graph-node")) {
      nodes.set(node.dataset.tag, {
        circle: node.querySelector("circle"),
        px: randomPeriod(),
        py: randomPeriod(),
        fx: randomPhase(),
        fy: randomPhase(),
        dx: 0,
        dy: 0,
      });
    }
    const edges = [...svg.querySelectorAll(".graph-edge")].map((line) => ({
      line,
      a: nodes.get(line.dataset.a),
      b: nodes.get(line.dataset.b),
      base: ["x1", "y1", "x2", "y2"].map((attr) => Number(line.getAttribute(attr))),
    }));
    drifting.set(svg, { elapsed: 0, visible: false, nodes, edges });
    onScreen.observe(svg); // its first report says whether it's visible, and kicks the loop
  }

  // Put a graph back exactly as the server drew it.
  function resetDrift({ nodes, edges }) {
    for (const { circle } of nodes.values()) circle.removeAttribute("transform");
    for (const { line, base } of edges) {
      ["x1", "y1", "x2", "y2"].forEach((attr, i) => line.setAttribute(attr, base[i]));
    }
  }

  function driftStep(now) {
    driftFrame = 0;
    const step = Math.min(DRIFT.maxStepMs, Math.max(0, now - lastFrame));
    lastFrame = now;
    if (reducedMotion.matches) {
      for (const [svg, state] of drifting) {
        resetDrift(state);
        onScreen.unobserve(svg);
      }
      drifting.clear();
      return;
    }
    let moving = false;
    for (const [svg, state] of drifting) {
      if (!svg.isConnected) {
        onScreen.unobserve(svg);
        drifting.delete(svg);
        continue;
      }
      if (!state.visible) continue;
      moving = true;
      if (svg.hasAttribute("data-highlighting")) continue; // hold still under the pointer
      state.elapsed += step;
      const t = state.elapsed;
      const ramp = Math.min(1, Math.max(0, t / DRIFT.easeInMs));
      const reach = DRIFT.amplitude * ramp * ramp * (3 - 2 * ramp); // smoothstep: no jump at start
      for (const dot of state.nodes.values()) {
        dot.dx = reach * Math.sin((2 * Math.PI * t) / dot.px + dot.fx);
        dot.dy = reach * Math.sin((2 * Math.PI * t) / dot.py + dot.fy);
        dot.circle.setAttribute("transform", `translate(${dot.dx.toFixed(2)} ${dot.dy.toFixed(2)})`);
      }
      for (const { line, a, b, base } of state.edges) {
        line.setAttribute("x1", (base[0] + (a ? a.dx : 0)).toFixed(2));
        line.setAttribute("y1", (base[1] + (a ? a.dy : 0)).toFixed(2));
        line.setAttribute("x2", (base[2] + (b ? b.dx : 0)).toFixed(2));
        line.setAttribute("y2", (base[3] + (b ? b.dy : 0)).toFixed(2));
      }
    }
    // Nothing visible: stop until the observer sees a graph again (it calls kickDrift).
    if (moving) driftFrame = requestAnimationFrame(driftStep);
  }

  // Drift starts once the entrance has settled (played out or skipped), so the entrance
  // measures every edge before anything moves. allSettled: a cancelled animation rejects.
  function driftWhenSettled(svg) {
    const entrance = [...running].filter((a) => a.graph === svg).map((a) => a.finished);
    Promise.allSettled(entrance).then(() => startDrift(svg));
  }

  // Show every graph not yet shown: animated, or (after a theme edit) at once. The ready
  // mark is set in the same task as the animations start, so nothing paints in between;
  // `finally` makes sure an error can never leave a graph hidden.
  function reveal(root, { still = false } = {}) {
    for (const svg of root.querySelectorAll("[data-graph]:not([data-graph-ready])")) {
      try {
        if (!still) animate(svg);
      } catch (error) {
        console.error(error);
        for (const a of [...running].filter((a) => a.graph === svg)) a.finish();
      } finally {
        svg.setAttribute("data-graph-ready", "");
      }
      try {
        driftWhenSettled(svg);
      } catch (error) {
        console.error(error);
      }
    }
  }

  // Skip: any press finishes every running animation (ripples remove themselves). The
  // press still does its usual thing, so a click on a node opens it.
  function skip() {
    for (const animation of [...running]) animation.finish();
  }
  for (const type of ["pointerdown", "wheel", "keydown"]) {
    document.addEventListener(type, () => running.size && skip(), { capture: true, passive: true });
  }

  // A swap whose target already held a graph is a theme edit redrawing it: no replay.
  let redraw = false;
  // Only a swap that will happen counts: beforeSwap also fires for responses that aren't
  // swapped (204, errors), and a history restore fires afterSwap without a beforeSwap.
  document.addEventListener("htmx:beforeSwap", (event) => {
    const { target, shouldSwap } = event.detail;
    redraw = Boolean(
      shouldSwap && target && (target.matches("[data-graph]") || target.querySelector("[data-graph]")),
    );
  });
  document.addEventListener("htmx:afterSwap", () => {
    reveal(document, { still: redraw });
    redraw = false;
  });

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", () => reveal(document));
  } else {
    reveal(document);
  }

  // Last, so an error anywhere above leaves the graph unhidden rather than hidden for good.
  // Still before the first paint: this script isn't deferred.
  document.documentElement.setAttribute("data-graph-motion", "");
})();
