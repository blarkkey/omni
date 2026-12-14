/* OMNI — Universal Launcher */
(() => {
  "use strict";

  const TOKEN = (document.querySelector('meta[name="omni-token"]') || {}).content || "";
  const ACCENT_PRESETS = {
    violet: ["#8b5cf6", "#22d3ee"],
    azure: ["#38bdf8", "#818cf8"],
    rose: ["#fb7185", "#a78bfa"],
    lime: ["#a3e635", "#22d3ee"],
  };
  const PRESET_LABELS = { violet: "Violet", azure: "Azur", rose: "Rose", lime: "Lime" };
  const SERVICE_CONNECTIONS = {
    web_crunchyroll: "crunchyroll",
    web_spotify: "spotify",
    web_youtube: "youtube",
  };
  const CONNECTION_META = {
    crunchyroll: { label: "Crunchyroll", glyph: "monitor", color: "#f47521" },
    spotify: { label: "Spotify", glyph: "music", color: "#1db954" },
    youtube: { label: "YouTube", glyph: "play", color: "#ff0033" },
    steam: { label: "Steam", glyph: "gamepad", color: "#66c0f4" },
    epicgames: { label: "Epic Games", glyph: "gamepad", color: "#b9b6ff" },
    riotgames: { label: "Riot Games", glyph: "gamepad", color: "#d32936" },
    leagueoflegends: { label: "League of Legends", glyph: "gamepad", color: "#c8aa6e" },
    battlenet: { label: "Battle.net", glyph: "gamepad", color: "#148eff" },
    playstation: { label: "PlayStation", glyph: "gamepad", color: "#0070d1" },
    xbox: { label: "Xbox", glyph: "gamepad", color: "#107c10" },
    nintendo: { label: "Nintendo", glyph: "gamepad", color: "#e60012" },
    twitch: { label: "Twitch", glyph: "monitor", color: "#9146ff" },
    github: { label: "GitHub", glyph: "link", color: "#c9d1d9" },
    reddit: { label: "Reddit", glyph: "link", color: "#ff4500" },
    twitter: { label: "X", glyph: "link", color: "#e7e9ea" },
    x: { label: "X", glyph: "link", color: "#e7e9ea" },
    instagram: { label: "Instagram", glyph: "link", color: "#e1306c" },
    tiktok: { label: "TikTok", glyph: "link", color: "#25f4ee" },
    facebook: { label: "Facebook", glyph: "link", color: "#1877f2" },
    soundcloud: { label: "SoundCloud", glyph: "music", color: "#ff5500" },
  };
  const VIEWS = ["home", "games", "apps", "web", "accounts", "friends", "favorites"];
  const mq = (window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)")) || { matches: false };

  const els = {};
  let state = null;
  let view = "home";
  let sourceFilter = "all";
  let query = "";
  let heroIndex = 0;
  let heroTimer = null;
  let heroPaused = false;
  let quitting = false;
  let backgroundSettings = null;
  let wallpaperTimer = null;
  let wallpaperIndex = 0;
  let wallpaperKey = "";
  let wallpaperFlip = false;
  let backgroundSaveTimer = null;
  let appliedThemeSignature = "";
  let discordSetupOpen = false;
  let discordPollTimer = null;
  let discordPollUntil = 0;
  let socialRefreshing = false;
  let socialTimer = null;
  const launching = new Set();

  /* ------------------------------------------------------------------ */
  /*  Utilitaires                                                       */
  /* ------------------------------------------------------------------ */

  function $(selector, root) {
    return (root || document).querySelector(selector);
  }

  function $$(selector, root) {
    return Array.from((root || document).querySelectorAll(selector));
  }

  const ESCAPES = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };

  function esc(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, (ch) => ESCAPES[ch]);
  }

  function icon(name, className) {
    return '<svg class="' + (className || "ic") + '" aria-hidden="true"><use href="#i-' + name + '"></use></svg>';
  }

  function safeColor(value) {
    return /^#[0-9a-f]{3,8}$/i.test(String(value || "")) ? String(value) : "#8b5cf6";
  }

  function norm(value) {
    return String(value == null ? "" : value)
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();
  }

  function initials(value) {
    const parts = String(value || "?")
      .replace(/[^\p{L}\p{N} ]/gu, " ")
      .trim()
      .split(/\s+/)
      .filter(Boolean);
    if (!parts.length) return "?";
    if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
    return (parts[0].charAt(0) + parts[1].charAt(0)).toUpperCase();
  }

  function sizeLabel(bytes) {
    const value = Number(bytes) || 0;
    if (value <= 0) return "";
    const gb = value / 1073741824;
    if (gb >= 1024) {
      return (gb / 1024).toFixed(1).replace(".", ",") + " To";
    }
    if (gb >= 100) return Math.round(gb) + " Go";
    if (gb >= 1) return gb.toFixed(1).replace(".", ",") + " Go";
    const mb = value / 1048576;
    return Math.max(1, Math.round(mb)) + " Mo";
  }

  function sourceKey(app) {
    const source = norm(app && app.source);
    if (source.includes("steam")) return "steam";
    if (source.includes("epic")) return "epic";
    return "other";
  }

  function findApp(id) {
    return state ? state.apps.find((app) => app.id === id) || null : null;
  }

  function basename(path) {
    const pieces = String(path || "").split(/[\\/]/);
    return pieces[pieces.length - 1] || String(path || "");
  }

  function filenameStem(path) {
    return basename(path)
      .replace(/\.[^.]+$/, "")
      .replace(/[._-]+/g, " ")
      .replace(/\s+/g, " ")
      .trim();
  }

  function iconURL(app) {
    return app && app.icon ? app.icon : "/api/icon/" + encodeURIComponent((app && app.id) || "");
  }

  function artURL(app, kind) {
    if (!app || !app.steamId) return "";
    return "/api/art/" + encodeURIComponent(app.steamId) + "/" + kind;
  }

  function matches(app, needle) {
    const haystack = norm(app.name + " " + app.source + " " + (app.sub || ""));
    return haystack.includes(needle);
  }

  function connectionMeta(type) {
    const key = String(type || "").toLowerCase();
    return CONNECTION_META[key] || { label: key || "Compte lié", glyph: "link", color: "#94a3b8" };
  }

  function discordState() {
    const accounts = (state && state.accounts) || {};
    return accounts.discord || {
      configured: false,
      connected: false,
      clientId: "",
      builtIn: false,
      redirectUri: "",
      user: null,
      connections: [],
      fetchedAt: 0,
      expiresAt: 0,
      warning: "",
    };
  }

  function discordDisplayName(discord) {
    const user = discord && discord.user;
    return String((user && (user.displayName || user.username)) || "Ton compte Discord");
  }

  /* ------------------------------------------------------------------ */
  /*  Réseau et état                                                    */
  /* ------------------------------------------------------------------ */

  async function api(path, body) {
    const options = body === undefined
      ? { method: "GET", headers: { "Accept": "application/json" } }
      : {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "Accept": "application/json",
          "X-Omni-Token": TOKEN,
        },
        body: JSON.stringify(body),
      };

    let response;
    try {
      response = await fetch(path, options);
    } catch (error) {
      throw new Error("Le serveur local ne répond pas. Vérifie qu'OMNI est toujours ouvert.");
    }

    let data = {};
    try {
      data = await response.json();
    } catch (error) {
      data = {};
    }

    if (!response.ok || data.ok === false) {
      const error = new Error(data.error || "Une erreur inattendue est survenue.");
      error.state = data.state || null;
      throw error;
    }
    return data;
  }

  function applyState(next) {
    if (!next || !Array.isArray(next.apps)) return;
    state = next;
    if (state.accounts && state.accounts.discord && state.accounts.discord.connected) {
      discordSetupOpen = false;
    }
    applyTheme(next.theme);
    applyBackground(next.background);
    heroIndex = state.featured.length ? heroIndex % state.featured.length : 0;
    const wasGated = document.body.classList.contains("is-gated");
    renderAll();
    renderOnboarding();
    if (wasGated && state.onboarding && !state.onboarding.required) {
      setTimeout(() => refreshSocial(true), 1500);
    }
  }

  function setBusy(element, busy) {
    if (!element) return;
    element.classList.toggle("is-spinning", Boolean(busy));
    element.classList.toggle("is-busy", Boolean(busy));
    element.disabled = Boolean(busy);
  }

  /* ------------------------------------------------------------------ */
  /*  Notifications                                                     */
  /* ------------------------------------------------------------------ */

  function toast(title, message, kind, action, duration) {
    if (!els.toasts) return;
    const style = kind || "info";
    const delay = Math.max(1600, Number(duration) || 4400);
    const node = document.createElement("div");
    node.className = "toast is-" + style;
    node.setAttribute("role", style === "error" ? "alert" : "status");
    const iconName = style === "success" ? "check" : style === "error" ? "alert" : "sparkles";
    node.innerHTML =
      '<div class="toast-icon">' + icon(iconName) + "</div>" +
      '<div class="toast-body"><strong></strong>' +
      (message ? "<p></p>" : "") +
      (action ? '<button type="button" class="toast-action"></button>' : "") +
      "</div>" +
      '<span class="toast-progress" style="animation-duration:' + delay + 'ms"></span>';

    $("strong", node).textContent = title;
    if (message) $("p", node).textContent = message;

    let timer = null;
    let remaining = delay;
    let started = Date.now();
    let closed = false;

    const dismiss = () => {
      if (closed) return;
      closed = true;
      clearTimeout(timer);
      node.classList.add("is-leaving");
      setTimeout(() => node.remove(), 280);
    };

    if (action) {
      const button = $(".toast-action", node);
      button.textContent = action.label;
      button.addEventListener("click", () => {
        dismiss();
        try {
          action.onClick();
        } catch (error) {
          /* ignore */
        }
      });
    }

    const schedule = () => {
      started = Date.now();
      timer = setTimeout(dismiss, Math.max(600, remaining));
    };

    node.addEventListener("mouseenter", () => {
      clearTimeout(timer);
      remaining -= Date.now() - started;
    });
    node.addEventListener("mouseleave", () => {
      if (remaining > 700) schedule();
      else dismiss();
    });

    els.toasts.appendChild(node);
    while (els.toasts.children.length > 4) {
      const first = els.toasts.firstElementChild;
      if (!first) break;
      first.remove();
    }
    schedule();
  }

  /* ------------------------------------------------------------------ */
  /*  Images                                                            */
  /* ------------------------------------------------------------------ */

  function hydrateImages(root) {
    const scope = root || document;
    $$("img[data-icon]", scope).forEach((image) => {
      if (image.dataset.hydrating === "1" || image.dataset.hydrated === "1") return;
      image.dataset.hydrating = "1";
      const reveal = () => {
        image.classList.add("is-loaded");
      };
      image.addEventListener("load", reveal, { once: true });
      image.addEventListener("error", () => {
        image.style.display = "none";
        image.removeAttribute("src");
      }, { once: true });
      image.src = image.dataset.icon;
      image.dataset.hydrated = "1";
      if (image.complete && image.naturalWidth > 0) reveal();
    });

    $$("img[data-media]", scope).forEach((image) => {
      if (image.dataset.hydrating === "1" || image.dataset.hydrated === "1") return;
      image.dataset.hydrating = "1";
      const reveal = () => {
        image.classList.add("is-loaded");
      };
      image.addEventListener("load", reveal, { once: true });
      image.addEventListener("error", () => {
        image.style.display = "none";
        image.removeAttribute("src");
      }, { once: true });
      image.src = image.dataset.media;
      image.dataset.hydrated = "1";
      if (image.complete && image.naturalWidth > 0) reveal();
    });
  }

  /* ------------------------------------------------------------------ */
  /*  Horloge, accent, chrome                                           */
  /* ------------------------------------------------------------------ */

  const timeFormat = new Intl.DateTimeFormat("fr-FR", { hour: "2-digit", minute: "2-digit" });
  const dateFormat = new Intl.DateTimeFormat("fr-FR", { weekday: "short", day: "numeric", month: "short" });

  function renderClock() {
    const now = new Date();
    if (els.clock) els.clock.textContent = timeFormat.format(now);
    if (els.date) els.date.textContent = dateFormat.format(now).replace(/\.$/, "");
  }

  function normalizeHex(value, fallback) {
    const text = String(value || "").trim();
    if (/^#[0-9a-f]{6}$/i.test(text)) return text.toLowerCase();
    if (/^#[0-9a-f]{3}$/i.test(text)) {
      return ("#" + text.slice(1).split("").map((ch) => ch + ch).join("")).toLowerCase();
    }
    return fallback || "#8b5cf6";
  }

  function hexToRgb(value) {
    const hex = normalizeHex(value, "#8b5cf6");
    return [
      parseInt(hex.slice(1, 3), 16),
      parseInt(hex.slice(3, 5), 16),
      parseInt(hex.slice(5, 7), 16),
    ].join(", ");
  }

  function setPalette(accent, accent2) {
    const first = normalizeHex(accent, "#8b5cf6");
    const second = normalizeHex(accent2, "#22d3ee");
    const root = document.documentElement;
    root.style.setProperty("--accent", first);
    root.style.setProperty("--accent-2", second);
    root.style.setProperty("--accent-rgb", hexToRgb(first));
    root.style.setProperty("--accent-2-rgb", hexToRgb(second));
  }

  function updateThemePreview(accent, accent2, name) {
    if (!els.themePreview) return;
    const first = normalizeHex(accent, "#8b5cf6");
    const second = normalizeHex(accent2, "#22d3ee");
    els.themePreview.style.setProperty("--preview-accent", first);
    els.themePreview.style.setProperty("--preview-accent-2", second);
    els.themePreview.style.setProperty("--preview-accent-rgb", hexToRgb(first));
    els.themePreview.style.setProperty("--preview-accent-2-rgb", hexToRgb(second));
    if (els.themePreviewName) {
      els.themePreviewName.textContent = String(name || "Ton thème").trim() || "Ton thème";
    }
    if (els.themePreviewColors) {
      els.themePreviewColors.textContent = first + " · " + second;
    }
  }

  function activeThemeName(theme) {
    const data = theme || {};
    if (data.active && PRESET_LABELS[data.active]) return PRESET_LABELS[data.active];
    const entry = (data.themes || []).find((item) => item.id === data.active);
    return entry ? entry.name : "Ton thème";
  }

  function applyTheme(theme, force) {
    const data = theme || {};
    const accent = normalizeHex(data.accent, "#8b5cf6");
    const accent2 = normalizeHex(data.accent2, "#22d3ee");
    const active = typeof data.active === "string" && data.active ? data.active : "custom";
    const signature = [active, accent, accent2].join("|");
    if (!force && signature === appliedThemeSignature) return;
    appliedThemeSignature = signature;
    setPalette(accent, accent2);
    document.documentElement.dataset.accent = active;
    if (els.themeAccent) els.themeAccent.value = accent;
    if (els.themeAccent2) els.themeAccent2.value = accent2;
    updateThemePreview(accent, accent2, activeThemeName(data));
    syncAccentButtons();
    try {
      localStorage.setItem("omni-theme", JSON.stringify({ active, accent, accent2 }));
      localStorage.removeItem("omni-accent");
    } catch (error) {
      /* stockage indisponible */
    }
  }

  function previewCustomTheme() {
    const accent = normalizeHex(els.themeAccent && els.themeAccent.value, "#8b5cf6");
    const accent2 = normalizeHex(els.themeAccent2 && els.themeAccent2.value, "#22d3ee");
    setPalette(accent, accent2);
    document.documentElement.dataset.accent = "custom";
    updateThemePreview(accent, accent2, (els.themeName && els.themeName.value.trim()) || "Ton thème");
    syncAccentButtons();
  }

  async function applyPreset(name) {
    const preset = ACCENT_PRESETS[name];
    if (!preset) return;
    setPalette(preset[0], preset[1]);
    document.documentElement.dataset.accent = name;
    syncAccentButtons();
    try {
      const data = await api("/api/theme/apply", { id: name });
      applyState(data.state);
    } catch (error) {
      toast("Couleur non enregistrée", error.message, "error");
      if (state && state.theme) applyTheme(state.theme);
    }
  }

  async function applySavedTheme(themeId) {
    if (!themeId) return;
    const theme = state && state.theme && state.theme.themes
      ? state.theme.themes.find((item) => item.id === themeId)
      : null;
    try {
      const data = await api("/api/theme/apply", { id: themeId });
      applyState(data.state);
      toast("Thème appliqué", theme ? theme.name : "Ton thème est actif.", "success", null, 2800);
    } catch (error) {
      toast("Thème impossible", error.message, "error");
    }
  }

  async function applyCustomTheme() {
    const accent = normalizeHex(els.themeAccent && els.themeAccent.value, "#8b5cf6");
    const accent2 = normalizeHex(els.themeAccent2 && els.themeAccent2.value, "#22d3ee");
    setBusy(els.themeApplyBtn, true);
    try {
      const data = await api("/api/theme/apply", { id: "custom", accent, accent2 });
      applyState(data.state);
      toast("Thème appliqué", "Tes couleurs personnalisées sont actives.", "success", null, 2800);
    } catch (error) {
      toast("Thème impossible", error.message, "error");
    } finally {
      setBusy(els.themeApplyBtn, false);
    }
  }

  async function saveCustomTheme() {
    const name = (els.themeName && els.themeName.value.trim()) || "";
    if (!name) {
      toast("Nom manquant", "Donne un nom à ton thème avant de l'enregistrer.", "error", null, 3600);
      if (els.themeName) els.themeName.focus();
      return;
    }
    const accent = normalizeHex(els.themeAccent && els.themeAccent.value, "#8b5cf6");
    const accent2 = normalizeHex(els.themeAccent2 && els.themeAccent2.value, "#22d3ee");
    setBusy(els.themeSaveBtn, true);
    try {
      const data = await api("/api/theme/save", { name, accent, accent2 });
      if (els.themeName) els.themeName.value = "";
      applyState(data.state);
      toast(
        data.updated ? "Thème mis à jour" : "Thème enregistré",
        name + (data.updated ? " a été mis à jour." : " est maintenant dans tes thèmes."),
        "success",
        null,
        3600
      );
    } catch (error) {
      toast("Enregistrement impossible", error.message, "error");
    } finally {
      setBusy(els.themeSaveBtn, false);
    }
  }

  async function deleteTheme(themeId, name) {
    if (!themeId) return;
    if (!window.confirm("Supprimer le thème « " + name + " » ?\n\nTes couleurs actuelles resteront affichées.")) {
      return;
    }
    try {
      const data = await api("/api/theme/delete", { id: themeId });
      applyState(data.state);
      toast("Thème supprimé", name, "info", null, 2800);
    } catch (error) {
      toast("Suppression impossible", error.message, "error");
    }
  }

  function syncAccentButtons() {
    const current = document.documentElement.dataset.accent || "violet";
    $$("#accentPicker .accent").forEach((button) => {
      button.classList.toggle("is-active", button.dataset.accent === current);
    });
  }

  function stopWallpaperTimer() {
    if (wallpaperTimer) {
      clearInterval(wallpaperTimer);
      wallpaperTimer = null;
    }
  }

  function showWallpaperImage(url, settings) {
    if (!url || !els.wallpaperA || !els.wallpaperB) return;
    const next = wallpaperFlip ? els.wallpaperA : els.wallpaperB;
    const current = wallpaperFlip ? els.wallpaperB : els.wallpaperA;
    wallpaperFlip = !wallpaperFlip;
    next.style.backgroundImage = 'url("' + String(url).replace(/"/g, "%22") + '")';
    next.style.transformOrigin =
      (15 + Math.random() * 70).toFixed(1) + "% " + (15 + Math.random() * 70).toFixed(1) + "%";
    next.classList.remove("is-moving");
    void next.offsetWidth;
    next.classList.add("is-active");
    if (settings && settings.motion && !mq.matches) next.classList.add("is-moving");
    if (current) current.classList.remove("is-active");
  }

  function startWallpaperTimer(seconds) {
    stopWallpaperTimer();
    wallpaperTimer = setInterval(() => {
      if (document.hidden) return;
      const images = (backgroundSettings && backgroundSettings.images) || [];
      if (images.length < 2) return;
      wallpaperIndex = (wallpaperIndex + 1) % images.length;
      showWallpaperImage(images[wallpaperIndex].url, backgroundSettings);
    }, Math.max(6, Number(seconds) || 16) * 1000);
  }

  function applyBackground(background) {
    backgroundSettings = background || {
      mode: "none",
      images: [],
      motion: false,
      dim: 52,
      interval: 16,
    };
    const settings = backgroundSettings;
    const images = Array.isArray(settings.images) ? settings.images : [];
    const mode = settings.mode || "none";
    const enabled = mode !== "none" && images.length > 0;
    const dim = Math.max(0, Math.min(90, Number(settings.dim) || 0)) / 100;

    document.documentElement.style.setProperty("--wp-dim", dim.toFixed(2));
    if (els.wallpaper) els.wallpaper.classList.toggle("is-on", enabled);

    if (!enabled) {
      stopWallpaperTimer();
      wallpaperKey = "";
      [els.wallpaperA, els.wallpaperB].forEach((layer) => {
        if (!layer) return;
        layer.classList.remove("is-active", "is-moving");
        layer.style.backgroundImage = "";
      });
      return;
    }

    const key = [
      mode,
      settings.motion ? "1" : "0",
      images.map((img) => img.name || img.url).join(","),
    ].join("|");
    if (key !== wallpaperKey) {
      wallpaperKey = key;
      wallpaperIndex = 0;
      showWallpaperImage(images[0].url, settings);
    }

    if (mode === "slideshow" && images.length > 1) {
      startWallpaperTimer(settings.interval);
    } else {
      stopWallpaperTimer();
    }
  }

  function renderChrome() {
    if (!state || !els.countGames) return;
    const meta = state.meta || {};
    els.countGames.textContent = meta.games || 0;
    els.countApps.textContent = meta.apps || 0;
    if (els.countWeb) els.countWeb.textContent = meta.web || 0;
    els.countFavorites.textContent = meta.favorites || 0;
    els.sourceSteam.textContent = meta.steam || 0;
    els.sourceEpic.textContent = meta.epic || 0;
    els.sourceOther.textContent = meta.other || 0;

    const discord = discordState();
    const connections = Array.isArray(discord.connections) ? discord.connections : [];
    if (els.countAccounts) {
      els.countAccounts.textContent = discord.connected ? Math.max(1, connections.length) : 0;
    }
    if (discord.connected && discord.user) {
      if (els.userName) els.userName.textContent = discordDisplayName(discord);
      if (els.avatar) {
        const avatar = discord.user.avatar && String(discord.user.avatar).startsWith("/api/discord/avatar")
          ? discord.user.avatar
          : "";
        els.avatar.innerHTML = avatar
          ? '<img src="' + esc(avatar) + '" alt="">'
          : esc(initials(discordDisplayName(discord)));
      }
      if (els.profileSub) els.profileSub.textContent = "Discord connecté";
    } else {
      if (els.userName) els.userName.textContent = state.user || "Joueur";
      if (els.avatar) els.avatar.textContent = String(state.user || "J").trim().charAt(0).toUpperCase() || "J";
      if (els.profileSub) els.profileSub.textContent = "Session locale";
    }
    if (els.footerVersion) els.footerVersion.textContent = "v" + (state.version || "1.0");
    if (els.settingsVersion) els.settingsVersion.textContent = "v" + (state.version || "1.0");

    $$(".nav-item[data-view]").forEach((button) => {
      button.classList.toggle("is-active", button.dataset.view === view);
    });

    $$(".source-row[data-source]").forEach((button) => {
      button.classList.toggle("is-active", view === "games" && sourceFilter === button.dataset.source);
    });

    renderCommunity();
  }

  function renderAll() {
    if (!state) return;
    renderChrome();
    renderSettingsLists();
    renderPage();
    syncAccentButtons();
    hydrateImages(document);
    startHeroTimer();
  }

  /* ------------------------------------------------------------------ */
  /*  Rendu de la page                                                  */
  /* ------------------------------------------------------------------ */

  function renderPage() {
    const allGames = state.apps.filter((app) => app.category === "game");
    const allApps = state.apps.filter((app) => app.category === "app");
    const needle = norm(query.trim());
    const searching = needle.length > 0;

    let head = "";
    let quick = "";
    let library = "";
    let applications = "";
    let web = "";
    let empty = "";

    els.heroSection.innerHTML = "";
    els.quickSection.innerHTML = "";
    els.librarySection.innerHTML = "";
    els.appsSection.innerHTML = "";
    els.webSection.innerHTML = "";

    if (searching) {
      const games = allGames.filter((app) => matches(app, needle));
      const apps = allApps.filter((app) => matches(app, needle));
      const webItems = (state.web || []).filter((service) => matchesWeb(service, needle));
      const total = games.length + apps.length + webItems.length;

      head = pageHead(
        "Recherche",
        "Résultats",
        "Pour « " + query.trim() + " »",
        total,
        '<span class="live-dot"></span>' + esc(total === 1 ? "1 élément trouvé" : total + " éléments trouvés")
      );

      if (games.length) {
        library = sectionHead("Jeux", games.length === 1 ? "1 jeu" : games.length + " jeux") + gameGrid(games);
      }
      if (apps.length) {
        applications = sectionHead("Applications", apps.length === 1 ? "1 application" : apps.length + " applications") + appGrid(apps);
      }
      if (webItems.length) {
        web = sectionHead("Divertissement", webItems.length === 1 ? "1 service" : webItems.length + " services") + webGrid(webItems);
      }
      if (!total) {
        empty = emptyBlock(
          "search",
          "Aucun résultat",
          "Rien ne correspond à « " + query.trim() + " ». Essaie un autre mot ou efface la recherche.",
          [{ label: "Effacer la recherche", action: "clear-search", icon: "x", primary: true }]
        );
      }
    } else if (view === "home") {
      const featured = featuredApps();
      if (featured.length) {
        els.heroSection.innerHTML = heroHTML(featured);
      }

      if (allApps.length) {
        quick = sectionHead(
          "Accès rapide",
          "Tes applications, toujours à portée de clic.",
          "apps",
          "Tout voir"
        ) + '<div class="quick-grid">' + allApps.slice(0, 8).map(quickTile).join("") + "</div>";
      }

      const homeWeb = (state.web || []).filter((service) => service.kind !== "browser");
      if (homeWeb.length) {
        web = sectionHead(
          "Divertissement",
          "Tes comptes, tes vidéos et ta musique.",
          "web",
          "Ouvrir le hub"
        ) + webGrid(homeWeb);
      }

      const ordered = allGames.slice().sort((a, b) => {
        if (state.lastLaunched === a.id) return -1;
        if (state.lastLaunched === b.id) return 1;
        if (Boolean(a.favorite) !== Boolean(b.favorite)) return a.favorite ? -1 : 1;
        if ((b.size || 0) !== (a.size || 0)) return (b.size || 0) - (a.size || 0);
        return a.name.localeCompare(b.name, "fr");
      });
      const shown = ordered.slice(0, 12);
      if (shown.length) {
        library = sectionHead(
          "Ta bibliothèque",
          allGames.length === 1 ? "1 jeu installé sur ce PC" : allGames.length + " jeux installés sur ce PC",
          allGames.length > shown.length ? "games" : null,
          "Tout voir"
        ) + gameGrid(shown);
      } else {
        library = sectionHead("Ta bibliothèque", "Aucun jeu détecté pour l'instant") +
          '<div class="mini-empty">Installe un jeu puis rescanne la bibliothèque pour le voir apparaître ici.</div>';
      }

      if (!allGames.length && !allApps.length) {
        empty = emptyBlock(
          "rocket",
          "Ta bibliothèque est vide",
          "Aucun jeu ni application n'a été détecté. Tu peux relancer le scan ou ajouter un programme à la main.",
          [
            { label: "Ajouter un élément", action: "add", icon: "plus", primary: true },
            { label: "Rescanner", action: "rescan", icon: "refresh" },
          ]
        );
      }
    } else if (view === "games") {
      const counts = {
        all: allGames.length,
        steam: allGames.filter((app) => sourceKey(app) === "steam").length,
        epic: allGames.filter((app) => sourceKey(app) === "epic").length,
        other: allGames.filter((app) => sourceKey(app) === "other").length,
      };
      const filtered = sourceFilter === "all" ? allGames : allGames.filter((app) => sourceKey(app) === sourceFilter);
      const titles = {
        all: ["Tous les jeux", "Tous les jeux détectés sur ce PC, prêts à démarrer."],
        steam: ["Jeux Steam", "Ta collection Steam, réunie au même endroit."],
        epic: ["Jeux Epic Games", "Tes jeux Epic Games, sans passer par le launcher."],
        other: ["Autres jeux", "Riot Games, Roblox et tout le reste de ta bibliothèque."],
      };
      const copy = titles[sourceFilter] || titles.all;

      head = pageHead(
        "Bibliothèque",
        copy[0],
        copy[1],
        filtered.length,
        '<span class="live-dot"></span>' + esc(allGames.length + (allGames.length === 1 ? " jeu au total" : " jeux au total"))
      );
      library = chipsHTML(counts);
      if (filtered.length) {
        library += gameGrid(filtered);
      } else {
        empty = emptyBlock(
          "gamepad",
          "Aucun jeu ici",
          sourceFilter === "all"
            ? "Aucun jeu n'a été détecté. Ajoute un jeu à la main ou relance le scan."
            : "Cette source ne contient aucun jeu pour le moment.",
          sourceFilter === "all"
            ? [
              { label: "Ajouter un jeu", action: "add-game", icon: "plus", primary: true },
              { label: "Rescanner", action: "rescan", icon: "refresh" },
            ]
            : [{ label: "Voir tous les jeux", action: "clear-filter", icon: "gamepad", primary: true }]
        );
      }
    } else if (view === "apps") {
      head = pageHead(
        "Applications",
        "Tes applications",
        "Steam, Epic Games, musique et navigateur, à portée de clic.",
        allApps.length,
        '<span class="live-dot"></span>' + esc(allApps.length + (allApps.length === 1 ? " application" : " applications"))
      );
      if (allApps.length) {
        applications = appGrid(allApps);
      } else {
        empty = emptyBlock(
          "grid",
          "Aucune application",
          "Ajoute un programme installé sur ce PC pour le retrouver ici.",
          [{ label: "Ajouter une application", action: "add-app", icon: "plus", primary: true }]
        );
      }
    } else if (view === "web") {
      const services = (state.web || []).filter((service) => service.kind !== "browser");
      head = pageHead(
        "Divertissement",
        "Tes comptes, tes vidéos",
        "YouTube, Crunchyroll, ADN et Spotify, avec tes sessions et tes playlists.",
        services.length,
        '<span class="live-dot"></span>Sessions conservées localement'
      );
      web = browserPanel() +
        '<div class="web-note">' + icon("check") +
        "<span><strong>Connexions persistantes.</strong> Connecte-toi une fois dans chaque service : le profil OMNI garde ta session. OMNI ne stocke jamais tes mots de passe.</span></div>" +
        sectionHead("Services connectés", "Ouvre un service, connecte-toi, profite.") +
        webGrid(services) +
        '<div class="web-tip">' + icon("music") +
        "<span>Spotify est aussi installé sur ce PC : lance l'application native depuis <strong>Applications</strong> pour la musique en arrière-plan.</span>" +
        '<button type="button" class="section-link" data-goto="apps">Voir les applications' + icon("arrow-right") + "</button></div>";
    } else if (view === "accounts") {
      const discord = discordState();
      const connections = Array.isArray(discord.connections) ? discord.connections : [];
      const services = (state.web || [])
        .filter((service) => service.kind !== "browser")
        .map((service) => {
          const type = SERVICE_CONNECTIONS[service.id];
          const linked = type ? connections.find((item) => item.type === type) : null;
          return Object.assign({}, service, {
            linkedName: linked ? (linked.name || connectionMeta(linked.type).label) : "",
          });
        });
      const linkedLabel = connections.length === 0
        ? "Discord"
        : connections.length + (connections.length === 1 ? " compte lié" : " comptes liés");
      head = pageHead(
        "Comptes & sessions",
        "Tes comptes, reliés",
        "Discord retrouve les comptes que tu as liés. Crunchyroll, ADN, Spotify et YouTube gardent leur session locale.",
        discord.connected ? linkedLabel : "Local",
        '<span class="live-dot"></span>' +
          esc(discord.connected ? "Discord connecté" : discord.configured ? "Discord prêt" : "Connexions locales")
      );
      library = discordPanelHTML(discord);
      web = services.length
        ? sectionHead("Services et sessions", "Ouvre un service, connecte-toi une fois, OMNI garde la session.") +
          webGrid(services) +
          accountsNoteHTML()
        : "";
    } else if (view === "friends") {
      const social = socialState();
      const friends = socialPeople(social.friends);
      head = pageHead(
        "Communauté",
        "Tes amis",
        "Ajoute tes amis avec leur pseudo Discord et vois le jeu qu'ils lancent ou la musique qu'ils écoutent.",
        social.connected ? friends.length : null,
        '<span class="live-dot"></span>' +
          esc(
            social.available
              ? (Number(social.users || 0) + " membres · " + Number(social.online || 0) + " en ligne")
              : "Service social inactif"
          )
      );
      library = socialPageHTML();
    } else {
      const favGames = allGames.filter((app) => app.favorite);
      const favApps = allApps.filter((app) => app.favorite);
      const total = favGames.length + favApps.length;

      head = pageHead(
        "Ta sélection",
        "Favoris",
        "Tes jeux et applications préférés, réunis au même endroit.",
        total,
        '<span class="live-dot"></span>' + esc(total === 1 ? "1 favori" : total + " favoris")
      );

      if (favGames.length) {
        library = sectionHead("Jeux favoris", favGames.length === 1 ? "1 jeu" : favGames.length + " jeux") + gameGrid(favGames);
      }
      if (favApps.length) {
        applications = sectionHead("Applications favorites", favApps.length === 1 ? "1 application" : favApps.length + " applications") + appGrid(favApps);
      }
      if (!total) {
        empty = emptyBlock(
          "star",
          "Aucun favori pour l'instant",
          "Survole un jeu ou une application puis clique sur l'étoile. Il apparaîtra ici.",
          [
            { label: "Explorer les jeux", goto: "games", icon: "gamepad", primary: true },
            { label: "Voir les applications", goto: "apps", icon: "grid" },
          ]
        );
      }
    }

    els.pageHead.innerHTML = head;
    els.quickSection.innerHTML = quick;
    els.librarySection.innerHTML = library;
    els.appsSection.innerHTML = applications;
    els.webSection.innerHTML = web;
    els.emptyState.hidden = !empty;
    els.emptyState.innerHTML = empty;
  }

  function pageHead(eyebrow, title, description, pill, stats) {
    return '<div class="page-head"><div>' +
      '<div class="eyebrow">' + esc(eyebrow) + "</div>" +
      "<h1>" + esc(title) + (pill == null ? "" : ' <span class="count-pill">' + esc(pill) + "</span>") + "</h1>" +
      (description ? "<p>" + esc(description) + "</p>" : "") +
      "</div>" +
      (stats ? '<div class="page-head-stats">' + stats + "</div>" : "") +
      "</div>";
  }

  function sectionHead(title, subtitle, goto, linkLabel) {
    return '<div class="section-head"><div>' +
      "<h2>" + esc(title) + "</h2>" +
      (subtitle ? "<p>" + esc(subtitle) + "</p>" : "") +
      "</div>" +
      (goto
        ? '<button type="button" class="section-link" data-goto="' + esc(goto) + '">' +
          esc(linkLabel || "Tout voir") + icon("arrow-right") + "</button>"
        : "") +
      "</div>";
  }

  function chipsHTML(counts) {
    const items = [
      ["all", "Tous", counts.all],
      ["steam", "Steam", counts.steam],
      ["epic", "Epic Games", counts.epic],
      ["other", "Autres", counts.other],
    ];
    return '<div class="chips library-filters">' + items.map((item) =>
      '<button type="button" class="chip' + (sourceFilter === item[0] ? " is-active" : "") + '" data-filter="' + item[0] + '">' +
      esc(item[1]) + "<span>" + item[2] + "</span></button>"
    ).join("") + "</div>";
  }

  function emptyBlock(iconName, title, text, buttons) {
    return '<div class="empty-icon">' + icon(iconName) + "</div>" +
      "<h3>" + esc(title) + "</h3>" +
      "<p>" + esc(text) + "</p>" +
      (buttons && buttons.length
        ? '<div class="empty-actions">' + buttons.map((button) => {
          const attr = button.goto
            ? 'data-goto="' + esc(button.goto) + '"'
            : 'data-action="' + esc(button.action) + '"';
          return '<button type="button" class="btn ' + (button.primary ? "btn-primary" : "btn-glass") + '" ' + attr + ">" +
            icon(button.icon || "plus") + "<span>" + esc(button.label) + "</span></button>";
        }).join("") + "</div>"
        : "");
  }

  function gameGrid(list) {
    return '<div class="game-grid">' + list.map((app, index) => gameCard(app, index)).join("") + "</div>";
  }

  function appGrid(list) {
    return '<div class="app-grid">' + list.map((app, index) => appCard(app, index)).join("") + "</div>";
  }

  function gameCard(app, index) {
    const favorite = Boolean(app.favorite);
    const art = artURL(app, "cover");
    const fallback = app.steamId
      ? '<span class="fallback-mono">' + esc(initials(app.name)) + "</span>"
      : '<img class="fallback-icon" loading="lazy" data-icon="' + esc(iconURL(app)) + '" alt="">';
    const size = sizeLabel(app.size);
    return '<article class="game-card" data-id="' + esc(app.id) + '" tabindex="0" role="button" ' +
      'aria-label="Lancer ' + esc(app.name) + '" style="--i:' + index + '">' +
      '<div class="game-art">' +
      '<div class="art-fallback" style="--c1:' + safeColor(app.color) + '">' + fallback + "</div>" +
      (art ? '<img class="art-img" loading="lazy" data-media="' + esc(art) + '" alt="">' : "") +
      '<div class="art-shade"></div>' +
      '<div class="hover-play" aria-hidden="true"><span class="play-circle">' + icon("play") + '</span><span class="play-label">Jouer</span></div>' +
      '<div class="card-tools">' +
      '<button type="button" class="mini-btn fav-btn' + (favorite ? " is-fav" : "") + '" data-fav="' + esc(app.id) + '" ' +
      'data-value="' + (favorite ? "0" : "1") + '" title="' + (favorite ? "Retirer des favoris" : "Ajouter aux favoris") + '" ' +
      'aria-label="' + (favorite ? "Retirer des favoris" : "Ajouter aux favoris") + '">' + icon("star") + "</button>" +
      '<button type="button" class="mini-btn hide-btn" data-hide="' + esc(app.id) + '" data-value="1" ' +
      'title="Masquer" aria-label="Masquer ' + esc(app.name) + '">' + icon("eye-off") + "</button>" +
      "</div></div>" +
      '<div class="game-meta"><h3>' + esc(app.name) + "</h3><p>" +
      '<span class="source-dot" style="--dot:' + safeColor(app.sourceColor) + '"></span>' + esc(app.source) +
      (size ? '<span class="meta-sep">·</span>' + esc(size) : "") +
      "</p></div></article>";
  }

  function appCard(app, index) {
    const favorite = Boolean(app.favorite);
    const subtitle = app.sub || (app.custom ? "Ajout personnel" : "Application");
    return '<article class="app-card" data-id="' + esc(app.id) + '" tabindex="0" role="button" ' +
      'aria-label="Ouvrir ' + esc(app.name) + '" style="--i:' + index + ";--c1:" + safeColor(app.color) + '">' +
      '<div class="app-icon"><img loading="lazy" data-icon="' + esc(iconURL(app)) + '" alt="">' +
      '<span class="fallback">' + esc(initials(app.name)) + "</span></div>" +
      '<div class="app-info"><h3>' + esc(app.name) + "</h3><p>" + esc(subtitle) + "</p></div>" +
      '<button type="button" class="app-fav' + (favorite ? " is-fav" : "") + '" data-fav="' + esc(app.id) + '" ' +
      'data-value="' + (favorite ? "0" : "1") + '" title="' + (favorite ? "Retirer des favoris" : "Ajouter aux favoris") + '" ' +
      'aria-label="' + (favorite ? "Retirer des favoris" : "Ajouter aux favoris") + '">' + icon("star") + "</button>" +
      '<span class="app-open" aria-hidden="true">' + icon("arrow-right") + "</span></article>";
  }

  function quickTile(app, index) {
    const subtitle = app.sub || (app.custom ? "Ajout personnel" : "Application");
    return '<button type="button" class="quick-tile" data-id="' + esc(app.id) + '" style="--i:' + index + '">' +
      '<span class="quick-icon" style="--c1:' + safeColor(app.color) + '">' +
      '<img loading="lazy" data-icon="' + esc(iconURL(app)) + '" alt="">' +
      '<span class="fallback">' + esc(initials(app.name)) + "</span></span>" +
      '<span class="quick-info"><strong>' + esc(app.name) + "</strong><small>" + esc(subtitle) + "</small></span>" +
      "</button>";
  }

  function matchesWeb(service, needle) {
    const haystack = norm([
      service.name,
      service.sub || "",
      service.description || "",
      service.kind === "browser" ? "navigateur web" : "service streaming",
    ].join(" "));
    return haystack.includes(needle);
  }

  function webGrid(list) {
    return '<div class="web-grid">' + list.map(webCard).join("") + "</div>";
  }

  function webCard(service, index) {
    const glyphMap = {
      youtube: "play",
      tv: "monitor",
      sparkles: "sparkles",
      music: "music",
      globe: "globe",
    };
    const glyph = glyphMap[service.glyph] || "globe";
    return '<article class="web-card" data-web="' + esc(service.id) + '" tabindex="0" role="button" ' +
      'aria-label="Ouvrir ' + esc(service.name) + '" style="--web-color:' + safeColor(service.color) + ";--i:" + index + '">' +
      '<div class="web-logo">' + icon(glyph) + "</div>" +
      '<div class="web-info">' +
      '<div class="web-heading"><h3>' + esc(service.name) + '</h3><span class="web-arrow">' + icon("arrow-right") + "</span></div>" +
      '<span class="web-sub">' + esc(service.sub || "") + "</span>" +
      "<p>" + esc(service.description || "") + "</p>" +
      (service.linkedName
        ? '<span class="web-linked">' + icon("check") + "Lié à Discord · " + esc(service.linkedName) + "</span>"
        : "") +
      '<span class="web-open">' + icon("external") + "Ouvrir avec ma session</span>" +
      "</div></article>";
  }

  function browserPanel() {
    return '<section class="browser-panel">' +
      '<div class="browser-copy">' +
      '<div class="browser-kicker">' + icon("globe") + " NAVIGATEUR OMNI</div>" +
      "<h2>Un vrai navigateur, dans ton univers.</h2>" +
      "<p>Adresse, onglets, vidéo HD et connexions : OMNI ouvre Chrome dans une fenêtre dédiée avec un profil local persistant. " +
      "Tes comptes restent connectés d'une fois sur l'autre.</p>" +
      '<div class="browser-points">' +
      "<span>" + icon("check") + " Comptes conservés</span>" +
      "<span>" + icon("check") + " DRM & vidéo HD</span>" +
      "<span>" + icon("check") + " Onglets illimités</span>" +
      "</div></div>" +
      '<form id="webForm" class="browser-form" novalidate>' +
      '<label for="webUrl">Ouvrir une adresse</label>' +
      '<div class="browser-field">' + icon("search") +
      '<input id="webUrl" type="text" placeholder="Un site, une vidéo, une recherche…" autocomplete="off" spellcheck="false" maxlength="2048" aria-label="Adresse web">' +
      '<button class="btn btn-primary" type="submit" id="webGo">' + icon("arrow-right") + "<span>Ouvrir</span></button>" +
      "</div>" +
      '<div class="browser-chips">' +
      '<button type="button" class="chip" data-web-url="https://www.google.com/">Google</button>' +
      '<button type="button" class="chip" data-web-url="https://www.youtube.com/">YouTube</button>' +
      '<button type="button" class="chip" data-web-url="https://www.twitch.tv/">Twitch</button>' +
      '<button type="button" class="chip" data-web-url="https://www.netflix.com/">Netflix</button>' +
      "</div>" +
      '<p class="browser-hint">Propulsé par Chrome avec un profil OMNI local. OMNI ne voit jamais tes mots de passe.</p>' +
      "</form></section>";
  }

  /* ------------------------------------------------------------------ */
  /*  Comptes                                                           */
  /* ------------------------------------------------------------------ */

  function discordPanelHTML(discord) {
    if (discordSetupOpen) return discordSetupHTML(discord);
    if (discord.connected) return discordConnectedHTML(discord);
    if (discord.configured) return discordReadyHTML(discord);
    return discordSetupHTML(discord);
  }

  function discordSetupHTML(discord) {
    const redirect = discord.redirectUri || "http://127.0.0.1:7420/oauth/discord";
    const builtIn = Boolean(discord.builtIn);
    const cancel = discord.configured
      ? '<button type="button" class="btn btn-ghost" data-action="discord-cancel-setup">Annuler</button>'
      : "";
    const warning = discord.connected
      ? '<div class="discord-warning">' + icon("alert") +
        "<span>Changer d'application déconnecte ton compte Discord d'OMNI.</span></div>"
      : "";
    const title = builtIn ? "Utiliser ta propre application Discord" : "Changer d'application Discord";
    const intro = builtIn
      ? "OMNI utilise par défaut son application Discord publique : la connexion se fait en un clic. Tu peux configurer ta propre application pour un usage avancé."
      : "OMNI utilise actuellement ta propre application Discord. Pour en changer, crée une nouvelle application et renseigne son Application ID.";
    const reset = !builtIn
      ? '<div class="discord-remove-row"><button type="button" class="link-btn" data-action="discord-reset">Revenir à l\'application Discord OMNI</button></div>'
      : "";
    return '<section class="account-hero discord-setup">' +
      '<div class="account-hero-head">' +
        '<div class="discord-mark">' + icon("link") + "</div>" +
        '<div class="account-hero-copy">' +
          '<span class="account-kicker">DISCORD · CONFIGURATION AVANCÉE</span>' +
          "<h2>" + esc(title) + "</h2>" +
          "<p>" + esc(intro) + "</p>" +
        "</div>" +
        '<span class="account-state">Avancé</span>' +
      "</div>" +
      warning +
      '<ol class="discord-steps">' +
        '<li><span class="step-num">1</span><span>Crée une application sur le ' +
          '<a class="discord-link" href="https://discord.com/developers/applications" target="_blank" rel="noreferrer">portail développeur Discord</a>.</span></li>' +
        '<li><span class="step-num">2</span><span>Dans <strong>OAuth2 → Redirects</strong>, ajoute cette adresse :' +
          '<span class="copy-row"><code>' + esc(redirect) + '</code>' +
          '<button type="button" class="copy-btn" data-copy="' + esc(redirect) + '" title="Copier" aria-label="Copier l\'adresse de redirection">' +
          icon("copy") + "</button></span></span></li>" +
        '<li><span class="step-num">3</span><span>Active <strong>Public Client</strong>, puis copie l\'<strong>Application ID</strong> ci-dessous. Aucun secret n\'est nécessaire.</span></li>' +
      "</ol>" +
      '<form class="discord-config" id="discordConfigForm" novalidate>' +
        '<label for="discordClientId">Application ID</label>' +
        '<div class="discord-config-row">' +
          '<input id="discordClientId" type="text" inputmode="numeric" autocomplete="off" spellcheck="false" maxlength="25" placeholder="123456789012345678" value="' + esc(builtIn ? "" : (discord.clientId || "")) + '">' +
          '<button type="submit" class="btn btn-primary">' + icon("check") + "<span>Enregistrer</span></button>" +
          cancel +
        "</div>" +
        '<small class="discord-hint">L\'identifiant reste dans ta configuration locale. OMNI ne demande jamais ton mot de passe Discord.</small>' +
      "</form>" +
      reset +
      '<div class="discord-foot">' + icon("shield") +
        "<span>La connexion se fait dans ton navigateur, sur la page officielle Discord. OMNI utilise PKCE et ne stocke aucun secret client.</span></div>" +
    "</section>";
  }

  function discordReadyHTML(discord) {
    const redirect = discord.redirectUri || "http://127.0.0.1:7420/oauth/discord";
    const builtIn = Boolean(discord.builtIn);
    const redirectBlock = builtIn
      ? ""
      : '<div class="discord-redirect">' +
          '<span class="discord-redirect-label">Adresse de redirection déclarée dans Discord</span>' +
          '<span class="copy-row"><code>' + esc(redirect) + '</code>' +
          '<button type="button" class="copy-btn" data-copy="' + esc(redirect) + '" title="Copier" aria-label="Copier l\'adresse de redirection">' +
          icon("copy") + "</button></span>" +
        "</div>";
    const foot = builtIn
      ? "<span>La connexion se fait dans ton navigateur, sur la page officielle Discord. OMNI ne reçoit jamais ton mot de passe.</span>"
      : "<span>Si Discord affiche une erreur de redirection, vérifie que cette adresse exacte est bien déclarée dans OAuth2 → Redirects.</span>";
    return '<section class="account-hero discord-ready">' +
      '<div class="account-hero-head">' +
        '<div class="discord-mark">' + icon("link") + "</div>" +
        '<div class="account-hero-copy">' +
          '<span class="account-kicker">DISCORD</span>' +
          "<h2>Connecte ton compte Discord</h2>" +
          "<p>Un clic suffit : Discord te demandera d'autoriser OMNI. Tes identifiants restent chez Discord.</p>" +
        "</div>" +
        '<span class="account-state is-ready">' + icon("check") + (builtIn ? "Prêt" : "Configuré") + "</span>" +
      "</div>" +
      '<div class="discord-actions">' +
        '<button type="button" class="btn btn-primary" data-action="discord-login">' + icon("link") + "<span>Se connecter avec Discord</span></button>" +
        '<button type="button" class="btn btn-ghost" data-action="discord-change">' + icon("settings") + "<span>" + (builtIn ? "Utiliser une autre application" : "Changer d'application") + "</span></button>" +
      "</div>" +
      redirectBlock +
      '<div class="discord-foot">' + icon("shield") + foot + "</div>" +
    "</section>";
  }

  function discordConnectedHTML(discord) {
    const user = discord.user || {};
    const connections = Array.isArray(discord.connections) ? discord.connections : [];
    const avatar = user.avatar && String(user.avatar).startsWith("/api/discord/avatar")
      ? '<img src="' + esc(user.avatar) + '" alt="">'
      : "<span>" + esc(initials(discordDisplayName(discord))) + "</span>";
    const warning = discord.warning
      ? '<div class="discord-warning">' + icon("alert") + "<span>" + esc(discord.warning) + "</span></div>"
      : "";
    return '<section class="account-hero discord-connected">' +
      '<div class="discord-profile">' +
        '<div class="discord-avatar">' + avatar + "</div>" +
        '<div class="discord-profile-copy">' +
          '<span class="account-kicker">DISCORD · CONNECTÉ</span>' +
          "<h2>" + esc(discordDisplayName(discord)) + "</h2>" +
          '<span class="discord-handle">@' + esc(user.username || "discord") + "</span>" +
        "</div>" +
        '<span class="account-state is-on">' + icon("check") + "Connecté</span>" +
      "</div>" +
      '<div class="discord-actions">' +
        '<button type="button" class="btn btn-glass" data-action="discord-refresh">' + icon("refresh") + "<span>Actualiser</span></button>" +
        '<button type="button" class="btn btn-ghost" data-action="discord-change">' + icon("settings") + "<span>" + (discord.builtIn ? "Utiliser une autre application" : "Changer d'application") + "</span></button>" +
        '<button type="button" class="btn btn-ghost discord-logout" data-action="discord-logout">' + icon("log-out") + "<span>Déconnecter</span></button>" +
      "</div>" +
      warning +
      '<div class="discord-linked">' +
        '<div class="discord-linked-head"><h3>Comptes liés à Discord</h3><span class="discord-count">' + connections.length + "</span></div>" +
        (connections.length
          ? '<div class="discord-connections">' + connections.map(discordConnectionHTML).join("") + "</div>"
          : '<div class="discord-empty">Aucun compte lié pour l\'instant. Ajoute Crunchyroll, Spotify ou YouTube dans <strong>Discord → Connexions</strong>, puis clique sur Actualiser.</div>') +
      "</div>" +
      '<div class="discord-foot">' + icon("shield") +
        "<span>OMNI ne reçoit que ton profil public et la liste de tes comptes liés. Les jetons sont chiffrés sur ce PC avec Windows DPAPI.</span></div>" +
    "</section>";
  }

  function discordConnectionHTML(connection) {
    const meta = connectionMeta(connection && connection.type);
    const name = String((connection && connection.name) || "").trim() || "Compte lié";
    return '<div class="discord-connection" style="--conn-color:' + safeColor(meta.color) + '">' +
      '<span class="discord-connection-icon">' + icon(meta.glyph) + "</span>" +
      '<span class="discord-connection-copy"><strong>' + esc(meta.label) + "</strong><small>" + esc(name) +
      (connection && connection.verified
        ? '<span class="conn-verified">' + icon("check") + "vérifié</span>"
        : "") +
      "</small></span></div>";
  }

  function accountsNoteHTML() {
    return '<div class="web-note accounts-note">' + icon("shield") +
      "<span><strong>Comment ça marche.</strong> Discord donne uniquement la liste des comptes que tu as liés dans Discord : OMNI ne reçoit jamais tes mots de passe. Crunchyroll, ADN, Spotify et YouTube s’ouvrent dans le profil Chrome d’OMNI ; connecte-toi une fois, la session reste sur ce PC.</span></div>";
  }


  /* ------------------------------------------------------------------ */
  /*  Amis, communauté et présence                                      */
  /* ------------------------------------------------------------------ */

  function socialState() {
    return (state && state.social) || {};
  }

  function socialPeople(list) {
    return Array.isArray(list) ? list : [];
  }

  function socialAvatarHTML(person, className) {
    const name = String((person && (person.displayName || person.username)) || "?");
    const avatar = person && person.avatar ? String(person.avatar) : "";
    const safe = avatar.startsWith("https://cdn.discordapp.com/") || avatar.startsWith("/api/")
      ? avatar
      : "";
    return '<span class="' + className + (person && person.online ? " is-online" : "") + '">' +
      (safe ? '<img src="' + esc(safe) + '" alt="" loading="lazy">' : esc(initials(name))) +
      '<span class="social-presence-dot"></span></span>';
  }

  function relativeTime(stamp) {
    const seconds = Math.max(0, Math.floor(Date.now() / 1000) - Number(stamp || 0));
    if (!seconds) return "à l'instant";
    if (seconds < 60) return "à l'instant";
    if (seconds < 3600) return "il y a " + Math.floor(seconds / 60) + " min";
    if (seconds < 86400) return "il y a " + Math.floor(seconds / 3600) + " h";
    return "il y a " + Math.floor(seconds / 86400) + " j";
  }

  function presenceLine(person) {
    if (!person || !person.online) {
      return { icon: "user", text: "Hors ligne · " + relativeTime(person && person.lastSeen), kind: "offline" };
    }
    const game = person.game;
    const music = person.music;
    if (game && game.name) {
      return { icon: "gamepad", text: "Joue à " + game.name, kind: "game" };
    }
    if (music && music.title) {
      const source = music.source ? " · " + music.source : "";
      const artist = music.artist ? " — " + music.artist : "";
      return { icon: "music", text: "Écoute " + music.title + artist + source, kind: "music" };
    }
    return { icon: "sparkles", text: "En ligne", kind: "online" };
  }

  function friendCardHTML(person) {
    const line = presenceLine(person);
    return '<article class="friend-card is-' + line.kind + '">' +
      socialAvatarHTML(person, "friend-avatar") +
      '<div class="friend-copy">' +
        '<strong title="' + esc(person.displayName || person.username || "Ami") + '">' + esc(person.displayName || person.username || "Ami") + "</strong>" +
        '<span class="friend-handle">@' + esc(person.username || "discord") + "</span>" +
        '<span class="friend-presence">' + icon(line.icon) + '<span title="' + esc(line.text) + '">' + esc(line.text) + "</span></span>" +
      "</div>" +
      '<button type="button" class="friend-remove" data-social="remove" data-friend-id="' + esc(person.id) + '" title="Retirer cet ami" aria-label="Retirer cet ami">' +
        icon("x") + "</button>" +
    "</article>";
  }

  function requestCardHTML(person, incoming) {
    return '<article class="friend-card is-request">' +
      socialAvatarHTML(person, "friend-avatar") +
      '<div class="friend-copy">' +
        '<strong title="' + esc(person.displayName || person.username || "Utilisateur") + '">' + esc(person.displayName || person.username || "Utilisateur") + "</strong>" +
        '<span class="friend-handle">@' + esc(person.username || "discord") + "</span>" +
      "</div>" +
      (incoming
        ? '<div class="friend-request-actions">' +
            '<button type="button" class="btn btn-primary btn-sm" data-social="accept" data-friend-id="' + esc(person.id) + '">' + icon("check") + "<span>Accepter</span></button>" +
            '<button type="button" class="btn btn-ghost btn-sm" data-social="decline" data-friend-id="' + esc(person.id) + '">Refuser</button>' +
          "</div>"
        : '<button type="button" class="friend-remove" data-social="remove" data-friend-id="' + esc(person.id) + '" title="Annuler la demande" aria-label="Annuler la demande">' + icon("x") + "</button>") +
    "</article>";
  }

  function socialBannerHTML(social) {
    if (!social.available) return "";
    if (!social.error) return "";
    return '<div class="social-banner">' + icon("alert") +
      "<span>" + esc(social.error) + "</span>" +
      '<button type="button" class="btn btn-glass btn-sm" data-social="retry">' + icon("refresh") + "<span>Réessayer</span></button>" +
    "</div>";
  }

  function socialSetupHTML() {
    return '<section class="account-hero social-setup">' +
      '<div class="account-hero-head">' +
        '<div class="discord-mark social-mark">' + icon("users") + "</div>" +
        '<div class="account-hero-copy">' +
          '<span class="account-kicker">SERVICE SOCIAL</span>' +
          "<h2>Active la communauté OMNI</h2>" +
          "<p>Le nombre d'utilisateurs, les amis et la présence passent par un petit serveur central. Renseigne son adresse pour activer ces fonctions.</p>" +
        "</div>" +
      "</div>" +
      '<form class="social-server-form" id="socialServerForm" novalidate>' +
        '<label for="socialServerUrl">Adresse du service social</label>' +
        '<div class="social-server-row">' +
          '<input id="socialServerUrl" type="url" inputmode="url" autocomplete="off" spellcheck="false" placeholder="https://social.ton-domaine.fr">' +
          '<button type="submit" class="btn btn-primary">' + icon("check") + "<span>Enregistrer</span></button>" +
        "</div>" +
        '<small>Cette adresse est fournie avec OMNI. Laisse vide pour désactiver les amis.</small>' +
      "</form>" +
      '<div class="discord-foot">' + icon("shield") +
        "<span>Ton profil Discord (pseudo et avatar) est partagé avec les autres membres. Ton jeu et ta musique ne sont visibles que par tes amis.</span></div>" +
    "</section>";
  }

  function socialPageHTML() {
    const social = socialState();
    if (!social.available) {
      return socialSetupHTML();
    }

    const friends = socialPeople(social.friends);
    const incoming = socialPeople(social.incoming);
    const outgoing = socialPeople(social.outgoing);
    const onlineFriends = friends.filter((person) => person.online).length;
    const users = Number(social.users || 0);
    const online = Number(social.online || 0);

    const metrics = '<div class="social-hero">' +
      '<div class="social-hero-copy">' +
        '<span class="account-kicker">COMMUNAUTÉ OMNI</span>' +
        "<h2>" + esc(users ? users + (users === 1 ? " membre" : " membres") : "La communauté OMNI") + "</h2>" +
        "<p>Ajoute tes amis avec leur pseudo Discord et vois en direct le jeu qu'ils lancent ou la musique qu'ils écoutent.</p>" +
      "</div>" +
      '<div class="social-metrics">' +
        '<div class="social-metric"><strong id="metricUsers">' + users + "</strong><span>membres</span></div>" +
        '<div class="social-metric"><strong id="metricOnline">' + online + "</strong><span>en ligne</span></div>" +
        '<div class="social-metric"><strong id="metricFriends">' + friends.length + "</strong><span>amis</span></div>" +
      "</div>" +
    "</div>";

    const toolbar = '<div class="social-toolbar">' +
      '<form class="social-add-form" id="socialForm" novalidate>' +
        icon("plus") +
        '<input id="socialUsername" type="text" autocomplete="off" spellcheck="false" maxlength="40" placeholder="Pseudo Discord de ton ami (ex. @alex)">' +
        '<button type="submit" class="btn btn-primary btn-sm"><span>Ajouter</span></button>' +
      "</form>" +
      '<label class="social-share">' +
        '<input type="checkbox" id="socialShare"' + (social.sharePresence ? " checked" : "") + ">" +
        "<span>Partager mon jeu et ma musique</span>" +
      "</label>" +
    "</div>";

    const incomingBlock = incoming.length
      ? '<section class="social-section"><div class="social-section-head"><h3>Demandes reçues</h3><span class="discord-count">' + incoming.length + "</span></div>" +
        '<div class="friend-grid is-requests">' + incoming.map((person) => requestCardHTML(person, true)).join("") + "</div></section>"
      : "";

    const outgoingBlock = outgoing.length
      ? '<section class="social-section"><div class="social-section-head"><h3>Demandes envoyées</h3><span class="discord-count">' + outgoing.length + "</span></div>" +
        '<div class="friend-grid is-requests">' + outgoing.map((person) => requestCardHTML(person, false)).join("") + "</div></section>"
      : "";

    const friendsBlock = friends.length
      ? '<section class="social-section"><div class="social-section-head"><h3>Tes amis</h3><span class="social-section-note">' +
          esc(onlineFriends + (onlineFriends === 1 ? " ami en ligne" : " amis en ligne")) + "</span></div>" +
        '<div class="friend-grid">' + friends.map(friendCardHTML).join("") + "</div></section>"
      : '<section class="social-section"><div class="social-empty">' + icon("users") +
          "<div><strong>Ta liste d'amis est vide.</strong><span>Envoie une demande avec le pseudo Discord d'un ami qui utilise déjà OMNI. Il doit ouvrir OMNI pour accepter.</span></div>" +
        "</div></section>";

    const tip = social.sharePresence
      ? ""
      : '<div class="web-note social-note">' + icon("eye-off") +
          "<span><strong>Partage en pause.</strong> Tes amis te voient en ligne, mais pas le jeu ni la musique que tu lances.</span></div>";

    return metrics + (social.connected ? toolbar : socialBannerHTML(social)) +
      (social.connected ? "" : '<div class="social-offline">' + icon("alert") +
        "<span>La connexion sociale n'est pas encore active. Elle démarre automatiquement après la connexion Discord.</span></div>") +
      socialBannerHTML(social) + tip + incomingBlock + outgoingBlock + friendsBlock;
  }

  function renderCommunity() {
    const social = socialState();
    if (els.communityUsers) {
      els.communityUsers.textContent = social.users ? String(social.users) : "—";
    }
    if (els.communityOnline) {
      if (!social.available) {
        els.communityOnline.textContent = "Service social inactif";
      } else if (social.users) {
        els.communityOnline.textContent = social.online + (social.online === 1 ? " en ligne" : " en ligne");
      } else {
        els.communityOnline.textContent = "Connexion au service…";
      }
    }
    if (els.countFriends) {
      const waiting = socialPeople(social.incoming).length;
      els.countFriends.textContent = waiting ? String(waiting) : String(socialPeople(social.friends).length);
      els.countFriends.classList.toggle("is-alert", waiting > 0);
    }
    if (els.onboardingCommunity) {
      els.onboardingCommunity.textContent =
        social.available && social.users
          ? Number(social.users) + (Number(social.users) === 1 ? " membre OMNI" : " membres OMNI") +
            " · " + Number(social.online || 0) + " en ligne"
          : "";
    }
  }

  function renderOnboarding() {
    const onboarding = (state && state.onboarding) || {};
    const required = Boolean(onboarding.required);
    if (els.onboarding) {
      els.onboarding.hidden = !required;
      els.onboarding.classList.toggle("is-visible", required);
    }
    document.body.classList.toggle("is-gated", required);
    if (!required && els.onboardingStatus) {
      els.onboardingStatus.textContent = "";
    }
  }

  function applySocial(social) {
    if (!state || !social) return;
    state.social = social;
    if (els.countFriends) {
      renderCommunity();
    }
    const active = document.activeElement;
    const editing = active && active.closest && active.closest("#socialForm");
    if (view === "friends" && !editing && !document.querySelector("dialog[open]")) {
      renderPage();
      hydrateImages(document);
    }
  }

  async function refreshSocial(force) {
    if (socialRefreshing) return;
    socialRefreshing = true;
    try {
      const data = await api("/api/social");
      const social = data.social || {};
      const before = JSON.stringify({
        friends: socialPeople(socialState().friends),
        incoming: socialPeople(socialState().incoming),
        connected: socialState().connected,
      });
      const after = JSON.stringify({
        friends: socialPeople(social.friends),
        incoming: socialPeople(social.incoming),
        connected: social.connected,
      });
      state.social = social;
      renderCommunity();
      if (force || (view === "friends" && before !== after)) {
        applySocial(social);
      }
    } catch (error) {
      /* le service local peut être occupé */
    } finally {
      socialRefreshing = false;
    }
  }

  async function socialAction(action, payload, button) {
    setBusy(button, true);
    try {
      const data = await api("/api/social/" + action, payload);
      applySocial(data.social);
      if (data.message) toast("Amis OMNI", data.message, "success", null, 4200);
      refreshSocial(true);
    } catch (error) {
      toast("Action impossible", error.message, "error", null, 5200);
      refreshSocial(true);
    } finally {
      setBusy(button, false);
    }
  }

  async function submitSocialFriend(form) {
    const input = form.querySelector("#socialUsername");
    const value = input ? input.value.trim() : "";
    if (!value) {
      toast("Pseudo manquant", "Indique le pseudo Discord de ton ami.", "error", null, 4200);
      if (input) input.focus();
      return;
    }
    const button = form.querySelector('button[type="submit"]');
    setBusy(button, true);
    try {
      const data = await api("/api/social/add", { username: value });
      if (input) input.value = "";
      applySocial(data.social);
      toast("Amis OMNI", data.message || "Demande envoyée.", "success", null, 4600);
      refreshSocial(true);
    } catch (error) {
      toast("Demande impossible", error.message, "error", null, 5600);
      if (input) input.focus();
    } finally {
      setBusy(button, false);
    }
  }

  async function saveSocialServer(form) {
    const input = form.querySelector("#socialServerUrl");
    const value = input ? input.value.trim() : "";
    const button = form.querySelector('button[type="submit"]');
    setBusy(button, true);
    try {
      const data = await api("/api/social/config", { serverUrl: value });
      applySocial(data.social);
      toast(
        "Service social",
        value
          ? "Adresse enregistrée. OMNI se connecte à la communauté…"
          : "Fonctions sociales désactivées.",
        "success",
        null,
        4600
      );
      setTimeout(() => refreshSocial(true), 1600);
    } catch (error) {
      toast("Adresse invalide", error.message, "error", null, 5600);
    } finally {
      setBusy(button, false);
    }
  }


  /* ------------------------------------------------------------------ */
  /*  Hero                                                              */
  /* ------------------------------------------------------------------ */

  function featuredApps() {
    if (!state) return [];
    return state.featured.map(findApp).filter(Boolean);
  }

  function heroHTML(list) {
    if (!list.length) return "";
    if (heroIndex >= list.length) heroIndex = 0;
    const app = list[heroIndex];
    const favorite = Boolean(app.favorite);
    const size = sizeLabel(app.size);
    const art = artURL(app, "hero");
    const last = state.lastLaunched === app.id;
    const fallback = app.steamId
      ? '<span class="hero-mono">' + esc(initials(app.name)) + "</span>"
      : '<img class="hero-icon" data-icon="' + esc(iconURL(app)) + '" alt="">';

    return '<div class="hero" style="--hero-color:' + safeColor(app.color) + '">' +
      '<div class="hero-media"><div class="hero-fallback">' + fallback + "</div>" +
      (art ? '<img class="hero-img" data-media="' + esc(art) + '" alt="">' : "") +
      "</div>" +
      '<div class="hero-scrim"></div>' +
      '<div class="hero-content is-entering">' +
      '<div class="hero-tags">' +
      '<span class="hero-pill"><span class="source-dot" style="--dot:' + safeColor(app.sourceColor) + '"></span>' + esc(app.source) + "</span>" +
      (favorite ? '<span class="hero-pill">Favori</span>' : "") +
      (last ? '<span class="hero-pill">Dernier lancé</span>' : "") +
      (app.custom ? '<span class="hero-pill">Ajout personnel</span>' : "") +
      "</div>" +
      '<h2 class="hero-title">' + esc(app.name) + "</h2>" +
      '<p class="hero-sub"><span>' + esc(app.sub || app.source) + "</span>" +
      (size ? '<span class="dot-sep">·</span><span>' + esc(size) + "</span>" : "") +
      '<span class="dot-sep">·</span><span>Installé sur ce PC</span></p>' +
      '<div class="hero-actions">' +
      '<button type="button" class="btn btn-hero" data-id="' + esc(app.id) + '">' + icon("play") +
      "<span>" + (last ? "Reprendre" : "Jouer") + "</span></button>" +
      '<button type="button" class="hero-icon-btn' + (favorite ? " is-fav" : "") + '" data-fav="' + esc(app.id) + '" ' +
      'data-value="' + (favorite ? "0" : "1") + '" title="' + (favorite ? "Retirer des favoris" : "Ajouter aux favoris") + '" ' +
      'aria-label="' + (favorite ? "Retirer des favoris" : "Ajouter aux favoris") + '">' + icon("star") + "</button>" +
      '<button type="button" class="hero-icon-btn" data-hide="' + esc(app.id) + '" data-value="1" ' +
      'title="Masquer de l\'accueil" aria-label="Masquer ' + esc(app.name) + '">' + icon("eye-off") + "</button>" +
      "</div></div>" +
      '<div class="hero-pager">' +
      list.map((item, index) =>
        '<button type="button" class="hero-dot' + (index === heroIndex ? " is-active" : "") + '" ' +
        'data-hero-index="' + index + '" aria-label="Afficher ' + esc(item.name) + '"></button>'
      ).join("") +
      '<button type="button" class="hero-arrow" data-hero-step="-1" aria-label="Jeu précédent">' + icon("chevron-left") + "</button>" +
      '<button type="button" class="hero-arrow" data-hero-step="1" aria-label="Jeu suivant">' + icon("chevron-right") + "</button>" +
      "</div></div>";
  }

  function paintHero() {
    const list = featuredApps();
    if (!list.length) {
      els.heroSection.innerHTML = "";
      return;
    }
    else if (heroIndex >= list.length) heroIndex = 0;
    els.heroSection.innerHTML = heroHTML(list);
    hydrateImages(els.heroSection);
  }

  function startHeroTimer() {
    if (heroTimer) {
      clearInterval(heroTimer);
      heroTimer = null;
    }
    if (!state || view !== "home" || query.trim() || heroPaused || mq.matches) return;
    if (featuredApps().length < 2) return;
    heroTimer = setInterval(() => {
      const list = featuredApps();
      if (list.length < 2) return;
      heroIndex = (heroIndex + 1) % list.length;
      paintHero();
    }, 9000);
  }

  function stepHero(delta) {
    const list = featuredApps();
    if (!list.length) return;
    heroIndex = (heroIndex + delta + list.length) % list.length;
    paintHero();
    startHeroTimer();
  }

  function goHero(index) {
    const list = featuredApps();
    if (!list.length) return;
    heroIndex = Math.max(0, Math.min(list.length - 1, Number(index) || 0));
    paintHero();
    startHeroTimer();
  }

  /* ------------------------------------------------------------------ */
  /*  Paramètres                                                        */
  /* ------------------------------------------------------------------ */

  function renderThemeList() {
    if (!els.themeList) return;
    const themes = state && state.theme && Array.isArray(state.theme.themes) ? state.theme.themes : [];
    if (!themes.length) {
      els.themeList.innerHTML =
        '<div class="mini-empty">Aucun thème enregistré. Choisis deux couleurs puis clique sur Enregistrer.</div>';
      return;
    }
    const active = state.theme.active;
    els.themeList.innerHTML = themes.map((item) => {
      const first = normalizeHex(item.accent, "#8b5cf6");
      const second = normalizeHex(item.accent2, "#22d3ee");
      const current = active === item.id ? " is-active" : "";
      return '<div class="theme-chip' + current + '">' +
        '<button type="button" class="theme-chip-apply" data-theme-apply="' + esc(item.id) + '" title="Appliquer ' + esc(item.name) + '">' +
        '<span class="theme-chip-dot" style="background:linear-gradient(135deg,' + first + ',' + second + ')"></span>' +
        '<span>' + esc(item.name) + '</span></button>' +
        '<button type="button" class="theme-chip-del" data-theme-delete="' + esc(item.id) + '" data-theme-name="' + esc(item.name) + '" aria-label="Supprimer ' + esc(item.name) + '">' +
        icon("trash") + '</button></div>';
    }).join("");
  }

  function renderWallpaperStrip(background) {
    if (!els.wallpaperStrip) return;
    const images = (background && background.images) || [];
    if (!images.length) {
      els.wallpaperStrip.innerHTML =
        '<div class="wall-empty">Aucune photo. Choisis une ou plusieurs images pour créer ton ambiance.</div>';
      return;
    }
    els.wallpaperStrip.innerHTML = images.map((image) =>
      '<div class="wall-thumb"><img src="' + esc(image.url) + '" alt="" loading="lazy">' +
      '<button type="button" data-wallpaper-remove="' + esc(image.name) + '" title="Retirer" aria-label="Retirer cette photo">' +
      icon("x") + "</button></div>"
    ).join("");
  }

  function syncWallpaperControls(background) {
    if (!els.wallpaperControls) return;
    const bg = background || { mode: "none", images: [], motion: true, dim: 52, interval: 16 };
    const images = bg.images || [];
    const enabled = bg.mode !== "none" && images.length > 0;
    if (els.wallpaperCount) {
      els.wallpaperCount.textContent = images.length
        ? (images.length === 1 ? "1 photo" : images.length + " photos")
        : "Aucune photo";
    }
    if (els.wallpaperEnabled) {
      els.wallpaperEnabled.checked = enabled;
      els.wallpaperEnabled.disabled = !images.length;
    }
    if (els.wallpaperSlideshow) {
      els.wallpaperSlideshow.checked = bg.mode === "slideshow";
      els.wallpaperSlideshow.disabled = !enabled || images.length < 2;
    }
    if (els.wallpaperMotion) {
      els.wallpaperMotion.checked = bg.motion !== false;
      els.wallpaperMotion.disabled = !enabled;
    }
    if (els.wallpaperDim) {
      els.wallpaperDim.value = String(bg.dim == null ? 52 : bg.dim);
      els.wallpaperDim.disabled = !enabled;
    }
    if (els.wallpaperInterval) {
      els.wallpaperInterval.value = String(bg.interval || 16);
      els.wallpaperInterval.disabled = !enabled || bg.mode !== "slideshow";
    }
    if (els.wallpaperIntervalLabel) {
      els.wallpaperIntervalLabel.textContent = "Toutes les " + (bg.interval || 16) + " secondes";
    }
  }

  function renderWallpaperSettings(background) {
    const bg = background || (state && state.background) || null;
    renderWallpaperStrip(bg);
    syncWallpaperControls(bg);
  }

  function backgroundDraft() {
    const base = (state && state.background) || { images: [] };
    const images = base.images || [];
    const enabled = Boolean(els.wallpaperEnabled && els.wallpaperEnabled.checked) && images.length > 0;
    const slideshow = Boolean(els.wallpaperSlideshow && els.wallpaperSlideshow.checked) && images.length > 1;
    return {
      mode: enabled ? (slideshow ? "slideshow" : "photo") : "none",
      motion: Boolean(els.wallpaperMotion && els.wallpaperMotion.checked),
      dim: Number(els.wallpaperDim ? els.wallpaperDim.value : 52),
      interval: Number(els.wallpaperInterval ? els.wallpaperInterval.value : 16),
    };
  }

  function queueBackgroundSave() {
    if (!state || !state.background) return;
    const draft = backgroundDraft();
    const preview = Object.assign({}, state.background, draft);
    applyBackground(preview);
    syncWallpaperControls(preview);
    if (backgroundSaveTimer) clearTimeout(backgroundSaveTimer);
    backgroundSaveTimer = setTimeout(async () => {
      backgroundSaveTimer = null;
      try {
        const data = await api("/api/background/settings", draft);
        if (!state) return;
        state.background = data.state.background;
        applyBackground(data.state.background);
        syncWallpaperControls(data.state.background);
      } catch (error) {
        toast("Fond impossible", error.message, "error", null, 5200);
        if (state) {
          applyBackground(state.background);
          renderWallpaperSettings(state.background);
        }
      }
    }, 360);
  }

  async function pickWallpaper() {
    setBusy(els.wallpaperAddBtn, true);
    try {
      const data = await api("/api/background/pick", {});
      if (data.canceled) return;
      applyState(data.state);
      const added = Number(data.added) || 0;
      const skipped = Number(data.skipped) || 0;
      const suffix = skipped ? " · " + skipped + " fichier(s) ignoré(s)" : "";
      toast(
        added > 1 ? "Photos ajoutées" : "Photo ajoutée",
        (added > 1 ? added + " photos sont prêtes" : "Ta photo est prête") + suffix + ".",
        "success",
        null,
        4600
      );
    } catch (error) {
      toast("Ajout impossible", error.message, "error", null, 5600);
    } finally {
      setBusy(els.wallpaperAddBtn, false);
    }
  }

  async function removeWallpaper(name) {
    if (!name) return;
    if (!window.confirm("Retirer cette photo du fond ?\n\nLe fichier copié dans OMNI sera supprimé.")) return;
    try {
      const data = await api("/api/background/remove", { name });
      applyState(data.state);
      toast("Photo retirée", "Le fond a été mis à jour.", "info", null, 2800);
    } catch (error) {
      toast("Suppression impossible", error.message, "error");
    }
  }

  function renderSettingsLists() {
    if (!state || !els.customList || !els.hiddenList) return;

    if (state.custom.length) {
      els.customList.innerHTML = state.custom.map((item) =>
        '<div class="mini-row"><span class="mini-row-name"><strong>' + esc(item.name) + "</strong><small>" +
        (item.category === "game" ? "Jeu ajouté" : "Application ajoutée") + "</small></span>" +
        '<button type="button" class="mini-action is-danger" data-remove-custom="' + esc(item.id) + '" ' +
        'title="Retirer" aria-label="Retirer ' + esc(item.name) + '">' + icon("trash") + "</button></div>"
      ).join("");
    } else {
      els.customList.innerHTML = '<div class="mini-empty">Aucun ajout personnel pour le moment.</div>';
    }

    if (state.hidden.length) {
      els.hiddenList.innerHTML = state.hidden.map((item) =>
        '<div class="mini-row"><span class="mini-row-name"><strong>' + esc(item.name) + "</strong><small>" +
        esc(item.source || (item.category === "game" ? "Jeu" : "Application")) + "</small></span>" +
        '<button type="button" class="mini-action" data-unhide="' + esc(item.id) + '" ' +
        'title="Restaurer" aria-label="Restaurer ' + esc(item.name) + '">' + icon("eye") + "</button></div>"
      ).join("");
    } else {
      els.hiddenList.innerHTML = '<div class="mini-empty">Rien n\'est masqué.</div>';
    }

    renderThemeList();
    renderWallpaperSettings();
  }

  function syncSearchBox() {
    if (!els.searchInput) return;
    const box = els.searchInput.closest(".search");
    if (box) box.classList.toggle("has-value", els.searchInput.value.length > 0);
  }

  function setView(next) {
    if (!VIEWS.includes(next)) return;
    document.querySelectorAll("dialog[open]").forEach((dialog) => dialog.close());
    view = next;
    sourceFilter = "all";
    query = "";
    if (els.searchInput) els.searchInput.value = "";
    syncSearchBox();
    heroIndex = 0;
    renderAll();
    if (els.scroll) els.scroll.scrollTo({ top: 0, behavior: mq.matches ? "auto" : "smooth" });
  }

  /* ------------------------------------------------------------------ */
  /*  Actions                                                           */
  /* ------------------------------------------------------------------ */

  async function launch(appId) {
    if (!appId || launching.has(appId)) return;
    const app = findApp(appId);
    if (!app) return;

    launching.add(appId);
    $$("[data-id]").forEach((node) => {
      if (node.dataset.id === appId) node.classList.add("is-launching");
    });

    try {
      await api("/api/launch", { id: appId });
      toast("C'est parti", app.name + " démarre…", "success", null, 2600);
    } catch (error) {
      toast("Lancement impossible", error.message, "error", null, 5600);
    } finally {
      setTimeout(() => {
        launching.delete(appId);
        $$("[data-id]").forEach((node) => {
          if (node.dataset.id === appId) node.classList.remove("is-launching");
        });
      }, 1300);
    }
  }

  async function openWebService(serviceId) {
    if (!serviceId) return;
    try {
      const data = await api("/api/web/open", { id: serviceId });
      toast("Fenêtre ouverte", data.name + " s'ouvre avec ta session OMNI.", "success", null, 3200);
    } catch (error) {
      toast("Ouverture impossible", error.message, "error", null, 5200);
    }
  }

  async function openWebUrl(rawUrl) {
    const value = String(rawUrl || "").trim();
    if (!value) {
      toast("Adresse manquante", "Saisis un site, une vidéo ou une recherche.", "error", null, 3600);
      const emptyInput = document.getElementById("webUrl");
      if (emptyInput) emptyInput.focus();
      return;
    }

    const button = document.getElementById("webGo");
    setBusy(button, true);
    try {
      const data = await api("/api/web/open", { url: value });
      toast("Navigateur OMNI", (data.name || "La page") + " s'ouvre dans ton navigateur.", "success", null, 3600);
    } catch (error) {
      toast("Ouverture impossible", error.message, "error", null, 5200);
    } finally {
      setBusy(button, false);
    }
  }

  function stopDiscordPolling() {
    if (discordPollTimer) {
      clearInterval(discordPollTimer);
      discordPollTimer = null;
    }
    discordPollUntil = 0;
  }

  function startDiscordPolling() {
    discordPollUntil = Date.now() + 5 * 60 * 1000;
    if (discordPollTimer) return;
    discordPollTimer = setInterval(async () => {
      if (Date.now() > discordPollUntil) {
        stopDiscordPolling();
        return;
      }
      try {
        const status = await api("/api/discord/status");
        const discord = (status.accounts && status.accounts.discord) || {};
        if (!discord.connected) return;
        const full = await api("/api/state");
        applyState(full.state);
        stopDiscordPolling();
        toast(
          "Discord connecté",
          "Tes comptes liés sont maintenant visibles dans OMNI.",
          "success",
          null,
          5600
        );
      } catch (error) {
        /* le serveur peut être momentanément occupé */
      }
    }, 1800);
  }

  async function startDiscordLogin(button) {
    setBusy(button, true);
    try {
      await api("/api/discord/start", {});
      toast(
        "Connexion Discord",
        "Termine la connexion dans ton navigateur. OMNI se met à jour automatiquement.",
        "info",
        null,
        7200
      );
      startDiscordPolling();
    } catch (error) {
      toast("Connexion impossible", error.message, "error", null, 6000);
    } finally {
      setBusy(button, false);
    }
  }

  async function refreshDiscord(button) {
    setBusy(button, true);
    try {
      const data = await api("/api/discord/refresh", {});
      applyState(data.state);
      const discord = (data.state.accounts && data.state.accounts.discord) || {};
      const count = Array.isArray(discord.connections) ? discord.connections.length : 0;
      toast(
        "Comptes actualisés",
        count
          ? count + (count === 1 ? " compte lié récupéré." : " comptes liés récupérés.")
          : "Aucun compte lié trouvé pour l'instant.",
        "success",
        null,
        4200
      );
    } catch (error) {
      if (error.state) applyState(error.state);
      toast("Actualisation impossible", error.message, "error", null, 6000);
    } finally {
      setBusy(button, false);
    }
  }

  async function logoutDiscord(button) {
    const confirmed = window.confirm(
      "Déconnecter Discord d'OMNI ?\n\n" +
      "Tes sessions Crunchyroll, ADN, Spotify et YouTube restent intactes."
    );
    if (!confirmed) return;
    setBusy(button, true);
    try {
      const data = await api("/api/discord/logout", {});
      applyState(data.state);
      stopDiscordPolling();
      toast("Discord déconnecté", "OMNI a supprimé les jetons Discord de ce PC.", "info", null, 4400);
    } catch (error) {
      toast("Déconnexion impossible", error.message, "error", null, 5200);
    } finally {
      setBusy(button, false);
    }
  }

  async function saveDiscordConfig(form) {
    const input = form.querySelector("#discordClientId");
    const value = input ? input.value.trim() : "";
    if (!/^\d{15,25}$/.test(value)) {
      if (input) {
        input.classList.add("is-invalid");
        input.focus();
      }
      toast("Application ID invalide", "Copie l'identifiant numérique de ton application Discord.", "error", null, 5200);
      return;
    }
    const submit = form.querySelector('button[type="submit"]');
    setBusy(submit, true);
    try {
      const data = await api("/api/discord/config", { clientId: value });
      discordSetupOpen = false;
      applyState(data.state);
      toast("Discord configuré", "Tu peux maintenant te connecter avec ton compte Discord.", "success", null, 5200);
    } catch (error) {
      if (input) input.classList.add("is-invalid");
      toast("Configuration impossible", error.message, "error", null, 5600);
    } finally {
      setBusy(submit, false);
    }
  }

  async function resetDiscordConfig(button) {
    const confirmed = window.confirm(
      "Revenir à l'application Discord OMNI par défaut ?\n\n" +
      "Cela déconnecte aussi ton compte Discord d'OMNI. Tes services streaming ne sont pas touchés."
    );
    if (!confirmed) return;
    setBusy(button, true);
    try {
      const data = await api("/api/discord/config", { clientId: "" });
      discordSetupOpen = false;
      applyState(data.state);
      toast("Application OMNI restaurée", "Tu peux te connecter avec Discord en un clic.", "success", null, 4600);
    } catch (error) {
      toast("Réinitialisation impossible", error.message, "error", null, 5200);
    } finally {
      setBusy(button, false);
    }
  }

  function changeDiscordConfig() {
    discordSetupOpen = true;
    renderPage();
    if (els.scroll) els.scroll.scrollTo({ top: 0, behavior: mq.matches ? "auto" : "smooth" });
  }

  function cancelDiscordSetup() {
    discordSetupOpen = false;
    renderPage();
  }

  function fallbackCopy(text, done) {
    try {
      const area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      document.execCommand("copy");
      area.remove();
      done();
    } catch (error) {
      toast("Copie impossible", "Sélectionne l'adresse à la main.", "error", null, 4200);
    }
  }

  function copyText(value) {
    const text = String(value || "");
    if (!text) return;
    const done = () => toast("Adresse copiée", text, "success", null, 3200);
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(done).catch(() => fallbackCopy(text, done));
    } else {
      fallbackCopy(text, done);
    }
  }

  async function toggleFavorite(appId, value) {
    if (!appId) return;
    const app = findApp(appId);
    const name = app ? app.name : "Cet élément";
    try {
      const data = await api("/api/favorite", { id: appId, value: Boolean(value) });
      applyState(data.state);
      toast(
        value ? "Ajouté aux favoris" : "Retiré des favoris",
        name,
        value ? "success" : "info",
        null,
        2400
      );
    } catch (error) {
      toast("Impossible de modifier les favoris", error.message, "error");
    }
  }

  async function toggleHidden(appId, value) {
    if (!appId) return;
    const app = findApp(appId) || (state ? state.hidden.find((item) => item.id === appId) : null);
    const name = app ? app.name : "Cet élément";
    try {
      const data = await api("/api/hide", { id: appId, value: Boolean(value) });
      applyState(data.state);
      if (value) {
        toast("Masqué", name + " a été rangé dans les paramètres.", "info", {
          label: "Annuler",
          onClick: () => toggleHidden(appId, false),
        }, 5200);
      } else {
        toast("Restauré", name + " est de retour dans la bibliothèque.", "success", null, 2800);
      }
    } catch (error) {
      toast("Impossible de masquer cet élément", error.message, "error");
    }
  }

  async function removeCustom(appId) {
    if (!appId || !state) return;
    const item = state.custom.find((entry) => entry.id === appId);
    if (!item) return;
    const confirmed = window.confirm(
      "Retirer « " + item.name + " » d'OMNI ?\n\nLe fichier ne sera pas supprimé de ton PC."
    );
    if (!confirmed) return;
    try {
      const data = await api("/api/custom/remove", { id: appId });
      applyState(data.state);
      toast("Retiré d'OMNI", item.name + " a été retiré de la bibliothèque.", "info");
    } catch (error) {
      toast("Suppression impossible", error.message, "error");
    }
  }

  async function rescan(button) {
    const target = button || els.refreshBtn;
    setBusy(target, true);
    try {
      const data = await api("/api/rescan", {});
      applyState(data.state);
      const meta = data.state.meta || {};
      toast(
        "Bibliothèque actualisée",
        (meta.games || 0) + " jeux et " + (meta.apps || 0) + " applications détectés.",
        "success",
        null,
        4200
      );
    } catch (error) {
      toast("Scan impossible", error.message, "error", null, 5200);
    } finally {
      setBusy(target, false);
    }
  }

  async function createShortcut() {
    const button = els.shortcutBtn;
    setBusy(button, true);
    try {
      const data = await api("/api/shortcut", {});
      toast(
        "Raccourci créé",
        data.path ? "Sur ton Bureau : " + basename(data.path) : "OMNI est maintenant sur ton Bureau.",
        "success",
        null,
        5200
      );
    } catch (error) {
      toast("Création impossible", error.message, "error", null, 5200);
    } finally {
      setBusy(button, false);
    }
  }

  async function openFolder() {
    try {
      await api("/api/openfolder", {});
    } catch (error) {
      toast("Dossier introuvable", error.message, "error");
    }
  }

  async function browseFile() {
    const button = els.browseBtn;
    setBusy(button, true);
    try {
      const data = await api("/api/browse", {});
      if (data.path) {
        els.addPath.value = data.path;
        els.addPath.classList.remove("is-invalid");
        if (!els.addName.value.trim()) els.addName.value = filenameStem(data.path);
      }
    } catch (error) {
      toast("Sélecteur indisponible", error.message, "error", null, 5200);
    } finally {
      setBusy(button, false);
    }
  }

  /* ------------------------------------------------------------------ */
  /*  Fenêtre d'ajout                                                   */
  /* ------------------------------------------------------------------ */

  let addCategory = "game";

  function setAddCategory(category) {
    addCategory = category === "app" ? "app" : "game";
    $$("#addType [data-type]").forEach((button) => {
      button.classList.toggle("is-active", button.dataset.type === addCategory);
    });
    if (els.addName) {
      els.addName.placeholder = addCategory === "app" ? "Ex. Discord" : "Ex. Minecraft";
    }
  }

  function openAdd(category) {
    if (!els.addDialog || !els.addForm) return;
    if (els.settingsDialog && els.settingsDialog.open) els.settingsDialog.close();
    if (els.addDialog.open) els.addDialog.close();
    els.addForm.reset();
    els.addPath.classList.remove("is-invalid");
    setAddCategory(category || "game");
    els.addDialog.showModal();
    setTimeout(() => {
      if (els.addName) els.addName.focus();
    }, 80);
  }

  async function submitAdd(event) {
    event.preventDefault();
    const pathValue = els.addPath.value.trim();
    const nameValue = els.addName.value.trim();
    if (!pathValue) {
      els.addPath.classList.add("is-invalid");
      els.addPath.focus();
      toast("Fichier manquant", "Choisis le programme ou le jeu à lancer.", "error", null, 4200);
      return;
    }

    const known = new Set((state ? state.custom : []).map((item) => item.id));
    setBusy(els.addSubmit, true);
    try {
      const data = await api("/api/custom/add", {
        name: nameValue,
        path: pathValue,
        args: els.addArgs.value.trim(),
        category: addCategory,
      });
      const added = data.state.custom.find((item) => !known.has(item.id));
      applyState(data.state);
      if (els.addDialog.open) els.addDialog.close();
      toast(
        "Ajouté à OMNI",
        (added ? added.name : (nameValue || filenameStem(pathValue) || "Ton élément")) + " est prêt à être lancé.",
        "success",
        null,
        4200
      );
    } catch (error) {
      els.addPath.classList.add("is-invalid");
      toast("Ajout impossible", error.message, "error", null, 5600);
    } finally {
      setBusy(els.addSubmit, false);
    }
  }

  /* ------------------------------------------------------------------ */
  /*  Recherche, paramètres, fermeture                                  */
  /* ------------------------------------------------------------------ */

  function clearSearch() {
    query = "";
    if (els.searchInput) els.searchInput.value = "";
    syncSearchBox();
    renderAll();
    if (els.searchInput) els.searchInput.focus();
  }

  function openSettings() {
    if (!els.settingsDialog) return;
    if (els.addDialog && els.addDialog.open) els.addDialog.close();
    renderSettingsLists();
    if (state && state.theme) applyTheme(state.theme, true);
    else syncAccentButtons();
    renderWallpaperSettings();
    if (!els.settingsDialog.open) els.settingsDialog.showModal();
  }

  async function quitApp() {
    if (quitting) return;
    const confirmed = window.confirm("Fermer OMNI ?\n\nTes jeux et applications resteront ouverts.");
    if (!confirmed) return;
    quitting = true;
    try {
      await api("/api/quit", {});
    } catch (error) {
      /* le serveur peut couper avant la réponse */
    }
    if (els.boot) {
      els.boot.classList.remove("is-hidden", "is-error");
      els.boot.classList.add("is-bye");
      if (els.bootSub) els.bootSub.textContent = "À bientôt.";
      if (els.bootBar) els.bootBar.style.display = "none";
    }
    setTimeout(() => {
      try {
        window.close();
      } catch (error) {
        /* ignore */
      }
    }, 900);
  }

  /* ------------------------------------------------------------------ */
  /*  Démarrage et heartbeat                                            */
  /* ------------------------------------------------------------------ */

  let heartbeatTimer = null;

  function ping() {
    api("/api/ping", {}).catch(() => {
      /* le watchdog s'en occupe */
    });
  }

  function startHeartbeat() {
    if (heartbeatTimer) return;
    ping();
    heartbeatTimer = setInterval(ping, 15000);
  }

  function bootReady() {
    if (els.bootSub) els.bootSub.textContent = "Bibliothèque prête.";
    setTimeout(() => {
      if (els.boot) els.boot.classList.add("is-hidden");
    }, 260);
    startHeartbeat();
    if (!socialTimer) {
      socialTimer = setInterval(() => refreshSocial(false), 12000);
    }
    refreshSocial(true);
  }

  function bootError(error) {
    if (els.boot) {
      els.boot.classList.remove("is-hidden");
      els.boot.classList.add("is-error");
      if (!els.boot.dataset.retry) {
        els.boot.dataset.retry = "1";
        const button = document.createElement("button");
        button.type = "button";
        button.className = "btn btn-glass boot-retry";
        button.innerHTML = icon("refresh") + "<span>Réessayer</span>";
        button.addEventListener("click", () => window.location.reload());
        els.boot.appendChild(button);
      }
    }
    if (els.bootSub) {
      els.bootSub.textContent = "Connexion au serveur OMNI impossible. " + (error && error.message ? error.message : "");
    }
    if (els.bootBar) els.bootBar.style.display = "none";
  }

  async function loadState() {
    try {
      const data = await api("/api/state");
      applyState(data.state);
      bootReady();
    } catch (error) {
      bootError(error);
    }
  }

  /* ------------------------------------------------------------------ */
  /*  Événements                                                        */
  /* ------------------------------------------------------------------ */

  function onDocumentClick(event) {
    const target = event.target instanceof Element ? event.target : null;
    if (!target) return;

    const closeButton = target.closest("[data-close]");
    if (closeButton) {
      const dialog = closeButton.closest("dialog");
      if (dialog) dialog.close();
      return;
    }

    const copyButton = target.closest("[data-copy]");
    if (copyButton) {
      event.preventDefault();
      copyText(copyButton.dataset.copy);
      return;
    }

    const favButton = target.closest("[data-fav]");
    if (favButton) {
      event.preventDefault();
      event.stopPropagation();
      toggleFavorite(favButton.dataset.fav, favButton.dataset.value !== "0");
      return;
    }

    const hideButton = target.closest("[data-hide]");
    if (hideButton) {
      event.preventDefault();
      event.stopPropagation();
      toggleHidden(hideButton.dataset.hide, hideButton.dataset.value !== "0");
      return;
    }

    const unhideButton = target.closest("[data-unhide]");
    if (unhideButton) {
      event.preventDefault();
      toggleHidden(unhideButton.dataset.unhide, false);
      return;
    }

    const removeButton = target.closest("[data-remove-custom]");
    if (removeButton) {
      event.preventDefault();
      removeCustom(removeButton.dataset.removeCustom);
      return;
    }

    const webButton = target.closest("[data-web]");
    if (webButton) {
      event.preventDefault();
      openWebService(webButton.dataset.web);
      return;
    }

    const webUrlButton = target.closest("[data-web-url]");
    if (webUrlButton) {
      event.preventDefault();
      openWebUrl(webUrlButton.dataset.webUrl);
      return;
    }

    const heroStep = target.closest("[data-hero-step]");
    if (heroStep) {
      stepHero(Number(heroStep.dataset.heroStep) || 0);
      return;
    }

    const heroDot = target.closest("[data-hero-index]");
    if (heroDot) {
      goHero(heroDot.dataset.heroIndex);
      return;
    }

    const filterButton = target.closest("[data-filter]");
    if (filterButton) {
      sourceFilter = filterButton.dataset.filter || "all";
      renderAll();
      if (els.scroll) els.scroll.scrollTo({ top: 0, behavior: mq.matches ? "auto" : "smooth" });
      return;
    }

    const gotoButton = target.closest("[data-goto]");
    if (gotoButton) {
      setView(gotoButton.dataset.goto);
      return;
    }

    const viewButton = target.closest("[data-view]");
    if (viewButton) {
      setView(viewButton.dataset.view);
      return;
    }

    const sourceButton = target.closest("[data-source]");
    if (sourceButton) {
      view = "games";
      sourceFilter = sourceButton.dataset.source || "all";
      query = "";
      if (els.searchInput) els.searchInput.value = "";
      syncSearchBox();
      heroIndex = 0;
      renderAll();
      if (els.scroll) els.scroll.scrollTo({ top: 0, behavior: mq.matches ? "auto" : "smooth" });
      return;
    }

    const socialButton = target.closest("[data-social]");
    if (socialButton) {
      event.preventDefault();
      const action = socialButton.dataset.social;
      const friendId = socialButton.dataset.friendId || "";
      if (action === "retry") {
        socialAction("retry", {}, socialButton);
      } else if (action === "accept") {
        socialAction("respond", { id: friendId, accept: true }, socialButton);
      } else if (action === "decline") {
        socialAction("respond", { id: friendId, accept: false }, socialButton);
      } else if (action === "remove") {
        socialAction("remove", { id: friendId }, socialButton);
      }
      return;
    }

    const actionButton = target.closest("[data-action]");
    if (actionButton) {
      const action = actionButton.dataset.action;
      if (action === "clear-search") {
        clearSearch();
      } else if (action === "clear-filter") {
        sourceFilter = "all";
        renderAll();
      } else if (action === "add" || action === "add-game") {
        openAdd("game");
      } else if (action === "add-app") {
        openAdd("app");
      } else if (action === "rescan") {
        rescan();
      } else if (action === "shortcut") {
        createShortcut();
      } else if (action === "folder") {
        openFolder();
      } else if (action === "settings") {
        openSettings();
      } else if (action === "quit") {
        quitApp();
      } else if (action === "discord-login") {
        startDiscordLogin(actionButton);
      } else if (action === "discord-refresh") {
        refreshDiscord(actionButton);
      } else if (action === "discord-logout") {
        logoutDiscord(actionButton);
      } else if (action === "discord-change") {
        changeDiscordConfig();
      } else if (action === "discord-cancel-setup") {
        cancelDiscordSetup();
      } else if (action === "discord-reset") {
        resetDiscordConfig(actionButton);
      }
      return;
    }

    const themeApplyButton = target.closest("[data-theme-apply]");
    if (themeApplyButton) {
      event.preventDefault();
      applySavedTheme(themeApplyButton.dataset.themeApply);
      return;
    }

    const themeDeleteButton = target.closest("[data-theme-delete]");
    if (themeDeleteButton) {
      event.preventDefault();
      deleteTheme(themeDeleteButton.dataset.themeDelete, themeDeleteButton.dataset.themeName || "ce thème");
      return;
    }

    const wallpaperRemoveButton = target.closest("[data-wallpaper-remove]");
    if (wallpaperRemoveButton) {
      event.preventDefault();
      removeWallpaper(wallpaperRemoveButton.dataset.wallpaperRemove);
      return;
    }

    const card = target.closest("[data-id]");
    if (card && !document.querySelector("dialog[open]")) {
      launch(card.dataset.id);
    }
  }

  function onKeydown(event) {
    const key = String(event.key || "").toLowerCase();
    if ((event.ctrlKey || event.metaKey) && key === "k") {
      event.preventDefault();
      if (els.searchInput) {
        els.searchInput.focus();
        els.searchInput.select();
      }
      return;
    }

    if (event.key === "Escape") {
      if (!document.querySelector("dialog[open]") && (query || (els.searchInput && els.searchInput.value))) {
        clearSearch();
      }
      return;
    }

    if ((event.key === "Enter" || event.key === " ") && !document.querySelector("dialog[open]")) {
      const target = event.target instanceof Element ? event.target : null;
      const card = target ? target.closest(".game-card[data-id], .app-card[data-id], .web-card[data-web]") : null;
      if (card && target === card) {
        event.preventDefault();
        if (card.dataset.web) openWebService(card.dataset.web);
        else launch(card.dataset.id);
      }
    }
  }

  function bindEvents() {
    if (els.searchInput) {
      els.searchInput.addEventListener("input", () => {
        const wasSearching = Boolean(query.trim());
        query = els.searchInput.value;
        syncSearchBox();
        renderAll();
        if (!wasSearching && query.trim() && els.scroll) {
          els.scroll.scrollTo({ top: 0, behavior: mq.matches ? "auto" : "smooth" });
        }
      });
    }

    if (els.searchClear) {
      els.searchClear.addEventListener("click", (event) => {
        event.preventDefault();
        clearSearch();
      });
    }

    if (els.addBtn) els.addBtn.addEventListener("click", () => openAdd("game"));
    if (els.refreshBtn) els.refreshBtn.addEventListener("click", () => rescan(els.refreshBtn));
    if (els.settingsBtn) els.settingsBtn.addEventListener("click", openSettings);
    if (els.profileBtn) els.profileBtn.addEventListener("click", () => setView("accounts"));
    if (els.quitBtn) els.quitBtn.addEventListener("click", quitApp);
    if (els.quitBtn2) els.quitBtn2.addEventListener("click", quitApp);
    if (els.browseBtn) els.browseBtn.addEventListener("click", browseFile);
    if (els.rescanBtn) els.rescanBtn.addEventListener("click", () => rescan(els.rescanBtn));
    if (els.shortcutBtn) els.shortcutBtn.addEventListener("click", createShortcut);
    if (els.folderBtn) els.folderBtn.addEventListener("click", openFolder);
    if (els.addForm) els.addForm.addEventListener("submit", submitAdd);

    document.addEventListener("submit", (event) => {
      const form = event.target;
      if (form instanceof HTMLFormElement && form.id === "webForm") {
        event.preventDefault();
        const input = form.querySelector("#webUrl");
        openWebUrl(input ? input.value : "");
      }
      if (form instanceof HTMLFormElement && form.id === "discordConfigForm") {
        event.preventDefault();
        saveDiscordConfig(form);
      }
      if (form instanceof HTMLFormElement && form.id === "socialForm") {
        event.preventDefault();
        submitSocialFriend(form);
      }
      if (form instanceof HTMLFormElement && form.id === "socialServerForm") {
        event.preventDefault();
        saveSocialServer(form);
      }
    });

    if (els.onboardingLogin) {
      els.onboardingLogin.addEventListener("click", () => {
        if (els.onboardingStatus) {
          els.onboardingStatus.textContent = "Autorise OMNI dans ton navigateur, puis reviens ici.";
        }
        startDiscordLogin(els.onboardingLogin);
      });
    }

    document.addEventListener("change", (event) => {
      const input = event.target;
      if (input instanceof HTMLInputElement && input.id === "socialShare") {
        socialAction("presence", { share: input.checked }, input);
      }
    });

    if (els.addPath) {
      els.addPath.addEventListener("input", () => els.addPath.classList.remove("is-invalid"));
    }

    if (els.addType) {
      els.addType.addEventListener("click", (event) => {
        const target = event.target instanceof Element ? event.target.closest("[data-type]") : null;
        if (target) setAddCategory(target.dataset.type);
      });
    }

    if (els.accentPicker) {
      els.accentPicker.addEventListener("click", (event) => {
        const target = event.target instanceof Element ? event.target.closest("[data-accent]") : null;
        if (target) applyPreset(target.dataset.accent);
      });
    }

    [els.themeAccent, els.themeAccent2].forEach((input) => {
      if (input) input.addEventListener("input", previewCustomTheme);
    });

    if (els.themeName) {
      els.themeName.addEventListener("input", () => {
        updateThemePreview(
          normalizeHex(els.themeAccent && els.themeAccent.value, "#8b5cf6"),
          normalizeHex(els.themeAccent2 && els.themeAccent2.value, "#22d3ee"),
          els.themeName.value.trim() || "Ton thème"
        );
      });
    }

    if (els.themeApplyBtn) els.themeApplyBtn.addEventListener("click", applyCustomTheme);
    if (els.themeSaveBtn) els.themeSaveBtn.addEventListener("click", saveCustomTheme);
    if (els.wallpaperAddBtn) els.wallpaperAddBtn.addEventListener("click", pickWallpaper);

    [els.wallpaperEnabled, els.wallpaperSlideshow, els.wallpaperMotion].forEach((input) => {
      if (input) input.addEventListener("change", queueBackgroundSave);
    });

    [els.wallpaperDim, els.wallpaperInterval].forEach((input) => {
      if (input) input.addEventListener("input", queueBackgroundSave);
    });

    $$("dialog.modal").forEach((dialog) => {
      dialog.addEventListener("click", (event) => {
        if (event.target === dialog) dialog.close();
      });
    });

    if (els.heroSection) {
      els.heroSection.addEventListener("mouseenter", () => {
        heroPaused = true;
        startHeroTimer();
      });
      els.heroSection.addEventListener("mouseleave", () => {
        heroPaused = false;
        startHeroTimer();
      });
    }

    document.addEventListener("click", onDocumentClick);
    document.addEventListener("keydown", onKeydown);
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden) ping();
    });
  }

  /* ------------------------------------------------------------------ */
  /*  Initialisation                                                    */
  /* ------------------------------------------------------------------ */

  function cacheElements() {
    [
      "boot", "bootSub", "shell", "countGames", "countApps", "countWeb", "countFavorites",
      "countAccounts", "sourceSteam", "sourceEpic", "sourceOther", "settingsBtn", "profileBtn", "quitBtn",
      "userName", "avatar", "profileSub", "searchInput", "searchClear", "refreshBtn", "addBtn",
      "clock", "date", "scroll", "pageHead", "heroSection", "quickSection",
      "librarySection", "appsSection", "webSection", "emptyState", "footerVersion", "toasts",
      "addDialog", "addForm", "addName", "addPath", "browseBtn", "addArgs",
      "addType", "addSubmit", "settingsDialog", "accentPicker", "rescanBtn",
      "shortcutBtn", "folderBtn", "customList", "hiddenList", "settingsVersion",
      "quitBtn2", "themePreview", "themePreviewName", "themePreviewColors",
      "themeAccent", "themeAccent2", "themeApplyBtn", "themeName", "themeSaveBtn",
      "themeList", "wallpaper", "wallpaperA", "wallpaperB", "wallpaperStrip",
      "wallpaperCount", "wallpaperAddBtn", "wallpaperControls", "wallpaperEnabled",
      "wallpaperSlideshow", "wallpaperMotion", "wallpaperDim", "wallpaperInterval",
      "wallpaperIntervalLabel",
      "onboarding", "onboardingLogin", "onboardingStatus", "communityUsers",
      "communityOnline", "countFriends", "onboardingCommunity",
    ].forEach((id) => {
      els[id] = document.getElementById(id);
    });
    if (els.boot) els.bootBar = $(".boot-bar", els.boot);
  }

  function init() {
    cacheElements();
    if (!els.searchInput) return;

    let storedTheme = null;
    try {
      storedTheme = JSON.parse(localStorage.getItem("omni-theme") || "null");
    } catch (error) {
      storedTheme = null;
    }
    if (storedTheme && storedTheme.accent) {
      setPalette(storedTheme.accent, storedTheme.accent2);
      document.documentElement.dataset.accent = storedTheme.active || "custom";
      if (els.themeAccent) els.themeAccent.value = normalizeHex(storedTheme.accent, "#8b5cf6");
      if (els.themeAccent2) els.themeAccent2.value = normalizeHex(storedTheme.accent2, "#22d3ee");
      updateThemePreview(storedTheme.accent, storedTheme.accent2, "Ton thème");
    }
    syncAccentButtons();
    bindEvents();
    renderClock();
    setInterval(renderClock, 15000);
    loadState();
  }

  init();
})();
