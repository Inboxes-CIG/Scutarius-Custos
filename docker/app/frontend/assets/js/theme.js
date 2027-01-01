/* Scutarius Custos theme + language handling — same model as Scutarius WebGUI:
   5 designs (ops, nightwatch, daylight, ironclad, terra) x light/dark,
   persisted in localStorage (scutarius-theme / scutarius-design),
   applied to <html> before first paint, "themechange" event for charts.
   Language (de/en) follows the same pattern: custos-lang in localStorage,
   start value from the browser language, applied before first paint. */
(function () {
  "use strict";

  var STORAGE_KEY = "scutarius-theme";
  var DESIGN_KEY = "scutarius-design";
  var LANG_KEY = "custos-lang";
  var DESIGNS = ["ops", "nightwatch", "daylight", "ironclad", "terra"];
  var LANGS = ["de", "en"];
  var root = document.documentElement;

  function validMode(value) {
    return value === "light" || value === "dark";
  }

  function validDesign(value) {
    return DESIGNS.indexOf(value) !== -1;
  }

  function validLang(value) {
    return LANGS.indexOf(value) !== -1;
  }

  function saved(key, valid) {
    try {
      var value = window.localStorage.getItem(key);
      if (valid(value)) return value;
    } catch (err) { /* localStorage may be blocked */ }
    return null;
  }

  function store(key, value) {
    try { window.localStorage.setItem(key, value); } catch (err) { /* ignore */ }
  }

  function systemTheme() {
    try {
      if (window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches) {
        return "light";
      }
    } catch (err) { /* ignore */ }
    return "dark";
  }

  function systemLang() {
    try {
      var lang = (navigator.language || "de").toLowerCase();
      return lang.indexOf("en") === 0 ? "en" : "de";
    } catch (err) {
      return "de";
    }
  }

  function currentMode() {
    var value = root.getAttribute("data-theme");
    return validMode(value) ? value : "dark";
  }

  function currentDesign() {
    var value = root.getAttribute("data-design");
    return validDesign(value) ? value : "ops";
  }

  function currentLang() {
    var value = root.getAttribute("lang") || "";
    if (validLang(value)) return value;
    return saved(LANG_KEY, validLang) || systemLang();
  }

  function emitTheme() {
    try {
      document.dispatchEvent(new CustomEvent("themechange", {
        detail: { mode: currentMode(), design: currentDesign() },
      }));
    } catch (err) { /* ignore */ }
  }

  function applyTheme(mode, design) {
    var nextMode = mode === "light" ? "light" : "dark";
    var nextDesign = validDesign(design) ? design : "ops";
    root.setAttribute("data-theme", nextMode);
    root.setAttribute("data-design", nextDesign);
    root.style.colorScheme = nextMode;
  }

  function setTheme(design, mode) {
    var nextDesign = validDesign(design) ? design : "ops";
    var nextMode = validMode(mode) ? mode : "dark";
    store(STORAGE_KEY, nextMode);
    store(DESIGN_KEY, nextDesign);
    applyTheme(nextMode, nextDesign);
    emitTheme();
  }

  function applyLang(lang) {
    var next = validLang(lang) ? lang : "de";
    root.setAttribute("lang", next);
    return next;
  }

  function setLang(lang) {
    var next = applyLang(lang);
    store(LANG_KEY, next);
    try {
      document.dispatchEvent(new CustomEvent("languagechange", {
        detail: { lang: next },
      }));
    } catch (err) { /* ignore */ }
    return next;
  }

  // Apply before first paint (script is loaded in <head>).
  applyTheme(
    saved(STORAGE_KEY, validMode) || systemTheme(),
    saved(DESIGN_KEY, validDesign) || "ops"
  );
  applyLang(saved(LANG_KEY, validLang) || systemLang());

  // Public APIs used by the Vue shell (controls are rendered by Vue).
  window.CustosTheme = {
    designs: DESIGNS.slice(),
    mode: currentMode,
    design: currentDesign,
    setMode: function (mode) { setTheme(currentDesign(), mode); },
    setDesign: function (design) { setTheme(design, currentMode()); },
    setTheme: setTheme,
    toggleMode: function () {
      setTheme(currentDesign(), currentMode() === "light" ? "dark" : "light");
    },
  };

  window.CustosLang = {
    langs: LANGS.slice(),
    get: currentLang,
    set: setLang,
    toggle: function () { return setLang(currentLang() === "en" ? "de" : "en"); },
  };

  // Follow OS theme changes only while the user has not chosen explicitly.
  try {
    if (window.matchMedia) {
      var media = window.matchMedia("(prefers-color-scheme: light)");
      var onChange = function () {
        if (!saved(STORAGE_KEY, validMode)) {
          applyTheme(systemTheme(), currentDesign());
          emitTheme();
        }
      };
      if (media.addEventListener) media.addEventListener("change", onChange);
      else if (media.addListener) media.addListener(onChange);
    }
  } catch (err) { /* ignore */ }
})();
