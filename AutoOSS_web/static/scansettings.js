/* scansettings.js: the "Scan settings" choice shared by the pages that scan.
 *
 *   Preset           use scan_params_<name> from test_param.py (bias, setpoint,
 *                    speed, pixels, gain) on the frame currently set in Nanonis
 *   Keep Nanonis     scan with what is set in Nanonis now (nothing is changed)
 *
 * Markup (see scan_mode.html):
 *   <input type="radio" name="scan_settings" value="preset|current">
 *   <select id="scan_preset"></select>
 *   <p id="scanSettingsInfo"></p>
 * The page adds ScanSettings.params() to the parameters it sends; the backend
 * reads them in runner_common.prepare_scan. The default choice can be set in the
 * page's init.dat: "radios": {"scan_settings": "current"}, "values": {"scan_preset": "small"}.
 */
const ScanSettings = (() => {
  const select = document.getElementById("scan_preset");
  const info = document.getElementById("scanSettingsInfo");
  let presets = {};
  let wanted = select.value || select.dataset.default || "large";   // kept until the list arrives

  const mode = () => (document.querySelector('input[name="scan_settings"]:checked') || {}).value || "preset";

  const fmt = (p) => [
    p.Scan_bias !== undefined && `bias ${p.Scan_bias} V`,
    p.Scan_current !== undefined && `setpoint ${p.Scan_current} nA`,
    p.Scan_speed !== undefined && `speed ${p.Scan_speed} nm/s`,
    p.Scan_pixels !== undefined && `${p.Scan_pixels} px`,
  ].filter(Boolean).join(", ");

  function update() {
    const preset = mode() === "preset";
    select.disabled = !preset;
    select.closest(".field").hidden = !preset;
    if (!preset) {
      info.textContent = "Scans with the bias, setpoint, speed and pixels set in Nanonis now.";
    } else if (presets[select.value]) {
      info.textContent = fmt(presets[select.value]) + " (frame: as set in Nanonis).";
    } else {
      info.textContent = "";
    }
  }

  async function load() {
    try {
      const res = await fetch("api/scan_presets", { cache: "no-store" });
      if (!res.ok) throw new Error(res.status);
      const data = await res.json();
      presets = data.presets || {};
      const names = Object.keys(presets);
      if (!names.length) throw new Error("no presets");
      if (!names.includes(wanted)) wanted = names.includes(data.default) ? data.default : names[0];
      select.innerHTML = "";
      names.forEach((n) => select.add(new Option(n, n, false, n === wanted)));
    } catch (err) {
      // Server offline: keep the option from the HTML so the page still works.
      info.textContent = "Could not load the preset list from the server.";
    }
    update();
  }

  document.querySelectorAll('input[name="scan_settings"]').forEach((r) => r.addEventListener("change", update));
  select.addEventListener("change", () => { wanted = select.value; update(); });
  // init.dat may set the choice after this script ran.
  // (its value may name a preset that is not in the list yet, so take it from the file)
  document.addEventListener("autooss:defaultsloaded", (e) => {
    const v = e.detail && e.detail.values && e.detail.values.scan_preset;
    if (v !== undefined) wanted = String(Array.isArray(v) ? v[0] : v);
    if (presets[wanted]) select.value = wanted;
    update();
  });

  load();

  return {
    params: () => ({ scan_settings: mode(), scan_preset: select.value || wanted }),
  };
})();
