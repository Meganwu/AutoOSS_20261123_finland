/* Picking molecules / obstacles on a Detection image (used by scan_mode.html and assem_mode.html).

   const picker = MolPicker.create({
     card:    document.querySelector('.result-card[data-panel="detection"]'),
     log,                                   // the page's log(text, isError)
     onApply: (label) => startTask("apply_selection", label),
   });
   picker.setup(msg)        // on a "detection" result message
   picker.onApplied(msg)    // on a "selection" message (server confirmed the split in use)
   picker.params()          // selection fields to add to every request
   picker.setBusy(running)  // disable "Apply" while a task runs

   The selection box is a full-width row of the results grid, right after the Detection card.

   Three options, sent to the server with "Apply":
     Use detection     mol_candidates / mol_obs exactly as detected.
     Use selection     selected molecules -> mol_candidates, selected obstacles -> mol_obs,
                       exactly (nothing selected gives an empty list).
     Use edited lists  the two editable boxes, [[x, y], ...] in nm (typing in a box picks this).
   After Apply the boxes show the lists the server uses.
   With "Use selection" or "Use edited lists" applied, the image shows only the circles
   in use (an edited point that is not a detected item gets its own circle). Untick
   "Show only the circles in use" to see and pick from every detected item again.

   The backend sends the detection image with the axes filling it exactly, plus
   msg.extent = [left, right, bottom, top] and msg.molecules / msg.obstacles = [[x, y], ...] (nm).
   The SVG viewBox is the scan frame in nm, so "meet" lines up with the image's object-fit: contain.
*/
window.MolPicker = (() => {
  const SVG_NS = "http://www.w3.org/2000/svg";
  const PICK_RADIUS_PX = 15;   // how close (screen pixels) the cursor must be to an item
  const fmt = (v) => v.toFixed(2);
  let instances = 0;           // for unique radio group names

  function create({ card, log, onApply }) {
    const meta = card.querySelector(".meta");
    const frame = card.querySelector(".frame");
    frame.classList.add("pickable");
    const radioName = `pickmode-${++instances}`;

    // ---------- DOM: overlay on the image; the box as a full-width row after the card ----------
    const svg = document.createElementNS(SVG_NS, "svg");
    svg.setAttribute("class", "mol-overlay");
    svg.setAttribute("preserveAspectRatio", "xMidYMid meet");
    svg.style.display = "none";
    frame.appendChild(svg);

    // In a .results-grid the box spans every column, on the row below the Detection card
    // (the grid fills that row with the other cards first: grid-auto-flow dense, see common.css).
    const box = document.createElement("section");
    box.className = "pick-box pick-panel";
    box.hidden = true;
    box.setAttribute("aria-label", "Detection: molecules and obstacles");
    box.innerHTML = `
      <div class="pick-title">
        <h3>Detection: molecules and obstacles</h3>
        <span class="pick-count"></span>
        <button class="btn-clear pick-clear" type="button">Clear selection</button>
        <button class="btn-clear pick-fold" type="button" aria-expanded="true">Hide</button>
      </div>
      <div class="pick-body">
        <div class="pick-col pick-col-select">
          <p class="pick-hint">Click to select, Ctrl+click to add or remove, on the image or in the list.</p>
          <div class="pick-list" role="listbox" aria-multiselectable="true" aria-label="Detected molecules and obstacles"></div>
        </div>
        <div class="pick-col pick-col-use">
          <div class="pick-foot">
            <div class="pick-mode" role="radiogroup" aria-label="Molecules to use">
              <label title="mol_candidates and mol_obs exactly as detected.">
                <input type="radio" name="${radioName}" value="detected" checked> Use detection</label>
              <label title="Selected molecules become mol_candidates, selected obstacles mol_obs. Nothing selected gives an empty list.">
                <input type="radio" name="${radioName}" value="selection"> Use selection</label>
              <label title="The two edited lists, as you typed them: [[x, y], ...] in nm.">
                <input type="radio" name="${radioName}" value="edited"> Use edited lists</label>
            </div>
            <button class="btn-card pick-use" type="button">Apply</button>
            <span class="pick-inuse" aria-live="polite"></span>
            <label class="pick-only-inuse" hidden
                   title="On the image, show only mol_candidates / mol_obs in use. Untick to pick from every detected item.">
              <input type="checkbox" checked> Show only the circles in use</label>
          </div>
        </div>
        <div class="pick-col pick-col-lists">
          ${["mol_candidates", "mol_obs"].map(name => `
          <div class="pick-cands" data-list="${name}">
            <div class="pick-cands-head">
              <span class="pick-cands-title">${name} in use</span>
              <button class="btn-clear pick-copy" type="button" title="Copy the ${name} list">Copy</button>
            </div>
            <textarea class="pick-cands-text" rows="3" spellcheck="false" aria-label="${name}, editable"></textarea>
          </div>`).join("")}
          <p class="pick-hint pick-edit-hint">Edit a list and Apply with "Use edited lists" to use it instead.</p>
        </div>
      </div>`;
    if (card.parentElement && card.parentElement.classList.contains("results-grid")) card.after(box);
    else card.appendChild(box);

    const foldBtn = box.querySelector(".pick-fold");
    foldBtn.addEventListener("click", () => {
      const folded = box.classList.toggle("folded");
      foldBtn.textContent = folded ? "Show" : "Hide";
      foldBtn.setAttribute("aria-expanded", folded ? "false" : "true");
    });
    const list = box.querySelector(".pick-list");
    const countEl = box.querySelector(".pick-count");
    const inUseEl = box.querySelector(".pick-inuse");
    const useBtn = box.querySelector(".pick-use");
    const onlyLabel = box.querySelector(".pick-only-inuse");
    const onlyBox = onlyLabel.querySelector("input");
    const extras = document.createElementNS(SVG_NS, "g");   // edited points that are no detected item
    const modeInputs = [...box.querySelectorAll(".pick-mode input")];
    const mode = () => modeInputs.find(inp => inp.checked).value;   // "detected" | "selection" | "edited"
    const setMode = (value) => { modeInputs.forEach(inp => { inp.checked = inp.value === value; }); };
    const listText = (name) => box.querySelector(`.pick-cands[data-list="${name}"] .pick-cands-text`);

    // The lists the server uses ("mol_candidates", "mol_obs"), shown as [[x, y], ...] in nm.
    function showList(name, points) {
      const el = box.querySelector(`.pick-cands[data-list="${name}"]`);
      el.querySelector(".pick-cands-title").textContent = `${name} in use (${points.length})`;
      el.querySelector(".pick-cands-text").value =
        "[" + points.map(([x, y]) => `[${fmt(x)}, ${fmt(y)}]`).join(", ") + "]";
      el.classList.remove("invalid");
    }

    // Text of a box -> [[x, y], ...], or throws an Error saying what is wrong.
    function parseList(name) {
      const raw = listText(name).value.trim();
      if (!raw) return [];
      let v;
      try { v = JSON.parse(raw); } catch { throw new Error(`${name}: not a list like [[1, 2], [3, 4]].`); }
      if (!Array.isArray(v)) throw new Error(`${name}: must be a list like [[1, 2], [3, 4]].`);
      v.forEach((p, i) => {
        if (!Array.isArray(p) || p.length !== 2 || !p.every(n => typeof n === "number" && isFinite(n)))
          throw new Error(`${name}: item ${i + 1} must be [x, y] with two numbers.`);
      });
      return v;
    }

    box.querySelectorAll(".pick-cands").forEach(el => {
      const text = el.querySelector(".pick-cands-text"), name = el.dataset.list;
      el.querySelector(".pick-copy").addEventListener("click", async () => {
        try { await navigator.clipboard.writeText(text.value); }
        catch { text.select(); document.execCommand("copy"); }
        log(`${name} copied.`);
      });
      text.addEventListener("input", () => {          // editing a box means "use the lists"
        setMode("edited");
        let ok = true;
        try { parseList(name); } catch { ok = false; }
        el.classList.toggle("invalid", !ok);
        showInUse();
      });
    });

    // ---------- State ----------
    // item: { key: "m3" | "o1", kind: "mol" | "obs", idx, x, y, circle, row }
    const st = { items: [], extent: null, selected: new Set(), hover: null, baseMeta: "", r0: 1, zoom: 1,
                 applied: "detected", appliedText: "", sentKey: "",
                 inUse: null };   // null: all in use (detection); else { mol: [[x, y]], obs: [[x, y]] }

    const selectedItems = (kind) =>
      st.items.filter(it => st.selected.has(it.key) && (!kind || it.kind === kind));
    // What "Apply" would send now, to tell whether it differs from what is in use.
    const selectionKey = () => {
      const m = mode();
      if (m === "detected") return "detected";
      if (m === "selection") return "selection:" + [...st.selected].sort().join(",");
      return "edited:" + listText("mol_candidates").value + "|" + listText("mol_obs").value;
    };

    function setup(msg) {
      svg.innerHTML = ""; list.innerHTML = "";
      st.items = []; st.selected.clear(); st.hover = null;
      st.applied = "detected"; st.appliedText = "";   // a new detection: the server uses it as detected
      st.inUse = null;
      st.extent = Array.isArray(msg.extent) ? msg.extent : null;
      st.baseMeta = msg.meta || "";
      if (!st.extent) {                        // plain image: nothing to pick
        svg.style.display = "none"; box.hidden = true;
        return;
      }
      const [x0, x1, y0, y1] = st.extent;
      const w = x1 - x0, h = y1 - y0;
      st.r0 = Math.max(w, h) * 0.02;            // circle radius at 100%, in nm
      const r = st.r0 / st.zoom;
      svg.setAttribute("viewBox", `0 0 ${w} ${h}`);

      // Each group: a header plus its own scrolling body, so both groups stay in view.
      const addGroup = (label, points, kind, prefix) => {
        const section = document.createElement("div");
        section.className = `pick-section ${kind}`;
        const body = document.createElement("div");
        body.className = "pick-section-body";
        const head = document.createElement("div");
        head.className = "pick-group";
        const name = document.createElement("span");
        name.className = "group-name";
        name.textContent = `${label} (${points.length})`;
        head.appendChild(name);
        if (points.length) {
          [["All", "all"], ["Invert", "invert"]].forEach(([text, how]) => {
            const b = document.createElement("button");
            b.type = "button"; b.textContent = text;
            b.title = how === "all" ? `Select all ${label.toLowerCase()}` : `Invert the ${label.toLowerCase()} selection`;
            b.addEventListener("click", () => selectGroup(kind, how));
            head.appendChild(b);
          });
        }
        section.appendChild(head);
        section.appendChild(body);
        list.appendChild(section);
        if (!points.length) {
          const empty = document.createElement("div");
          empty.className = "pick-empty"; empty.textContent = "none";
          body.appendChild(empty);
        }
        points.forEach(([x, y], idx) => {
          const item = { key: prefix + idx, kind, idx, x, y };

          const c = document.createElementNS(SVG_NS, "circle");
          c.setAttribute("cx", x - x0);
          c.setAttribute("cy", y1 - y);        // image y grows downwards
          c.setAttribute("r", r);
          c.setAttribute("class", kind);
          const title = document.createElementNS(SVG_NS, "title");
          title.textContent = `${kind === "mol" ? "Molecule" : "Obstacle"} #${idx} (${fmt(x)}, ${fmt(y)}) nm`;
          c.appendChild(title);
          svg.appendChild(c);

          const row = document.createElement("div");
          row.className = `pick-row ${kind}`;
          row.tabIndex = 0;
          row.setAttribute("role", "option");
          row.setAttribute("aria-selected", "false");
          row.innerHTML = `<span class="swatch"></span><span>#${idx}</span><span>(${fmt(x)}, ${fmt(y)}) nm</span>`;
          row.addEventListener("click", (evt) => choose(item, evt.ctrlKey || evt.metaKey));
          row.addEventListener("keydown", (evt) => {
            if (evt.key === "Enter" || evt.key === " ") { evt.preventDefault(); choose(item, evt.ctrlKey || evt.metaKey); }
          });
          row.addEventListener("mouseenter", () => setHover(item));
          row.addEventListener("mouseleave", () => setHover(null));
          body.appendChild(row);

          Object.assign(item, { circle: c, row });
          st.items.push(item);
        });
      };
      addGroup("Molecules", msg.molecules || [], "mol", "m");
      addGroup("Obstacles", msg.obstacles || [], "obs", "o");
      svg.appendChild(extras);
      showInUseCircles();

      modeInputs[0].checked = true;            // back to "Use detection"
      showList("mol_candidates", msg.molecules || []);
      showList("mol_obs", msg.obstacles || []);
      svg.style.display = ""; box.hidden = false;
      box.classList.remove("folded"); foldBtn.textContent = "Hide"; foldBtn.setAttribute("aria-expanded", "true");
      update(false);
    }

    // Item nearest the cursor on the image, or null if none is within PICK_RADIUS_PX.
    function nearestItem(evt) {
      const ctm = svg.getScreenCTM();
      if (!ctm || !st.extent) return null;
      const pt = svg.createSVGPoint();
      pt.x = evt.clientX; pt.y = evt.clientY;
      const p = pt.matrixTransform(ctm.inverse());
      const [x0, , , y1] = st.extent;
      let best = null, bestD = PICK_RADIUS_PX / ctm.a;   // px -> viewBox units
      st.items.forEach(item => {
        if (!shown(item)) return;
        const d = Math.hypot(item.x - x0 - p.x, y1 - item.y - p.y);
        if (d <= bestD) { best = item; bestD = d; }
      });
      return best;
    }

    // ---------- Circles in use ----------
    // After "Use selection" / "Use edited lists": only the mol_candidates / mol_obs in use
    // are drawn (while "Show only the circles in use" is ticked).
    const filtering = () => !!st.inUse && onlyBox.checked;
    const shown = (item) => !filtering() || item.inUse;
    const SAME_NM = 1e-3;

    function showInUseCircles() {
      extras.replaceChildren();
      st.items.forEach(it => { it.inUse = !st.inUse; });
      onlyLabel.hidden = !st.inUse;
      if (st.inUse && st.extent) {
        const [x0, , , y1] = st.extent;
        [["mol", st.inUse.mol], ["obs", st.inUse.obs]].forEach(([kind, points]) => {
          points.forEach(([x, y]) => {
            const item = st.items.find(it => it.kind === kind && !it.inUse
                                             && Math.hypot(it.x - x, it.y - y) < SAME_NM);
            if (item) { item.inUse = true; return; }
            const c = document.createElementNS(SVG_NS, "circle");   // an edited point
            c.setAttribute("cx", x - x0);
            c.setAttribute("cy", y1 - y);
            c.setAttribute("r", st.r0 / st.zoom);
            c.setAttribute("class", `${kind} extra`);
            const title = document.createElementNS(SVG_NS, "title");
            title.textContent = `${kind === "mol" ? "mol_candidates" : "mol_obs"} (${fmt(x)}, ${fmt(y)}) nm, edited`;
            c.appendChild(title);
            extras.appendChild(c);
          });
        });
      }
      st.items.forEach(it => it.circle.classList.toggle("in-use", it.inUse));
      svg.classList.toggle("only-in-use", filtering());
      if (st.hover && !shown(st.hover)) setHover(null);
    }

    function setHover(item) {
      if (item === st.hover) return;
      if (st.hover) { st.hover.circle.classList.remove("hover"); st.hover.row.classList.remove("hover"); }
      st.hover = item;
      if (item) { item.circle.classList.add("hover"); item.row.classList.add("hover"); }
      svg.classList.toggle("over-item", !!item);
    }

    // Plain click: select only this item (or nothing). Ctrl/Cmd+click: add or remove it.
    function choose(item, multi) {
      if (multi) {
        if (!item) return;
        if (st.selected.has(item.key)) st.selected.delete(item.key); else st.selected.add(item.key);
      } else {
        st.selected.clear();
        if (item) st.selected.add(item.key);
      }
      if (item) item.row.scrollIntoView({ block: "nearest" });
      update(true);
    }

    // "all": select every item of this kind; "invert": flip each one. The other group is kept.
    function selectGroup(kind, how) {
      st.items.filter(it => it.kind === kind).forEach(it => {
        if (how === "all" || !st.selected.has(it.key)) st.selected.add(it.key);
        else st.selected.delete(it.key);
      });
      update(true);
    }

    // Which split the server uses as mol_candidates / mol_obs, and whether Apply would change it.
    function showInUse() {
      const inUse = st.appliedText || "detection";
      const pending = selectionKey() !== st.applied;
      inUseEl.textContent = pending ? `In use: ${inUse}. Click Apply to change.` : `In use: ${inUse}.`;
      inUseEl.classList.toggle("pending", pending);
    }

    function update(announce) {
      st.items.forEach(it => {
        const on = st.selected.has(it.key);
        it.circle.classList.toggle("selected", on);
        it.row.classList.toggle("selected", on);
        it.row.setAttribute("aria-selected", on ? "true" : "false");
      });
      const nm = selectedItems("mol").length, no = selectedItems("obs").length;
      countEl.textContent = `${nm} molecule(s), ${no} obstacle(s) selected`;
      meta.textContent = st.baseMeta + (st.selected.size ? ` | ${nm + no} selected` : "");
      showInUse();
      if (!announce) return;
      const sel = selectedItems();
      log(sel.length
        ? "Selected: " + sel.map(it => `${it.kind} #${it.idx} (${fmt(it.x)}, ${fmt(it.y)})`).join(", ")
        : "Selection cleared.");
    }

    // ---------- Events ----------
    // zoom.js: keep the circles the same size on screen at any zoom.
    frame.addEventListener("zoomchange", (evt) => {
      st.zoom = evt.detail.scale;
      st.items.forEach(it => it.circle.setAttribute("r", st.r0 / st.zoom));
      extras.querySelectorAll("circle").forEach(c => c.setAttribute("r", st.r0 / st.zoom));
    });
    svg.addEventListener("mousemove", (evt) => setHover(nearestItem(evt)));
    svg.addEventListener("mouseleave", () => setHover(null));
    svg.addEventListener("click", (evt) => choose(nearestItem(evt), evt.ctrlKey || evt.metaKey));
    box.querySelector(".pick-clear").addEventListener("click", () => choose(null, false));
    modeInputs.forEach(inp => inp.addEventListener("change", showInUse));
    onlyBox.addEventListener("change", showInUseCircles);
    useBtn.addEventListener("click", () => {
      const m = mode();
      if (m === "edited") {
        try {
          const c = parseList("mol_candidates"), o = parseList("mol_obs");
          st.sentKey = selectionKey();
          onApply(`Using the edited lists: ${c.length} mol_candidates, ${o.length} mol_obs`);
        } catch (err) { log(err.message, true); }
        return;
      }
      st.sentKey = selectionKey();
      if (m === "detected") { onApply("Using the detection as mol_candidates / mol_obs"); return; }
      const nm = selectedItems("mol").length, no = selectedItems("obs").length;
      onApply(`Using ${nm} selected molecule(s) as mol_candidates, ${no} selected obstacle(s) as mol_obs`);
    });

    const SOURCE_TEXT = { custom: "selection", detected: "detection", edited: "edited lists" };

    // ---------- API ----------
    return {
      setup,
      onApplied(msg) {
        st.appliedText = `${SOURCE_TEXT[msg.source] || msg.source} `
          + `(${msg.n_mol} mol_candidates, ${msg.n_obs} mol_obs)`;
        if (Array.isArray(msg.mol_candidates)) showList("mol_candidates", msg.mol_candidates);
        if (Array.isArray(msg.mol_obs)) showList("mol_obs", msg.mol_obs);
        // The boxes were just rewritten in the standard format: for edited lists, that text is now in use.
        st.applied = msg.source === "edited" && mode() === "edited" ? selectionKey() : st.sentKey;
        showInUse();
        // On the image: every detected item for the detection, else only what is in use.
        st.inUse = msg.source === "detected" || !Array.isArray(msg.mol_candidates) ? null
          : { mol: msg.mol_candidates, obs: Array.isArray(msg.mol_obs) ? msg.mol_obs : [] };
        onlyBox.checked = true;
        showInUseCircles();
      },
      params() {
        const m = mode(), sel = m === "selection";
        let edited = {};
        if (m === "edited") {
          try { edited = { mol_candidates: parseList("mol_candidates"), mol_obs: parseList("mol_obs") }; }
          catch { edited = {}; }   // invalid text: Apply reports it; other tasks just don't send lists
        }
        return {
          use: m,                                                               // "detected" | "selection" | "edited"
          ...edited,
          selected_molecules: selectedItems("mol").map(it => [it.x, it.y]),   // nm
          selected_obstacles: selectedItems("obs").map(it => [it.x, it.y]),
          selected_molecule_idx: sel ? selectedItems("mol").map(it => it.idx) : [],
          selected_obstacle_idx: sel ? selectedItems("obs").map(it => it.idx) : [],
          detected_counts: [st.items.filter(it => it.kind === "mol").length,
                            st.items.filter(it => it.kind === "obs").length],
        };
      },
      setBusy(running) { useBtn.disabled = running; },
    };
  }

  return { create };
})();
