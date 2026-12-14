// Injected into the Streamlit page with st.html (also works from inside a
// same-origin iframe) and enhances it: 3D tilt with glare, scroll reveal, number count-up
// and a cursor spotlight. Safe to run on every rerun (idempotent).
(function () {
  let doc, win;
  try {
    win = window.parent;
    doc = win.document;
  } catch (e) {
    return; // cross-origin: leave the page as it is
  }

  const reduce = win.matchMedia("(prefers-reduced-motion: reduce)").matches;
  const finePointer = win.matchMedia("(pointer: fine)").matches;

  const TILT = ".cx-tilt";
  const REVEAL = ".cx-reveal";
  const COUNT = ".cx-count[data-to]";
  const MAX_TILT = 7; // degrees

  function bindTilt(el) {
    if (el.__cxTilt || reduce || !finePointer) return;
    el.__cxTilt = true;
    let frame = null;
    el.addEventListener("pointermove", (e) => {
      const r = el.getBoundingClientRect();
      const px = (e.clientX - r.left) / r.width;
      const py = (e.clientY - r.top) / r.height;
      if (frame) cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        el.style.setProperty("--ry", ((px - 0.5) * 2 * MAX_TILT).toFixed(2) + "deg");
        el.style.setProperty("--rx", ((0.5 - py) * 2 * MAX_TILT).toFixed(2) + "deg");
        el.style.setProperty("--gx", (px * 100).toFixed(1) + "%");
        el.style.setProperty("--gy", (py * 100).toFixed(1) + "%");
      });
    });
    el.addEventListener("pointerleave", () => {
      if (frame) cancelAnimationFrame(frame);
      el.style.setProperty("--rx", "0deg");
      el.style.setProperty("--ry", "0deg");
    });
  }

  function countUp(el) {
    if (el.__cxCounted) return;
    el.__cxCounted = true;
    const to = Number(el.dataset.to) || 0;
    if (reduce || to === 0) { el.textContent = to.toLocaleString(); return; }
    const start = performance.now();
    const dur = 1400;
    function step(now) {
      const t = Math.min(1, (now - start) / dur);
      const eased = 1 - Math.pow(1 - t, 4);
      el.textContent = Math.round(to * eased).toLocaleString();
      if (t < 1) win.requestAnimationFrame(step);
    }
    el.textContent = "0";
    win.requestAnimationFrame(step);
  }

  function reveal(el) {
    if (el.classList.contains("cx-in")) return;
    const delay = reduce ? 0 : Number(el.dataset.delay || 0);
    el.__cxRevealing = true;
    setTimeout(() => {
      el.classList.add("cx-in");
      el.querySelectorAll(COUNT).forEach(countUp);
    }, delay);
  }

  // Geometry-based reveal: works no matter which element scrolls and
  // survives Streamlit remounting this iframe.
  function scan(root) {
    // Streamlit containers can't take custom classes, so add them here.
    root.querySelectorAll('[class*="st-key-cx_sec"], [class*="st-key-cx_card"]').forEach((el) => {
      if (!el.classList.contains("cx-tilt")) el.classList.add("cx-tilt", "cx-reveal");
    });
    root.querySelectorAll(TILT).forEach(bindTilt);
    const limit = win.innerHeight * 0.92;
    root.querySelectorAll(REVEAL).forEach((el) => {
      if (el.__cxRevealing || el.classList.contains("cx-in")) return;
      if (reduce || el.getBoundingClientRect().top < limit) reveal(el);
    });
    root.querySelectorAll(COUNT).forEach((el) => {
      if (!el.closest(REVEAL)) countUp(el);
    });
  }

  scan(doc);

  // Streamlit replaces DOM nodes on rerun, so keep watching.
  if (!win.__cxObserver) {
    win.__cxObserver = new win.MutationObserver(() => {
      if (win.__cxScanQueued) return;
      win.__cxScanQueued = true;
      win.requestAnimationFrame(() => {
        win.__cxScanQueued = false;
        try { win.__cxScan(doc); } catch (e) { /* ignore */ }
      });
    });
    win.__cxObserver.observe(doc.body, { childList: true, subtree: true });
    const onScroll = () => {
      if (win.__cxScrollQueued) return;
      win.__cxScrollQueued = true;
      win.requestAnimationFrame(() => {
        win.__cxScrollQueued = false;
        try { win.__cxScan(doc); } catch (e) { /* ignore */ }
      });
    };
    doc.addEventListener("scroll", onScroll, true);
    win.addEventListener("resize", onScroll);
  }
  // Always point at the newest scan (with this run's observer).
  win.__cxScan = scan;

  // Cursor spotlight
  if (!doc.getElementById("cx-spotlight") && finePointer && !reduce) {
    const spot = doc.createElement("div");
    spot.id = "cx-spotlight";
    doc.body.appendChild(spot);
    let x = -999, y = -999, cx = x, cy = y;
    doc.addEventListener("pointermove", (e) => { x = e.clientX; y = e.clientY; if (cx < -900) { cx = x; cy = y; } });
    (function loop() {
      cx += (x - cx) * 0.12;
      cy += (y - cy) * 0.12;
      spot.style.setProperty("--x", cx.toFixed(1) + "px");
      spot.style.setProperty("--y", cy.toFixed(1) + "px");
      win.requestAnimationFrame(loop);
    })();
  }
})();
