/* Result images in a pop-up window with zoom, scroll and pan (scan_mode.html, assem_mode.html).

   Open:  click a result image, or its ⤢ button (top right, on hover).
          On Detection a click selects molecules, so use the ⤢ button there.
   In the window:
     mouse wheel                     scroll up / down
     Shift + wheel                   scroll left / right   (a touchpad scrolls both ways)
     arrow keys, scrollbars          scroll
     drag                            move the image (when zoomed in)
     Ctrl + wheel / touchpad pinch   zoom in or out at the cursor
     + / − (buttons or keys)         zoom at the center
     double-click, ⟲ or the 0 key    whole image
     Esc, ×, or a click outside      close

   The window shows the card's own image layer (the <img> and, on Detection, the
   molpick.js overlay), moved in while open and back on close. Zooming makes that
   layer larger inside a scrolling stage, so molecule picking keeps working, and a
   new image from the server appears in the window live.
   A drag never counts as a click, so moving the image does not change the selection.
*/
(() => {
  const MIN = 1, MAX = 12, STEP = 1.25, DRAG_PX = 4;

  // ---------- The pop-up window (one per page) ----------
  const modal = document.createElement("div");
  modal.className = "zoom-modal";
  modal.hidden = true;
  modal.innerHTML = `
    <div class="zoom-dialog" role="dialog" aria-modal="true" aria-labelledby="zoomTitle">
      <div class="zoom-head">
        <div class="zoom-titles"><span class="zoom-title" id="zoomTitle"></span><span class="zoom-meta"></span></div>
        <div class="zoom-tools">
          <button type="button" data-z="in" title="Zoom in (+ or Ctrl+wheel)" aria-label="Zoom in">+</button>
          <button type="button" data-z="out" title="Zoom out (- or Ctrl+wheel)" aria-label="Zoom out">&minus;</button>
          <button type="button" data-z="reset" title="Whole image (0 or double-click)" aria-label="Whole image">&#10226;</button>
          <span class="zoom-level" aria-live="polite">100%</span>
          <button type="button" data-z="close" class="zoom-close" title="Close (Esc)" aria-label="Close">&times;</button>
        </div>
      </div>
      <div class="zoom-stage" tabindex="0" aria-label="Image; arrow keys scroll"></div>
      <div class="zoom-hint">Wheel: scroll up/down &middot; Shift+wheel: left/right &middot; drag: move &middot;
        Ctrl+wheel or +/&minus;: zoom &middot; double-click: whole image</div>
    </div>`;
  const stage = modal.querySelector(".zoom-stage");
  const titleEl = modal.querySelector(".zoom-title");
  const metaEl = modal.querySelector(".zoom-meta");
  const levelEl = modal.querySelector(".zoom-level");

  const z = { s: 1, W: 0, H: 0 };   // zoom, and the stage size at 100% (px)
  let cur = null;                  // { frame, layer, img, card } while open
  let lastScale = 1, lastFocus = null;

  // The layer is W*s x H*s inside the scrolling stage.
  function apply() {
    if (!cur) return;
    z.s = Math.min(MAX, Math.max(MIN, z.s));
    cur.layer.style.width = `${z.W * z.s}px`;
    cur.layer.style.height = `${z.H * z.s}px`;
    stage.classList.toggle("zoomed", z.s > 1);
    levelEl.textContent = `${Math.round(z.s * 100)}%`;
    tellScale(z.s);
  }
  // molpick.js listens on the frame to keep its circles the same size on screen.
  function tellScale(scale) {
    if (!cur || scale === lastScale) return;
    lastScale = scale;
    cur.frame.dispatchEvent(new CustomEvent("zoomchange", { detail: { scale } }));
  }
  // Zoom by `factor`, keeping the point (px, py) of the visible stage where it is.
  function zoomAt(factor, px, py) {
    const old = z.s, s = Math.min(MAX, Math.max(MIN, old * factor));
    if (s === old) return;
    const cx = stage.scrollLeft + px, cy = stage.scrollTop + py;
    z.s = s;
    apply();
    stage.scrollLeft = cx * (s / old) - px;
    stage.scrollTop = cy * (s / old) - py;
  }
  const zoomCenter = (factor) => zoomAt(factor, stage.clientWidth / 2, stage.clientHeight / 2);
  const reset = () => { z.s = 1; apply(); stage.scrollLeft = 0; stage.scrollTop = 0; };

  // Largest stage that fits the screen with the image's aspect ratio.
  function sizeStage() {
    if (!cur) return;
    const iw = cur.img.naturalWidth || 1, ih = cur.img.naturalHeight || 1;
    // coords.js: room around the image for the nm axes (zero without axes).
    const m = window.CursorCoords ? CursorCoords.margins(cur.layer) : { l: 0, r: 0, t: 0, b: 0 };
    const mw = m.l + m.r, mh = m.t + m.b;
    const maxW = window.innerWidth * 0.92 - 24 - mw;
    const maxH = window.innerHeight * 0.92 - 100 - mh;
    const k = Math.min(maxW / iw, maxH / ih);
    z.W = Math.round(iw * k + mw); z.H = Math.round(ih * k + mh);
    stage.style.width = `${z.W}px`;
    stage.style.height = `${z.H}px`;
    apply();
  }

  function open(frame) {
    const layer = frame.querySelector(".zoom-layer");
    const img = layer && layer.querySelector("img");
    if (!img || !img.getAttribute("src")) return;
    if (cur) close();
    const card = frame.closest(".result-card");
    cur = { frame, layer, img, card };
    titleEl.textContent = card?.querySelector("h3")?.textContent || "Image";
    metaEl.textContent = card?.querySelector(".meta")?.textContent || "";
    frame.classList.add("in-popup");
    layer.classList.add("in-stage");
    stage.appendChild(layer);
    lastFocus = document.activeElement;
    modal.hidden = false;
    document.body.classList.add("zoom-open");
    z.s = 1; lastScale = 1;
    sizeStage();
    stage.scrollLeft = 0; stage.scrollTop = 0;
    stage.focus({ preventScroll: true });   // arrow keys scroll right away
  }

  function close() {
    if (!cur) return;
    tellScale(1);
    cur.layer.classList.remove("in-stage");
    cur.layer.style.width = ""; cur.layer.style.height = "";
    cur.frame.insertBefore(cur.layer, cur.frame.firstChild);
    cur.frame.classList.remove("in-popup");
    cur = null;
    modal.hidden = true;
    document.body.classList.remove("zoom-open");
    if (lastFocus && lastFocus.focus) lastFocus.focus({ preventScroll: true });
  }

  // ---------- Window events ----------
  modal.querySelector(".zoom-tools").addEventListener("click", (evt) => {
    const b = evt.target.closest("button");
    if (!b) return;
    if (b.dataset.z === "in") zoomCenter(STEP);
    else if (b.dataset.z === "out") zoomCenter(1 / STEP);
    else if (b.dataset.z === "reset") reset();
    else close();
  });
  modal.addEventListener("click", (evt) => { if (evt.target === modal) close(); });   // outside the window
  document.addEventListener("keydown", (evt) => {
    if (!cur) return;
    if (evt.key === "Escape") close();
    else if (evt.key === "+" || evt.key === "=") zoomCenter(STEP);
    else if (evt.key === "-") zoomCenter(1 / STEP);
    else if (evt.key === "0") reset();
    else return;
    evt.preventDefault();
  });
  window.addEventListener("resize", sizeStage);

  // Plain wheel scrolls (the browser does it); Ctrl+wheel and touchpad pinch zoom.
  stage.addEventListener("wheel", (evt) => {
    if (!evt.ctrlKey) return;
    evt.preventDefault();
    const r = stage.getBoundingClientRect();
    zoomAt(Math.exp(-evt.deltaY * 0.01), evt.clientX - r.left, evt.clientY - r.top);
  }, { passive: false });
  stage.addEventListener("dblclick", (evt) => { evt.preventDefault(); reset(); });
  stage.addEventListener("dragstart", (evt) => evt.preventDefault());   // no native image drag

  // Drag to move the image. A drag swallows the click that follows it.
  let drag = null, swallowClick = false;
  stage.addEventListener("pointerdown", (evt) => {
    if (evt.button !== 0 || z.s === 1) return;
    drag = { id: evt.pointerId, x0: evt.clientX, y0: evt.clientY,
             sl: stage.scrollLeft, st: stage.scrollTop, moved: false };
  });
  stage.addEventListener("pointermove", (evt) => {
    if (!drag || evt.pointerId !== drag.id) return;
    const dx = evt.clientX - drag.x0, dy = evt.clientY - drag.y0;
    if (!drag.moved && Math.hypot(dx, dy) < DRAG_PX) return;
    if (!drag.moved) {
      drag.moved = true;
      try { stage.setPointerCapture(evt.pointerId); } catch { /* keep moving without capture */ }
      stage.classList.add("panning");
    }
    stage.scrollLeft = drag.sl - dx;
    stage.scrollTop = drag.st - dy;
  });
  const endDrag = (evt) => {
    if (!drag || evt.pointerId !== drag.id) return;
    if (drag.moved) { swallowClick = true; setTimeout(() => { swallowClick = false; }, 0); }
    stage.classList.remove("panning");
    drag = null;
  };
  stage.addEventListener("pointerup", endDrag);
  stage.addEventListener("pointercancel", endDrag);
  stage.addEventListener("click", (evt) => {
    if (swallowClick) { evt.stopPropagation(); evt.preventDefault(); swallowClick = false; }
  }, true);

  // ---------- Result frames ----------
  function attach(frame) {
    if (frame.dataset.zoom) return;
    frame.dataset.zoom = "1";
    frame.classList.add("zoomable");

    const layer = document.createElement("div");
    layer.className = "zoom-layer";
    while (frame.firstChild) layer.appendChild(frame.firstChild);
    frame.appendChild(layer);

    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = "zoom-open-btn";
    btn.title = "Open in a window to zoom";
    btn.setAttribute("aria-label", "Open the image in a window to zoom");
    btn.innerHTML = "&#10530;";
    btn.addEventListener("click", (evt) => { evt.stopPropagation(); open(frame); });
    frame.appendChild(btn);

    // A plain click opens the window, except on Detection (a click there selects molecules).
    frame.addEventListener("click", (evt) => {
      if (frame.classList.contains("pickable") || evt.target.closest(".zoom-open-btn")) return;
      open(frame);
    });

    const img = layer.querySelector("img");
    if (img) {
      img.draggable = false;
      // A new image of another size, while open: refit the window.
      img.addEventListener("load", () => { if (cur && cur.img === img) sizeStage(); });
    }
  }

  function init() {
    document.body.appendChild(modal);
    document.querySelectorAll(".result-card .frame").forEach(attach);
  }
  // After the page's own scripts (molpick.js adds its overlay to the Detection frame first).
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
  window.ResultZoom = { attach, open, close };
})();
