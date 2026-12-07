(() => {
  const script = document.currentScript;
  const initFile = script?.dataset.init;
  if (!initFile) return;

  const applyDefaults = async () => {
    try {
      const response = await fetch(initFile, { cache: "no-cache" });
      if (!response.ok) throw new Error(`Could not load ${initFile}: ${response.status}`);
      const defaults = await response.json();

      Object.entries(defaults.values || {}).forEach(([id, configuredValues]) => {
        const values = Array.isArray(configuredValues) ? configuredValues : [configuredValues];
        const controls = Array.from(document.querySelectorAll("[id]")).filter(control => control.id === id);
        controls.forEach((control, index) => {
          control.value = values[index] ?? values[0] ?? "";
        });
      });

      Object.entries(defaults.radios || {}).forEach(([name, value]) => {
        document.querySelectorAll('input[type="radio"]').forEach(radio => {
          if (radio.name === name) radio.checked = radio.value === String(value);
        });
      });

      document.dispatchEvent(new CustomEvent("autooss:defaultsloaded", { detail: defaults }));
    } catch (error) {
      console.warn("Using the form defaults from the HTML.", error);
    }
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", applyDefaults, { once: true });
  } else {
    applyDefaults();
  }
})();
