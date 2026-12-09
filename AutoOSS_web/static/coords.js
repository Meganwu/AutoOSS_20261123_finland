/* nm axes and cursor coordinates on result images (scan_mode.html, assem_mode.html).

   CursorCoords.set(img, extent)   // on each "result" message: extent = msg.extent or undefined

   The backend sends scan and detection images with the matplotlib axes filling the
   image exactly (no ticks, no padding), plus msg.extent = [left, right, bottom, top]
   in nm. For such an image this file
     - draws x / y axes with nm ticks around the picture (an SVG next to it), and
     - shows x, y in nm in a small label next to the cursor while it is over the picture.
   Images without an extent (assignment, paths, ...) get neither.
   Every result image also gets a save button (top right, next to zoom.js's ⤢): it
   opens a menu to download a PNG or an SVG, with the nm axes drawn in when
   the image has an extent (in the SVG as vector lines and text, the image embedded).

   Layout: inside each zoom.js layer, the image (and the molpick.js overlay) sit in a
   .plot-area; with axes it leaves margins for the tick labels, so the overlay still
   lines up with the image. It all works in the cards and in the zoom.js pop-up (the
   layer moves there with its extent); the ticks follow the zoom.
*/
window.CursorCoords = (() => {
  const SVG_NS = "http://www.w3.org/2000/svg";
  const fmt = (v) => v.toFixed(2);
  const TICK_PX = 4;            // tick length
  const X_GAP_PX = 55;          // about this many px between x ticks (labels are wide)
  const Y_GAP_PX = 30;          // ... and between y ticks

  // ---------- Extent ----------
  // Kept on the <img> itself, so it follows the image into the pop-up.
  function set(img, extent) {
    if (!img) return;
    if (Array.isArray(extent) && extent.length === 4 && extent.every(Number.isFinite)) {
      img.dataset.extent = JSON.stringify(extent);
    } else {
      delete img.dataset.extent;
    }
    const layer = img.closest(".zoom-layer");
    if (layer) { prepare(layer); draw(layer); }
  }
  const extentOf = (img) => (img && img.dataset.extent ? JSON.parse(img.dataset.extent) : null);

  // The picture inside the <img> box, in client px (object-fit: contain leaves margins).
  function pictureRect(img) {
    const r = img.getBoundingClientRect();
    const k = Math.min(r.width / img.naturalWidth, r.height / img.naturalHeight);
    const w = img.naturalWidth * k, h = img.naturalHeight * k;
    return { left: r.left + (r.width - w) / 2, top: r.top + (r.height - h) / 2, width: w, height: h };
  }

  // ---------- Axes ----------
  // A round step (1, 2 or 5 x 10^n) close to `raw`.
  function niceStep(raw) {
    const p = Math.pow(10, Math.floor(Math.log10(raw)));
    const f = raw / p;
    return (f < 1.5 ? 1 : f < 3.5 ? 2 : f < 7.5 ? 5 : 10) * p;
  }
  // Tick values from lo to hi, about every `gapPx` of `lengthPx`, with their label text.
  function ticks(lo, hi, lengthPx, gapPx) {
    if (!(hi > lo) || !(lengthPx > 0)) return [];
    const step = niceStep((hi - lo) * gapPx / lengthPx);
    const digits = Math.max(0, -Math.floor(Math.log10(step) + 1e-9));
    const out = [];
    for (let v = Math.ceil(lo / step - 1e-9) * step; v <= hi + step * 1e-9; v += step) {
      const text = v.toFixed(digits);
      out.push({ v, text: /^-0(\.0*)?$/.test(text) ? text.slice(1) : text });
    }
    return out;
  }

  const svgEl = (name, attrs, text) => {
    const el = document.createElementNS(SVG_NS, name);
    Object.entries(attrs).forEach(([k, v]) => el.setAttribute(k, v));
    if (text !== undefined) el.textContent = text;
    return el;
  };

  // Put the layer's content in a .plot-area and add the axes SVG (once per layer).
  function prepare(layer) {
    if (layer.querySelector(":scope > .plot-area")) return;
    const area = document.createElement("div");
    area.className = "plot-area";
    while (layer.firstChild) area.appendChild(layer.firstChild);
    layer.appendChild(area);
    layer.appendChild(svgEl("svg", { class: "axes-overlay", "aria-hidden": "true" }));
    const img = area.querySelector("img");
    if (img) img.addEventListener("load", () => draw(layer));
    const frame = layer.parentElement;
    if (img && frame) addSaveMenu(frame, img);
    new ResizeObserver(() => draw(layer)).observe(layer);   // card resize, pop-up, zoom
  }

  function draw(layer) {
    const svg = layer.querySelector(":scope > .axes-overlay");
    const img = layer.querySelector(".plot-area img");
    if (!svg || !img) return;
    svg.replaceChildren();
    const extent = extentOf(img);
    // Margins as soon as an image with an extent is set; ticks once it has loaded.
    layer.classList.toggle("has-axes", !!(extent && img.getAttribute("src")));
    if (!extent || !img.complete || !img.naturalWidth) return;

    const L = layer.getBoundingClientRect(), P = pictureRect(img);
    if (!(P.width > 0 && P.height > 0)) return;
    const left = P.left - L.left, top = P.top - L.top;
    const right = left + P.width, bottom = top + P.height;
    const [x0, x1, y0, y1] = extent;

    svg.appendChild(svgEl("rect", { class: "axes-frame", x: left, y: top, width: P.width, height: P.height }));
    ticks(x0, x1, P.width, X_GAP_PX).forEach(({ v, text }) => {
      const x = left + (v - x0) / (x1 - x0) * P.width;
      svg.appendChild(svgEl("line", { x1: x, y1: bottom, x2: x, y2: bottom + TICK_PX }));
      svg.appendChild(svgEl("text", { x, y: bottom + TICK_PX + 10, "text-anchor": "middle" }, text));
    });
    ticks(y0, y1, P.height, Y_GAP_PX).forEach(({ v, text }) => {
      const y = top + (y1 - v) / (y1 - y0) * P.height;   // image y grows downwards
      svg.appendChild(svgEl("line", { x1: left - TICK_PX, y1: y, x2: left, y2: y }));
      svg.appendChild(svgEl("text", { x: left - TICK_PX - 2, y: y + 3.5, "text-anchor": "end" }, text));
    });
    svg.appendChild(svgEl("text", { class: "axes-unit", x: left - TICK_PX - 2, y: bottom + TICK_PX + 10,
                                    "text-anchor": "end" }, "nm"));
  }

  // Margins of the plot area in px (zoom.js sizes its window to fit them).
  function margins(layer) {
    const area = layer && layer.querySelector(":scope > .plot-area");
    if (!area || !layer.classList.contains("has-axes")) return { l: 0, r: 0, t: 0, b: 0 };
    const cs = getComputedStyle(area);
    return { l: parseFloat(cs.left) || 0, r: parseFloat(cs.right) || 0,
             t: parseFloat(cs.top) || 0, b: parseFloat(cs.bottom) || 0 };
  }

  // ---------- Save as PNG / SVG ----------
  // The figure to save: the image at its own resolution and, with an extent, nm axes
  // around it. Positions in px of the saved figure; drawn by toCanvas() and toSvg().
  function figure(img) {
    const iw = img.naturalWidth, ih = img.naturalHeight;
    const extent = extentOf(img);
    const m = extent ? { l: 78, r: 24, t: 16, b: 56 } : { l: 0, r: 0, t: 0, b: 0 };
    const f = { iw, ih, m, W: iw + m.l + m.r, H: ih + m.t + m.b, tick: 6, xt: [], yt: [], axes: !!extent };
    if (extent) {
      const [x0, x1, y0, y1] = extent;
      f.xt = ticks(x0, x1, iw, 90).map(({ v, text }) =>
        ({ x: Math.round(m.l + (v - x0) / (x1 - x0) * iw) + 0.5, text }));
      f.yt = ticks(y0, y1, ih, 60).map(({ v, text }) =>      // image y grows downwards
        ({ y: Math.round(m.t + (y1 - v) / (y1 - y0) * ih) + 0.5, text }));
    }
    return f;
  }
  const FONT_PX = 14, INK = "#222";

  function toCanvas(img) {
    const f = figure(img), { m, iw, ih, tick } = f, bottom = m.t + ih;
    const canvas = document.createElement("canvas");
    canvas.width = f.W; canvas.height = f.H;
    const ctx = canvas.getContext("2d");
    ctx.fillStyle = "#fff";
    ctx.fillRect(0, 0, f.W, f.H);
    ctx.drawImage(img, m.l, m.t, iw, ih);
    if (!f.axes) return canvas;

    ctx.strokeStyle = INK; ctx.fillStyle = INK; ctx.lineWidth = 1;
    ctx.font = `${FONT_PX}px sans-serif`;
    ctx.strokeRect(m.l + 0.5, m.t + 0.5, iw - 1, ih - 1);
    ctx.beginPath();
    ctx.textAlign = "center"; ctx.textBaseline = "top";
    f.xt.forEach(({ x, text }) => {
      ctx.moveTo(x, bottom); ctx.lineTo(x, bottom + tick);
      ctx.fillText(text, x, bottom + tick + 3);
    });
    ctx.textAlign = "right"; ctx.textBaseline = "middle";
    f.yt.forEach(({ y, text }) => {
      ctx.moveTo(m.l - tick, y); ctx.lineTo(m.l, y);
      ctx.fillText(text, m.l - tick - 3, y);
    });
    ctx.stroke();
    ctx.textAlign = "center"; ctx.textBaseline = "bottom";
    ctx.fillText("x (nm)", m.l + iw / 2, f.H - 4);
    ctx.save();
    ctx.translate(16, m.t + ih / 2); ctx.rotate(-Math.PI / 2);
    ctx.textBaseline = "middle";
    ctx.fillText("y (nm)", 0, 0);
    ctx.restore();
    return canvas;
  }

  // The same figure as SVG: the image embedded (PNG), the axes as lines and text.
  function toSvg(img) {
    const f = figure(img), { m, iw, ih, tick } = f, bottom = m.t + ih;
    const svg = svgEl("svg", { xmlns: SVG_NS, width: f.W, height: f.H, viewBox: `0 0 ${f.W} ${f.H}`,
                               "font-family": "sans-serif", "font-size": FONT_PX });
    svg.appendChild(svgEl("rect", { width: f.W, height: f.H, fill: "#fff" }));
    const pic = svgEl("image", { x: m.l, y: m.t, width: iw, height: ih, preserveAspectRatio: "none" });
    pic.setAttribute("href", img.src);
    pic.setAttributeNS("http://www.w3.org/1999/xlink", "xlink:href", img.src);   // older editors
    svg.appendChild(pic);
    if (f.axes) {
      const ink = svgEl("g", { fill: INK, stroke: INK, "stroke-width": 1 });
      ink.appendChild(svgEl("rect", { x: m.l + 0.5, y: m.t + 0.5, width: iw - 1, height: ih - 1, fill: "none" }));
      f.xt.forEach(({ x, text }) => {
        ink.appendChild(svgEl("line", { x1: x, y1: bottom, x2: x, y2: bottom + tick }));
        ink.appendChild(svgEl("text", { x, y: bottom + tick + 3, "text-anchor": "middle",
                                        "dominant-baseline": "hanging", stroke: "none" }, text));
      });
      f.yt.forEach(({ y, text }) => {
        ink.appendChild(svgEl("line", { x1: m.l - tick, y1: y, x2: m.l, y2: y }));
        ink.appendChild(svgEl("text", { x: m.l - tick - 3, y, "text-anchor": "end",
                                        "dominant-baseline": "central", stroke: "none" }, text));
      });
      ink.appendChild(svgEl("text", { x: m.l + iw / 2, y: f.H - 6, "text-anchor": "middle",
                                      stroke: "none" }, "x (nm)"));
      ink.appendChild(svgEl("text", { x: 16, y: m.t + ih / 2, "text-anchor": "middle",
                                      "dominant-baseline": "central", stroke: "none",
                                      transform: `rotate(-90 16 ${m.t + ih / 2})` }, "y (nm)"));
      svg.appendChild(ink);
    }
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + new XMLSerializer().serializeToString(svg);
  }

  // File name: the card's panel and the time, e.g. scan_20261207_142530.png
  function fileName(frame, ext) {
    const panel = frame.closest(".result-card")?.dataset.panel || "image";
    const d = new Date(), p2 = (n) => String(n).padStart(2, "0");
    const stamp = `${d.getFullYear()}${p2(d.getMonth() + 1)}${p2(d.getDate())}_`
                + `${p2(d.getHours())}${p2(d.getMinutes())}${p2(d.getSeconds())}`;
    return `${panel}_${stamp}.${ext}`;
  }

  function download(blob, name) {
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = name;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }

  // format: "png" | "svg"
  function save(img, frame, format) {
    if (!img.getAttribute("src") || !img.naturalWidth) return;
    if (format === "svg") {
      download(new Blob([toSvg(img)], { type: "image/svg+xml" }), fileName(frame, "svg"));
    } else {
      toCanvas(img).toBlob((blob) => { if (blob) download(blob, fileName(frame, "png")); }, "image/png");
    }
  }

  // The save button (top right of a frame) opens a small menu: PNG or SVG.
  function addSaveMenu(frame, img) {
    const wrap = document.createElement("div");
    wrap.className = "save-img";
    wrap.innerHTML = `
      <button type="button" class="save-img-btn" title="Save the image" aria-label="Save the image"
              aria-haspopup="menu" aria-expanded="false">&#8615;</button>
      <div class="save-img-menu" role="menu" hidden>
        <button type="button" role="menuitem" data-format="png">Save PNG</button>
        <button type="button" role="menuitem" data-format="svg">Save SVG</button>
      </div>`;
    const btn = wrap.querySelector(".save-img-btn"), menu = wrap.querySelector(".save-img-menu");
    const setOpen = (open) => {
      menu.hidden = !open;
      wrap.classList.toggle("open", open);
      btn.setAttribute("aria-expanded", open ? "true" : "false");
    };
    wrap.addEventListener("click", (evt) => {
      evt.stopPropagation();                       // a click on the frame opens the zoom window
      const item = evt.target.closest("[data-format]");
      if (item) { setOpen(false); save(img, frame, item.dataset.format); }
      else if (evt.target.closest(".save-img-btn")) setOpen(menu.hidden);
    });
    document.addEventListener("click", (evt) => { if (!wrap.contains(evt.target)) setOpen(false); });
    wrap.addEventListener("keydown", (evt) => { if (evt.key === "Escape") { setOpen(false); btn.focus(); } });
    frame.appendChild(wrap);
  }

  // ---------- Cursor label ----------
  const tip = document.createElement("div");
  tip.className = "cursor-coords";
  tip.hidden = true;
  tip.setAttribute("aria-hidden", "true");

  // The image under the cursor (the molpick.js overlay sits on top of it), or null.
  function imageAt(target) {
    const host = target instanceof Element && target.closest(".zoom-layer, .result-card .frame");
    const img = host && host.querySelector("img");
    return img && img.dataset.extent && img.naturalWidth ? img : null;
  }

  // Cursor -> [x, y] in nm, or null outside the picture.
  function toNm(img, clientX, clientY) {
    const P = pictureRect(img);
    const fx = (clientX - P.left) / P.width, fy = (clientY - P.top) / P.height;
    if (!(fx >= 0 && fx <= 1 && fy >= 0 && fy <= 1)) return null;
    const [x0, x1, y0, y1] = extentOf(img);
    return [x0 + fx * (x1 - x0), y1 - fy * (y1 - y0)];   // image y grows downwards
  }

  let last = null;   // last mouse position, to update the label when the pop-up scrolls
  function show(clientX, clientY, target) {
    const img = imageAt(target);
    const p = img && toNm(img, clientX, clientY);
    if (!p) { tip.hidden = true; return; }
    tip.textContent = `x ${fmt(p[0])}, y ${fmt(p[1])} nm`;
    tip.hidden = false;
    // Next to the cursor, flipped to the other side near the window's right / bottom edge.
    const pad = 14, tw = tip.offsetWidth, th = tip.offsetHeight;
    const left = clientX + pad + tw > window.innerWidth ? clientX - pad - tw : clientX + pad;
    const top = clientY + pad + th > window.innerHeight ? clientY - pad - th : clientY + pad;
    tip.style.left = `${left}px`;
    tip.style.top = `${top}px`;
  }

  document.addEventListener("mousemove", (evt) => {
    last = { x: evt.clientX, y: evt.clientY };
    show(evt.clientX, evt.clientY, evt.target);
  });
  document.addEventListener("mouseout", (evt) => {   // the cursor left the window
    if (!evt.relatedTarget) { tip.hidden = true; last = null; }
  });
  // Scrolling or zooming the pop-up moves the image under a still cursor.
  const refresh = () => {
    if (last) show(last.x, last.y, document.elementFromPoint(last.x, last.y));
  };
  document.addEventListener("scroll", refresh, true);
  document.addEventListener("wheel", () => requestAnimationFrame(refresh), { passive: true });

  // ---------- Start ----------
  // DOMContentLoaded comes after the deferred zoom.js, which makes the .zoom-layer of each frame.
  function init() {
    document.body.appendChild(tip);
    document.querySelectorAll(".result-card .frame .zoom-layer").forEach(layer => {
      prepare(layer); draw(layer);
    });
  }
  if (document.readyState === "complete") init();
  else document.addEventListener("DOMContentLoaded", init);

  return { set, margins };
})();
