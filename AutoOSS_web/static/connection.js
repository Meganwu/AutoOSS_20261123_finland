// Nanonis connection: a status badge in the nav bar of every page, and the
// Connect panel on the Dashboard (any element with id="connectPanel").
(() => {
  const POLL_MS = 5000;
  let last = null;

  const el = (tag, cls, text) => {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  };

  // ---------- Nav badge ----------
  function ensureBadge() {
    let badge = document.getElementById("nanonisBadge");
    if (badge) return badge;
    const nav = document.querySelector(".site-nav");
    if (!nav) return null;
    badge = el("a", "nanonis-badge");
    badge.id = "nanonisBadge";
    badge.href = "main.html#connect";
    badge.append(el("span", "status-dot"), el("span", "nanonis-badge-text", "Nanonis: ..."));
    nav.appendChild(badge);
    return badge;
  }

  function renderBadge(state) {
    const badge = ensureBadge();
    if (!badge) return;
    const text = badge.querySelector(".nanonis-badge-text");
    if (!state) {
      badge.className = "nanonis-badge";
      text.textContent = "Server offline";
      badge.title = "The AutoOSS server is not responding.";
    } else if (state.connected) {
      badge.className = "nanonis-badge connected";
      text.textContent = `Nanonis ${state.ip}:${state.port}`;
      badge.title = `Connected since ${state.connected_at} (version ${state.version})`;
    } else {
      badge.className = "nanonis-badge";
      text.textContent = "Nanonis: not connected";
      badge.title = "Click to connect on the Dashboard.";
    }
  }

  // ---------- Dashboard Connect panel ----------
  const panel = () => document.getElementById("connectPanel");
  const field = (id) => document.getElementById(id);
  let formFilled = false;

  function setMessage(text, kind = "") {
    const msg = field("connMessage");
    if (!msg) return;
    msg.textContent = text;
    msg.className = "conn-message" + (kind ? " " + kind : "");
  }

  function renderPanel(state) {
    if (!panel()) return;
    const connected = !!(state && state.connected);
    const working = panel().dataset.working === "1";
    if (state && !formFilled) {             // fill the form once from the saved settings
      const s = state.settings || {};
      field("connIp").value = s.ip ?? "";
      field("connPort").value = s.port ?? 6501;
      field("connVersion").value = s.version ?? "";
      field("connDataDir").value = s.data_directory ?? "";
      field("connNanonisDir").value = s.main_nanonis_directory ?? "";
      formFilled = true;
    }
    ["connIp", "connPort", "connVersion"].forEach(id => field(id).disabled = connected || working);
    // The folders can change while connected (Save folders).
    ["connNanonisDir", "connDataDir"].forEach(id => field(id).disabled = !state || working);
    panel().querySelectorAll(".btn-browse").forEach(b => b.disabled = !state || working);
    field("connSaveFoldersBtn").disabled = !state || working;
    field("connConnectBtn").disabled = !state || connected || working;
    field("connDisconnectBtn").disabled = !connected || working;
    if (working) return;
    if (!state) setMessage("The AutoOSS server is not responding.", "error");
    else if (connected) {
      const busy = state.busy && state.busy.length ? ` Running: ${state.busy.join(", ")}.` : "";
      setMessage(`Connected to ${state.ip}:${state.port} (version ${state.version}) since ${state.connected_at}.${busy}`, "ok");
    } else if (state.last_error) setMessage(`Not connected. Last attempt failed: ${state.last_error}`, "error");
    else setMessage("Not connected. Enter the Nanonis PC's address and click Connect.");
  }

  async function post(url, body) {
    const res = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: body ? JSON.stringify(body) : undefined,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw new Error(data.detail || `${res.status} ${res.statusText}`);
    return data;
  }

  async function doAction(fn, busyText) {
    panel().dataset.working = "1";
    renderPanel(last);
    setMessage(busyText);
    try {
      last = await fn();
      panel().dataset.working = "";
      render(last);
    } catch (err) {
      panel().dataset.working = "";
      await refresh();
      setMessage(err.message, "error");
    }
  }

  function setupPanel() {
    if (!panel()) return;
    panel().addEventListener("submit", (evt) => {
      evt.preventDefault();
      const body = {
        ip: field("connIp").value.trim(),
        port: parseInt(field("connPort").value, 10),
        version: parseInt(field("connVersion").value, 10),
        data_directory: field("connDataDir").value.trim(),
        main_nanonis_directory: field("connNanonisDir").value.trim(),
      };
      if (!body.ip) { setMessage("Enter the IP address of the Nanonis PC.", "error"); return; }
      if (!Number.isInteger(body.port) || !Number.isInteger(body.version)) {
        setMessage("Port and version must be whole numbers.", "error"); return;
      }
      doAction(() => post("api/connect", body), `Connecting to ${body.ip}:${body.port}...`);
    });
    field("connDisconnectBtn").addEventListener("click", () =>
      doAction(() => post("api/disconnect"), "Disconnecting..."));
    field("connSaveFoldersBtn").addEventListener("click", saveFolders);
    panel().querySelectorAll(".btn-browse").forEach(b => b.addEventListener("click", () =>
      openPicker(field(b.dataset.browse), b.dataset.title)));
    ["connNanonisDir", "connDataDir"].forEach(id => field(id).addEventListener("keydown", (evt) => {
      if (evt.key === "Enter") { evt.preventDefault(); saveFolders(); }   // not Connect
    }));
  }

  async function saveFolders() {
    const body = {
      main_nanonis_directory: field("connNanonisDir").value.trim(),
      data_directory: field("connDataDir").value.trim(),
    };
    if (!body.main_nanonis_directory || !body.data_directory) {
      setMessage("Enter both the Nanonis folder and the Results folder.", "error"); return;
    }
    panel().dataset.working = "1";
    renderPanel(last);
    setMessage("Saving folders...");
    try {
      const data = await post("api/folders", body);
      panel().dataset.working = "";
      last = data;
      render(last);
      const missing = data.missing || [];
      setMessage(missing.length
        ? `Folders saved, but not found on this PC: ${missing.join("; ")}. Check the path or the network drive.`
        : "Folders saved. The next routine uses them.", missing.length ? "error" : "ok");
    } catch (err) {
      panel().dataset.working = "";
      await refresh();
      setMessage(err.message, "error");
    }
  }

  // ---------- Folder picker (Browse...) ----------
  // Lists the folders on the PC where the AutoOSS server runs (the PC that reads
  // and writes them). "Select this folder" fills the box and saves both folders.
  let picker = null;

  function buildPicker() {
    const m = el("div", "dir-modal");
    m.hidden = true;
    m.innerHTML = `
      <div class="dir-dialog" role="dialog" aria-modal="true" aria-labelledby="dirTitle">
        <div class="dir-head"><h3 id="dirTitle">Choose a folder</h3>
          <button type="button" class="dir-x" aria-label="Close">&times;</button></div>
        <div class="dir-bar">
          <button type="button" class="dir-up" title="Parent folder">&uarr; Up</button>
          <input type="text" class="dir-path" spellcheck="false" aria-label="Folder path" placeholder="Type or paste a path, then Enter">
          <button type="button" class="dir-go">Go</button>
        </div>
        <div class="dir-drives" aria-label="Drives"></div>
        <ul class="dir-list" role="listbox" aria-label="Folders"></ul>
        <p class="dir-info" role="status"></p>
        <div class="dir-foot">
          <button type="button" class="dir-cancel">Cancel</button>
          <button type="button" class="btn-start dir-select">Select this folder</button>
        </div>
      </div>`;
    document.body.appendChild(m);
    const q = (s) => m.querySelector(s);
    const p = { modal: m, target: null, cur: "", parent: null,
      path: q(".dir-path"), list: q(".dir-list"), drives: q(".dir-drives"), info: q(".dir-info"),
      title: q("#dirTitle"), select: q(".dir-select"), up: q(".dir-up") };

    const close = () => { m.hidden = true; if (p.target) p.target.focus(); };
    q(".dir-x").addEventListener("click", close);
    q(".dir-cancel").addEventListener("click", close);
    m.addEventListener("click", (evt) => { if (evt.target === m) close(); });
    m.addEventListener("keydown", (evt) => { if (evt.key === "Escape") { evt.preventDefault(); close(); } });
    q(".dir-go").addEventListener("click", () => load(p.path.value.trim()));
    p.path.addEventListener("keydown", (evt) => {
      if (evt.key === "Enter") { evt.preventDefault(); load(p.path.value.trim()); }
    });
    p.up.addEventListener("click", () => { if (p.parent !== null) load(p.parent); });
    p.select.addEventListener("click", () => {
      if (!p.cur) return;
      p.target.value = p.cur;
      m.hidden = true;
      saveFolders();
    });

    function row(text, cls, onOpen) {
      const li = el("li", cls, text);
      li.tabIndex = 0;
      li.title = text;
      li.addEventListener("click", onOpen);
      li.addEventListener("keydown", (evt) => { if (evt.key === "Enter") { evt.preventDefault(); onOpen(); } });
      return li;
    }

    async function load(path) {
      p.info.className = "dir-info";
      p.info.textContent = "Loading...";
      let data;
      try {
        const res = await fetch("api/browse?path=" + encodeURIComponent(path || ""), { cache: "no-store" });
        data = await res.json().catch(() => ({}));
        if (!res.ok) throw new Error(data.detail || `${res.status} ${res.statusText}`);
      } catch (err) {
        p.info.className = "dir-info error";
        p.info.textContent = err.message;
        if (!p.cur && path) load("");   // a bad start path: show the drives instead
        return;
      }
      p.cur = data.path;
      p.parent = data.parent;
      p.path.value = data.path;
      p.up.disabled = data.parent === null;
      p.select.disabled = !data.path;
      p.drives.replaceChildren(...(data.drives || []).map(d => {
        const b = el("button", "", d);
        b.type = "button";
        b.addEventListener("click", () => load(d));
        return b;
      }));
      const items = [];
      if (!data.path) {
        (data.drives || []).forEach(d => items.push(row(d, "", () => load(d))));
      } else {
        const sep = data.path.endsWith("\\") || data.path.endsWith("/") ? "" : (data.path.includes("\\") ? "\\" : "/");
        data.dirs.forEach(name => items.push(row(name, "", () => load(data.path + sep + name))));
        if (!data.dirs.length) items.push(el("li", "empty", "No subfolders."));
      }
      p.list.replaceChildren(...items);
      p.list.scrollTop = 0;
      p.info.textContent = !data.path ? "Choose a drive."
        : `${data.dirs.length} folder(s)${data.more ? ` (+${data.more} not shown)` : ""}, ${data.files} file(s) here.`
          + " Double-check, then click Select this folder.";
    }
    p.load = load;
    return p;
  }

  function openPicker(target, title) {
    if (!picker) picker = buildPicker();
    picker.target = target;
    picker.title.textContent = title || "Choose a folder";
    picker.cur = "";
    picker.list.replaceChildren();
    picker.modal.hidden = false;
    picker.load(target.value.trim());   // start at the folder in the box (or the drives)
    picker.path.focus();
  }

  // ---------- Polling ----------
  function render(state) { renderBadge(state); renderPanel(state); }

  async function refresh() {
    try {
      const res = await fetch("api/connection", { cache: "no-store" });
      last = res.ok ? await res.json() : null;
    } catch { last = null; }
    render(last);
  }

  function start() {
    setupPanel();
    refresh();
    setInterval(refresh, POLL_MS);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start, { once: true });
  else start();
})();
