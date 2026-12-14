/* Restaure les couleurs avant le premier rendu pour éviter tout flash. */
(() => {
  "use strict";

  const PRESETS = {
    violet: ["#8b5cf6", "#22d3ee"],
    azure: ["#38bdf8", "#818cf8"],
    rose: ["#fb7185", "#a78bfa"],
    lime: ["#a3e635", "#22d3ee"],
  };
  const HEX = /^#[0-9a-f]{6}$/i;

  function rgb(hex) {
    return [
      parseInt(hex.slice(1, 3), 16),
      parseInt(hex.slice(3, 5), 16),
      parseInt(hex.slice(5, 7), 16),
    ].join(", ");
  }

  function apply(accent, accent2) {
    if (!HEX.test(accent)) accent = PRESETS.violet[0];
    if (!HEX.test(accent2)) accent2 = PRESETS.violet[1];
    const root = document.documentElement;
    root.style.setProperty("--accent", accent);
    root.style.setProperty("--accent-2", accent2);
    root.style.setProperty("--accent-rgb", rgb(accent));
    root.style.setProperty("--accent-2-rgb", rgb(accent2));
  }

  try {
    const raw = localStorage.getItem("omni-theme");
    if (raw) {
      const theme = JSON.parse(raw);
      if (theme && typeof theme === "object") {
        apply(theme.accent, theme.accent2);
        if (typeof theme.active === "string" && theme.active) {
          document.documentElement.dataset.accent = theme.active;
        }
        return;
      }
    }

    const saved = localStorage.getItem("omni-accent");
    if (saved && PRESETS[saved]) {
      document.documentElement.dataset.accent = saved;
      apply(PRESETS[saved][0], PRESETS[saved][1]);
    }
  } catch (error) {
    /* stockage indisponible */
  }
})();
