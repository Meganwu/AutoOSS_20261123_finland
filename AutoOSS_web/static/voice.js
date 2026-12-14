/* voice.js: push-to-talk voice commands for the module pages.
 *
 * Speech is turned into text by the browser (Web Speech API: Chrome or Edge,
 * needs internet; the page must be opened as http://localhost:... or https).
 * The text is then matched against the page's own word list:
 *
 *   fields   "set width to 30", "steps 20", "x min minus 100", "size 50 nm"
 *   toggles  checkboxes, e.g. "from the first region"
 *   actions  buttons, e.g. "scan", "detect", "stop"
 *
 * Several commands can be joined with "and" / "then" / commas:
 *   "width 30 and height 30 then scan and detect"
 * Field changes are applied first, then the actions run one after another
 * (each waits until its button is enabled again, i.e. the previous task ended).
 *
 * Safety rules:
 *   - "stop" (actions marked immediate) runs at once and clears queued actions.
 *   - Numbers outside a field's min/max are refused.
 *   - If any part of what was said is not understood or refused, no action runs.
 *   - Actions marked confirm wait for "confirm" (or the Confirm button), 10 s.
 *
 * Usage (see scan_mode.html):
 *   const voice = Voice.attach({ mount, log, fields: [...], toggles: [...], actions: [...] });
 *   voice.cancel();       // e.g. when the Stop button is clicked
 *   voice.taskFailed();   // when the backend reports an error
 *
 * Wake word: the "Moi moi" button next to Voice turns on hands-free mode. The page then
 * listens in the background (Finnish recogniser, cfg.wakeLang) and, on hearing "moi moi",
 * beeps and listens for one English command, exactly as if Voice had been clicked.
 * While an action waits for "confirm", it keeps listening for that instead.
 * The choice is remembered in this browser (localStorage). Override with
 * cfg.wakeRegex / cfg.wakeLang / cfg.wakeLabel.
 */
const Voice = (() => {

  /* ---------- Text normalisation ---------- */
  const SMALL = {
    zero: 0, one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9,
    ten: 10, eleven: 11, twelve: 12, thirteen: 13, fourteen: 14, fifteen: 15, sixteen: 16,
    seventeen: 17, eighteen: 18, nineteen: 19,
  };
  const TENS = { twenty: 20, thirty: 30, forty: 40, fifty: 50, sixty: 60, seventy: 70, eighty: 80, ninety: 90 };
  const isNumWord = (w) => w in SMALL || w in TENS || w === "hundred" || w === "thousand";

  // "two hundred and fifty" -> "250"; "twenty one" -> "21"; "two five" -> "2 5"
  function wordsToNumbers(text) {
    const toks = text.split(/\s+/).filter(Boolean);
    const out = [];
    let total = 0, group = 0, active = false;
    const flush = () => { if (active) out.push(String(total + group)); total = 0; group = 0; active = false; };

    for (let i = 0; i < toks.length; i++) {
      const w = toks[i], next = toks[i + 1];
      if (w in SMALL) {
        const v = SMALL[w];
        const fits = !active || group % 100 === 0 || (group % 10 === 0 && group % 100 >= 20 && v < 10);
        if (!fits) flush();
        group += v; active = true;
      } else if (w in TENS) {
        if (active && group % 100 !== 0) flush();
        group += TENS[w]; active = true;
      } else if (w === "hundred") {
        group = (active && group ? group : 1) * 100; active = true;
      } else if (w === "thousand") {
        total += (active && group ? group : 1) * 1000; group = 0; active = true;
      } else if (w === "a" && (next === "hundred" || next === "thousand")) {
        flush(); group = 1; active = true;
      } else if (w === "and" && active && next && isNumWord(next) && /hundred|thousand/.test(toks[i - 1])) {
        // "two hundred and fifty": part of the number
      } else {
        flush(); out.push(w);
      }
    }
    flush();
    return out.join(" ");
  }

  function normalize(text) {
    let t = String(text).toLowerCase()
      .replace(/[−–—]/g, "-")      // unicode minus / dashes
      .replace(/(\d),(?=\d{3}\b)/g, "$1")          // 1,000 -> 1000
      .replace(/([a-z])-(?=[a-z])/g, "$1 ")        // x-min -> x min
      .replace(/[^a-z0-9µå'.,;&\-\s]/g, " ")
      .replace(/([,;])/g, " $1 ")
      .replace(/\.(?=\s|$)/g, " ; ");              // sentence dots end a clause (decimals stay)
    t = wordsToNumbers(t);
    t = t.replace(/(\d+)\s+point\s+((?:\d\s+)*\d)\b/g, (m, a, b) => a + "." + b.replace(/\s+/g, ""));
    t = t.replace(/\b(?:minus|negative)\s+(?=\d)/g, "-");
    return t.replace(/\s+/g, " ").trim();
  }

  /* ---------- Parsing ---------- */
  const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
  const NUM = "(-?\\d+(?:\\.\\d+)?)";
  const UNIT = "(nanometers?|nanometres?|nm|nanos?|micrometers?|micrometres?|microns?|um|µm|angstroms?|å)(?![a-z])";
  const FILLER = "(?:\\s+(?:to|be|is|at|of|equals|as|the|=))*\\s*";
  // Words that carry no meaning in a command. Each page can add more with cfg.ignore
  // (e.g. "image"). Words that change the meaning ("don't", "not") are never ignored.
  const NOISE_WORDS = [
    "set", "change", "make", "put", "please", "the", "to", "be", "is", "at", "of", "with", "and", "then",
    "now", "ok", "okay", "a", "an", "it", "um", "uh", "go", "this", "that", "in", "on", "for", "new",
    "can", "could", "would", "will", "you", "i", "me", "us", "want", "like", "let's", "lets", "thanks", "thank",
  ];
  const noiseRegex = (extra = []) =>
    new RegExp(`\\b(?:${[...extra.map((w) => normalize(w)), ...NOISE_WORDS].map(esc).join("|")})\\b|[|.,;]`, "g");

  const unitFactor = (u) => !u ? 1 : /^(micro|um|µm)/.test(u) ? 1000 : /^(angstrom|å)/.test(u) ? 0.1 : 1;

  const BUILTINS = [
    { builtin: "confirm", names: ["confirm", "yes confirm", "go ahead", "do it"] },
    { builtin: "cancel",  names: ["cancel", "never mind", "no"] },
    { builtin: "help",    names: ["help", "what can i say", "list commands"] },
  ];

  // Names that contain "and" ("width and height") are protected from the clause split.
  const protect = (s) => s.replace(/ and /g, " & ");

  function byLongestName(items) {
    const list = [];
    items.forEach((item) => item.names.forEach((n) => list.push({ item, name: protect(normalize(n)) })));
    return list.sort((a, b) => b.name.length - a.name.length);
  }

  // Returns { sets, toggles, actions, unknown } for one utterance.
  function parse(text, cfg) {
    const fields = byLongestName(cfg.fields || []);
    const words = byLongestName([...(cfg.actions || []), ...BUILTINS]);
    const toggleWords = [];
    (cfg.toggles || []).forEach((tg) => {
      (tg.on || []).forEach((n) => toggleWords.push({ item: tg, state: true, name: protect(normalize(n)) }));
      (tg.off || []).forEach((n) => toggleWords.push({ item: tg, state: false, name: protect(normalize(n)) }));
    });
    toggleWords.sort((a, b) => b.name.length - a.name.length);

    const NOISE = noiseRegex(cfg.ignore);
    let t = normalize(text);
    fields.forEach((f) => { if (f.name.includes(" & ")) t = t.split(f.name.replace(/ & /g, " and ")).join(f.name); });

    const result = { text: t, sets: [], toggles: [], actions: [], unknown: [] };
    const clauses = t.split(/[,;]|\b(?:and then|after that|then|and|also)\b/).map((c) => c.trim()).filter(Boolean);

    clauses.forEach((clause) => {
      let c = ` ${clause} `;
      let matched = false;
      const cut = (m) => { c = c.slice(0, m.index) + " | " + c.slice(m.index + m[0].length); };

      // name then number ("width to 30 nm"), then number then name ("20 steps")
      const patterns = [
        (n) => new RegExp(`\\b${esc(n)}\\b${FILLER}${NUM}(?:\\s*${UNIT})?`),
        (n) => new RegExp(`${NUM}(?:\\s*${UNIT})?\\s+(?:of\\s+)?${esc(n)}\\b`),
      ];
      patterns.forEach((mk, order) => {
        fields.forEach(({ item, name }) => {
          let m;
          while ((m = mk(name).exec(c))) {
            const factor = item.unit === "nm" ? unitFactor(m[2]) : 1;
            result.sets.push({ field: item, value: +(parseFloat(m[1]) * factor).toFixed(6) });
            cut(m); matched = true;
          }
        });
      });

      toggleWords.forEach(({ item, state, name }) => {
        const m = new RegExp(`\\b${esc(name)}\\b`).exec(c);
        if (m) { result.toggles.push({ toggle: item, state }); cut(m); matched = true; }
      });

      const found = [];
      words.forEach(({ item, name }) => {
        let m;
        while ((m = new RegExp(`\\b${esc(name)}\\b`).exec(c))) { found.push({ item, at: m.index }); cut(m); }
      });
      found.sort((a, b) => a.at - b.at).forEach((f) => result.actions.push(f.item));
      if (found.length) matched = true;

      const rest = c.replace(NOISE, " ").trim();
      if (!matched || rest) result.unknown.push(matched ? rest : clause);
    });
    return result;
  }

  /* ---------- UI + execution ---------- */
  const MIC_SVG = '<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><rect x="9" y="3" width="6" height="11" rx="3"/><path d="M5 11a7 7 0 0 0 14 0M12 18v3"/></svg>';
  const CONFIRM_MS = 10000;

  function attach(cfg) {
    const log = (msg, err) => cfg.log("Voice: " + msg, err);
    const fmt = (f, v) => `${v}${f.unit ? " " + f.unit : ""}`;

    // --- UI ---
    const bar = document.createElement("div");
    bar.className = "voice-bar";
    bar.innerHTML = `<span class="voice-text" aria-live="polite"></span>
      <button type="button" class="btn-start btn-voice-confirm" hidden>Confirm</button>
      <button type="button" class="btn-voice" title="Speak a command (Alt+V)">${MIC_SVG}<span>Voice</span></button>
      <button type="button" class="btn-voice btn-wake" aria-pressed="false"></button>`;
    (cfg.mount || document.body).appendChild(bar);
    const micBtn = bar.querySelector(".btn-voice:not(.btn-wake)");
    const wakeBtn = bar.querySelector(".btn-wake");
    const confirmBtn = bar.querySelector(".btn-voice-confirm");
    const textEl = bar.querySelector(".voice-text");
    const showText = (s, interim = false) => { textEl.textContent = s; textEl.title = s; textEl.classList.toggle("interim", interim); };

    // --- Execution state ---
    let queueId = 0;              // bumped to cancel a waiting queue
    let pending = null;           // { list, timer } waiting for "confirm"
    let waiting = false;          // a queued action waits for the current task

    function clearPending(reason) {
      if (!pending) return;
      clearTimeout(pending.timer);
      pending = null;
      confirmBtn.hidden = true;
      if (reason) log(reason);
    }

    function cancel(reason) {
      queueId++;
      waiting = false;
      clearPending();
      if (reason) log(reason);
    }

    const btnOf = (a) => a.button && document.getElementById(a.button);
    const labelOf = (a) => a.label || (btnOf(a) && btnOf(a).textContent.trim()) || a.names[0];

    function runOne(a) {
      const btn = btnOf(a);
      if (btn) {
        if (btn.disabled) { log(`"${labelOf(a)}" is not available right now (a task is running).`, true); return false; }
        log(`${labelOf(a)}.`);
        btn.click();
        return true;
      }
      log(`${labelOf(a)}.`);
      return a.run() !== false;
    }

    function waitUntilReady(a, id) {
      return new Promise((resolve) => {
        const tick = () => {
          if (id !== queueId) return resolve(false);
          const btn = btnOf(a);
          if (!btn || !btn.disabled) return resolve(true);
          setTimeout(tick, 400);
        };
        setTimeout(tick, 400);
      });
    }

    async function runQueue(list, confirmed = false) {
      const id = ++queueId;
      for (let i = 0; i < list.length; i++) {
        const a = list[i];
        if (i > 0) {
          if (btnOf(a) && btnOf(a).disabled) log(`"${labelOf(a)}" will run when the current task ends.`);
          waiting = true;
          const ready = await waitUntilReady(a, id);
          if (id === queueId) waiting = false;
          if (!ready) return;
        }
        if (a.confirm && !(confirmed && i === 0)) {
          pending = { list: list.slice(i), timer: setTimeout(() => clearPending(`"${labelOf(a)}" not confirmed, cancelled.`), CONFIRM_MS) };
          confirmBtn.hidden = false;
          log(`Say "confirm" or click Confirm within ${CONFIRM_MS / 1000} s to run "${labelOf(a)}".`);
          return;
        }
        if (!runOne(a)) { queueId++; return; }
      }
    }

    function confirmPending() {
      if (!pending) { log("Nothing is waiting for confirmation."); return; }
      const list = pending.list;
      clearPending();
      runQueue(list, true);
    }
    confirmBtn.addEventListener("click", confirmPending);

    function help() {
      const acts = (cfg.actions || []).map((a) => `"${a.names[0]}"`).join(", ");
      const flds = (cfg.fields || []).map((f) => f.names[0]).join(", ");
      log(`Commands: ${acts}. Set a value with "set <name> to <number>": ${flds}. ` +
          `Join commands with "and" / "then", e.g. "width 30 and height 30 then scan".`);
    }

    function check(set) {
      const f = set.field, v = set.value;
      if (!Number.isFinite(v)) return "is not a number";
      if (f.integer && !Number.isInteger(v)) return "must be a whole number";
      if (f.min !== undefined && v < f.min) return `must be at least ${fmt(f, f.min)}`;
      if (f.max !== undefined && v > f.max) return `must be at most ${fmt(f, f.max)}`;
      return null;
    }

    function setInput(id, value) {
      const el = document.getElementById(id);
      if (!el) return;
      if (el.type === "checkbox") el.checked = value; else el.value = String(value);
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
      el.classList.remove("voice-set"); void el.offsetWidth; el.classList.add("voice-set");
      setTimeout(() => el.classList.remove("voice-set"), 1500);
    }

    function execute(r) {
      const builtins = r.actions.filter((a) => a.builtin);
      const actions = r.actions.filter((a) => !a.builtin);
      const urgent = actions.filter((a) => a.immediate);

      // 1. Stop first, no matter what else was said.
      if (urgent.length) {
        cancel();
        urgent.forEach(runOne);
        if (actions.length > urgent.length) log("Other actions in the same command were skipped after stop.");
      }

      // 2. Built-ins
      if (builtins.some((b) => b.builtin === "help")) help();
      if (builtins.some((b) => b.builtin === "cancel")) {
        if (pending) clearPending("Cancelled."); else cancel("Queued actions cleared.");
      }
      if (builtins.some((b) => b.builtin === "confirm")) confirmPending();
      else if (pending && (r.sets.length || actions.length)) clearPending("Confirmation cancelled by a new command.");

      // 3. Check everything before changing anything
      const problems = r.unknown.map((u) => `did not understand "${u}"`);
      r.sets.forEach((s) => { const e = check(s); if (e) problems.push(`${s.field.label || s.field.names[0]} ${e} (heard ${fmt(s.field, s.value)})`); });

      if (problems.length) {
        log(problems.join("; ") + (r.sets.length || actions.length ? ". Nothing was changed or started." : "."), true);
        return;
      }

      // 4. Fields and checkboxes
      r.sets.forEach((s) => {
        const f = s.field;
        const values = f.values ? f.values(s.value) : f.ids.map(() => s.value);
        f.ids.forEach((id, i) => setInput(id, values[i]));
        log(`${f.label || f.names[0]} = ${fmt(f, s.value)}.`);
      });
      r.toggles.forEach(({ toggle, state }) => {
        setInput(toggle.id, state);
        log(`${toggle.label || toggle.id}: ${state ? "on" : "off"}.`);
      });

      // 5. Actions, one after another
      const rest = actions.filter((a) => !a.immediate);
      if (rest.length && !urgent.length) runQueue(rest);
    }

    function handleAlternatives(alts) {
      // Use the first transcript that is fully understood; else the first one that matched anything.
      const parsed = alts.map((a) => ({ alt: a, r: parse(a, cfg) }));
      const ok = parsed.find((p) => !p.r.unknown.length)
        || parsed.find((p) => p.r.sets.length || p.r.actions.length || p.r.toggles.length)
        || parsed[0];
      showText(`"${ok.alt}"`);
      log(`heard "${ok.alt}"`);
      execute(ok.r);
    }

    // --- Speech recognition ---
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    let rec = null, listening = false;

    if (!SR) {
      micBtn.disabled = true;
      micBtn.title = "Voice commands need Chrome or Edge.";
    } else if (!window.isSecureContext) {
      micBtn.disabled = true;
      micBtn.title = "Open the page as http://localhost:8000 (or https) to use voice commands.";
    } else {
      rec = new SR();
      rec.lang = cfg.lang || "en-US";
      rec.continuous = false;
      rec.interimResults = true;
      rec.maxAlternatives = 3;

      rec.onstart = () => { listening = true; micBtn.classList.add("listening"); showText("Listening...", true); };
      rec.onend = () => {
        listening = false; micBtn.classList.remove("listening");
        if (textEl.classList.contains("interim")) showText("");
        // Hands-free: listen again while something waits for "confirm", else go back to the wake word.
        if (wakeOn) setTimeout(() => (pending ? startCommand() : startWake()), 250);
      };
      rec.onerror = (e) => {
        const why = {
          "not-allowed": "microphone permission was refused (allow it in the address bar).",
          "service-not-allowed": "speech service is not allowed in this browser.",
          "network": "speech recognition needs an internet connection.",
          "audio-capture": "no microphone found.",
          "no-speech": "nothing heard.",
          "aborted": null,
        }[e.error];
        if (why !== null) log(why || `speech error (${e.error}).`, e.error !== "no-speech");
      };
      rec.onresult = (e) => {
        const res = e.results[e.results.length - 1];
        if (!res.isFinal) { showText(res[0].transcript, true); return; }
        handleAlternatives(Array.from(res, (alt) => alt.transcript));
      };
    }

    // Only one recogniser can use the microphone: stop the wake listener first.
    let commandAfterWake = false;
    function startCommand() {
      if (!rec || listening) return;
      if (wakeRunning) { commandAfterWake = true; wakeRec.abort(); return; }
      try { rec.start(); } catch (err) { /* already starting */ }
    }

    function toggleListening() {
      if (!rec) { log(micBtn.title, true); return; }
      if (listening) rec.stop();
      else startCommand();
    }

    // --- Wake word ("Moi moi") ---
    const WAKE_RE = cfg.wakeRegex ||
      /\b(?:moi|moy|moj|moe|mooi|moikka)\b[\s,.!-]*\b(?:moi|moy|moj|moe|mooi|moikka)\b/i;
    const WAKE_LABEL = cfg.wakeLabel || "Moi moi";
    const WAKE_KEY = "autooss.voice.wake";
    let wakeRec = null, wakeOn = false, wakeRunning = false, wakeError = null;

    wakeBtn.textContent = WAKE_LABEL;
    wakeBtn.title = `Hands-free: say "${WAKE_LABEL}", wait for the beep, then speak a command. Click to turn on or off.`;

    function beep() {
      try {
        const ctx = new (window.AudioContext || window.webkitAudioContext)();
        const osc = ctx.createOscillator(), gain = ctx.createGain();
        osc.frequency.value = 880; gain.gain.value = 0.08;
        osc.connect(gain); gain.connect(ctx.destination);
        osc.start(); osc.stop(ctx.currentTime + 0.12);
        osc.onended = () => ctx.close();
      } catch (err) { /* no sound: the text still shows */ }
    }

    function startWake() {
      if (!wakeOn || listening || wakeRunning || document.hidden) return;
      try { wakeRec.start(); } catch (err) { /* already starting */ }
    }

    function setWake(on, quiet = false) {
      wakeOn = on;
      wakeBtn.setAttribute("aria-pressed", String(on));
      wakeBtn.classList.toggle("wake-on", on);
      try { localStorage.setItem(WAKE_KEY, on ? "1" : "0"); } catch (err) { /* private mode */ }
      if (on) { wakeError = null; startWake(); if (!quiet) log(`hands-free on: say "${WAKE_LABEL}" before a command.`); }
      else { if (wakeRunning) wakeRec.abort(); if (!quiet) log("hands-free off."); }
    }

    if (rec) {
      wakeRec = new SR();
      wakeRec.lang = cfg.wakeLang || "fi-FI";   // "moi moi" is Finnish; the command itself is heard in English
      wakeRec.continuous = true;
      wakeRec.interimResults = true;            // react while the words are still being spoken
      wakeRec.maxAlternatives = 3;

      wakeRec.onstart = () => { wakeRunning = true; wakeError = null; wakeBtn.classList.add("wake-live"); };
      wakeRec.onresult = (e) => {
        for (let i = e.resultIndex; i < e.results.length; i++) {
          if (Array.from(e.results[i]).some((alt) => WAKE_RE.test(alt.transcript))) {
            commandAfterWake = true;
            showText(`${WAKE_LABEL}! Listening...`, true);
            beep();
            wakeRec.abort();
            return;
          }
        }
      };
      wakeRec.onerror = (e) => {
        wakeError = e.error;
        if (["not-allowed", "service-not-allowed", "audio-capture"].includes(e.error)) {
          setWake(false, true);
          log(`hands-free turned off: ${e.error === "audio-capture" ? "no microphone found" : "microphone permission was refused"}. ` +
              `Click "${WAKE_LABEL}" to try again.`, true);
        }
      };
      wakeRec.onend = () => {
        wakeRunning = false; wakeBtn.classList.remove("wake-live");
        if (commandAfterWake) {
          commandAfterWake = false;
          try { rec.start(); } catch (err) { /* already starting */ }
          return;
        }
        // Chrome ends continuous recognition after a while or on silence: restart (slower after errors).
        if (wakeOn) setTimeout(startWake, wakeError && wakeError !== "no-speech" ? 3000 : 250);
      };

      wakeBtn.addEventListener("click", () => setWake(!wakeOn));
      document.addEventListener("visibilitychange", () => { if (!document.hidden) startWake(); });
      let saved = null;
      try { saved = localStorage.getItem(WAKE_KEY); } catch (err) { /* private mode */ }
      if (saved === "1") setWake(true, true);
    } else {
      wakeBtn.disabled = true;
      wakeBtn.title = micBtn.title;
    }
    micBtn.addEventListener("click", toggleListening);
    document.addEventListener("keydown", (e) => {
      if (e.altKey && e.code === "KeyV" && !e.repeat) { e.preventDefault(); toggleListening(); }
    });

    return {
      cancel: () => cancel(),
      taskFailed: () => { if (waiting || pending) cancel("Queued actions cancelled because the task failed."); },
      run: (text) => handleAlternatives([text]),   // typed commands / testing
    };
  }

  return { attach, parse, normalize };
})();

if (typeof module !== "undefined") module.exports = Voice;
