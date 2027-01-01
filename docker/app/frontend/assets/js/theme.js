/* Scutarius Custos theme handling — same model as Scutarius WebGUI:
   5 designs (ops, nightwatch, daylight, ironclad, terra) x light/dark,
   persisted in localStorage (scutarius-theme / scutarius-design),
   applied to <html> before first paint, "themechange" event for charts. */
(function () {
  "use strict";

  var STORAGE_KEY = "scutarius-theme";
  var DESIGN_KEY = "scutarius-design";
  var DESIGNS = ["ops", "nightwatch", "daylight", "ironclad", "terra"];
  var root = document.documentElement;

  function validMode(value) {
    return value === "light" || value === "dark";
  }

  function validDesign(value) {
    return DESIGNS.indexOf(value) !== -1;
  }

  function saved(key, valid) {
    try {
      var value = window.localStorage.getItem(key);
      if (valid(value)) return value;
    } catch (err) { /* localStorage may be blocked */ }
    return null;
  }

  function systemTheme() {
    try {
      if (window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches) {
        return "light";
      }
    } catch (err) { /* ignore */ }
    return "dark";
  }

  function currentMode() {
    var value = root.getAttribute("data-theme");
    return validMode(value) ? value : "dark";
  }

  function currentDesign() {
    var value = root.getAttribute("data-design");
    return validDesign(value) ? value : "ops";
  }

  function persist(mode, design) {
    try {
      window.localStorage.setItem(STORAGE_KEY, mode);
      window.localStorage.setItem(DESIGN_KEY, design);
    } catch (err) { /* ignore */ }
  }

  function emit() {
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
    persist(nextMode, nextDesign);
    applyTheme(nextMode, nextDesign);
    emit();
  }

  // Apply before first paint (script is loaded in <head>).
  applyTheme(
    saved(STORAGE_KEY, validMode) || systemTheme(),
    saved(DESIGN_KEY, validDesign) || "ops"
  );

  // Public API used by the Vue shell (controls are rendered by Vue).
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

  // Follow OS theme changes only while the user has not chosen explicitly.
  try {
    if (window.matchMedia) {
      var media = window.matchMedia("(prefers-color-scheme: light)");
      var onChange = function () {
        if (!saved(STORAGE_KEY, validMode)) {
          applyTheme(systemTheme(), currentDesign());
          emit();
        }
      };
      if (media.addEventListener) media.addEventListener("change", onChange);
      else if (media.addListener) media.addListener(onChange);
    }
  } catch (err) { /* ignore */ }
})();
