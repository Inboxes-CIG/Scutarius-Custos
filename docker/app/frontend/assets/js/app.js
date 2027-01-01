/* Scutarius Custos SPA — Vue 3 (vendored) + ECharts (vendored), no build step.
   Pages: overview, suricata, firewall, auth+audit, search, archive, alerts, users. */
(function () {
  "use strict";

  var ICONS = {
    grid: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    shield: '<path d="M12 3l7 3v5c0 4.5-3 8-7 10-4-2-7-5.5-7-10V6l7-3z"/>',
    flame: '<path d="M12 3c1 3-2 4.5-2 7a4 4 0 0 0 8 0c0-1.5-.5-2.5-1-3.5C18.5 8 20 10 20 13a8 8 0 0 1-16 0c0-4 3-6 4.5-8 .3 1.2 1 2.2 2 2.5C10 6 11 4.5 12 3z"/>',
    key: '<circle cx="8" cy="15" r="4"/><path d="M11 12l9-9M17 4l3 3M14 7l3 3"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/>',
    archive: '<rect x="3" y="4" width="18" height="5" rx="1"/><path d="M5 9v11h14V9M10 13h4"/>',
    bell: '<path d="M6 9a6 6 0 0 1 12 0c0 5 2 6 2 6H4s2-1 2-6"/><path d="M10 20a2 2 0 0 0 4 0"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M2.5 20c.8-3.5 3.4-5 6.5-5s5.7 1.5 6.5 5"/><circle cx="17.5" cy="9" r="2.8"/><path d="M16 15.2c2.6.3 4.5 1.8 5.3 4.8"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    moon: '<path d="M20 14.5A8.5 8.5 0 1 1 9.5 4a7 7 0 0 0 10.5 10.5z"/>',
    menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
    x: '<path d="M6 6l12 12M18 6L6 18"/>'
  };
  var charts = {};

  function defaultSearchFilters() {
    return {
      source: "all", range: "24h", host: "", eve_type: "", category: "",
      severity: "", src_ip: "", dest_ip: "", dest_port: "", proto: "",
      service: "", result: "", username: "", audit_type: "", audit_key: "", q: ""
    };
  }

  var app = Vue.createApp({
    data: function () {
      return {
        user: null,
        version: "",
        loginForm: { username: "", password: "" },
        loginError: "",
        loginBusy: false,
        route: { page: "overview", params: {} },
        navOpen: false,
        busy: false,
        pageError: "",
        pageNotice: "",
        theme: {
          mode: window.CustosTheme ? window.CustosTheme.mode() : "dark",
          designDraft: window.CustosTheme ? window.CustosTheme.design() : "ops",
          designs: window.CustosTheme ? window.CustosTheme.designs : ["ops", "nightwatch", "daylight", "ironclad", "terra"]
        },
        navSections: [
          { title: "Übersicht", items: [{ page: "overview", label: "Übersicht", icon: "grid" }] },
          { title: "Sicherheit", items: [
            { page: "suricata", label: "Suricata", icon: "shield" },
            { page: "firewall", label: "Firewall", icon: "flame" },
            { page: "auth", label: "Auth & Audit", icon: "key" }
          ] },
          { title: "Analyse", items: [
            { page: "search", label: "Ereignissuche", icon: "search" },
            { page: "archive", label: "Archiv", icon: "archive" }
          ] },
          { title: "System", items: [
            { page: "alerts", label: "Alerts", icon: "bell" },
            { page: "users", label: "Benutzer & Konto", icon: "users" }
          ] }
        ],
        ovRange: "24h",
        ov: { kpis: {}, severity_series: [], eve_series: [], top_alert_src: [], top_firewall_src: [], latest_alerts: [], open_incidents: 0 },
        suRange: "7d",
        su: { total_alerts: 0, category_top: [], signature_top: [], port_top: [], severity_series: [], eve_proto_series: [], recent: { dns: [], http: [], tls: [] }, alerts_recent: [] },
        fwRange: "7d",
        fw: { total: 0, proto_series: [], port_top: [], src_top: [], iface_top: [], recent: [] },
        auRange: "7d",
        au: { failed_total: 0, accepted_total: 0, failed_series: [], failed_vs_accepted: { failed: [], accepted: [] }, src_top: [], user_top: [], service_top: [], recent: [], sudo_recent: [] },
        ad: { total: 0, type_top: [], fail_exe_top: [], user_top: [], recent_failures: [] },
        sf: defaultSearchFilters(),
        searchState: { events: [], next_before: null, searched: false },
        searchBusy: false,
        arDays: "365",
        arch: { series: { alerts: [], events_by_type: [], auth_failed: [], firewall: [] }, top_blocked: [], top_signatures: [], top_auth_fail: [] },
        alertRules: [],
        incidents: [],
        smtpStatus: { configured: false, host: "", port: 0, from: "", to: [] },
        testMailBusy: false,
        testMailMsg: "",
        users: [],
        newUser: { username: "", display_name: "", password: "", role: "viewer" },
        pwForm: { old_password: "", new_password: "" },
        selectedEvent: null
      };
    },
    computed: {
      isAdmin: function () { return !!(this.user && this.user.role === "admin"); },
      openIncidents: function () {
        var fromList = this.incidents.filter(function (i) { return i.status === "open"; }).length;
        return fromList || this.ov.open_incidents || 0;
      }
    },
    methods: {
      icon: function (name) {
        return '<svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + (ICONS[name] || "") + "</svg>";
      },
      designLabel: function (d) {
        return { ops: "Ops", nightwatch: "Nightwatch", daylight: "Daylight", ironclad: "Ironclad", terra: "Terra" }[d] || d;
      },
      syncThemeState: function () {
        if (!window.CustosTheme) return;
        this.theme.mode = window.CustosTheme.mode();
        this.theme.designDraft = window.CustosTheme.design();
      },
      applyDesignSelect: function () {
        if (window.CustosTheme) window.CustosTheme.setDesign(this.theme.designDraft);
        this.syncThemeState();
      },
      toggleMode: function () {
        if (window.CustosTheme) window.CustosTheme.toggleMode();
        this.syncThemeState();
      },
      palette: function () {
        var cs = getComputedStyle(document.documentElement);
        function v(name, fallback) {
          var val = cs.getPropertyValue(name).trim();
          return val || fallback;
        }
        return {
          accent: v("--ds-accent", "#4c93ff"),
          info: v("--ds-info", "#5eb4ff"),
          success: v("--ds-success", "#4ade80"),
          warning: v("--ds-warning", "#fbbf24"),
          danger: v("--ds-danger", "#f87171"),
          text: v("--ds-text", "#eef3fb"),
          muted: v("--ds-text-muted", "#9aabc4"),
          faint: v("--ds-text-faint", "#7d8fab"),
          border: v("--ds-border", "#263651")
        };
      },
      chartColors: function () {
        var p = this.palette();
        return [p.accent, p.info, p.success, p.warning, p.danger, "#a78bfa", "#f472b6", "#2dd4bf", "#facc15", "#94a3b8", "#fb923c", "#818cf8"];
      },
      disposeChart: function (id) {
        if (charts[id]) { charts[id].dispose(); delete charts[id]; }
      },
      getChart: function (id) {
        var el = document.getElementById(id);
        if (!el || !window.echarts) return null;
        this.disposeChart(id);
        charts[id] = window.echarts.init(el);
        return charts[id];
      },
      rangeWindow: function (r) {
        var secs = { "1h": 3600, "6h": 21600, "24h": 86400, "7d": 604800 }[r] || 86400;
        var now = Date.now();
        return { min: now - secs * 1000, max: now };
      },
      lineChart: function (id, series, nameFn, win) {
        var chart = this.getChart(id);
        if (!chart) return;
        var p = this.palette();
        var colors = this.chartColors();
        var echartsSeries = (series || []).map(function (s, idx) {
          var points = (s.points || []).filter(function (pt) { return pt && pt.length >= 2; });
          if (!points.length) return null;
          return {
            name: nameFn ? nameFn(s.metric || {}) : "",
            type: "line", smooth: true, symbol: "none", showSymbol: false,
            data: points,
            lineStyle: { width: 2, color: colors[idx % colors.length] },
            itemStyle: { color: colors[idx % colors.length] },
            areaStyle: { opacity: 0.10 },
            emphasis: { focus: "series" }
          };
        }).filter(Boolean);
        chart.setOption({
          color: colors,
          tooltip: { trigger: "axis", axisPointer: { type: "line" } },
          legend: { type: "scroll", bottom: 0, textStyle: { color: p.muted, fontSize: 11 } },
          grid: { left: 6, right: 12, top: 22, bottom: 26, containLabel: true },
          xAxis: Object.assign({ type: "time", axisLabel: { color: p.faint, fontSize: 11 }, splitLine: { show: false } }, win ? { min: win.min, max: win.max } : {}),
          yAxis: { type: "value", minInterval: 1, axisLabel: { color: p.faint, fontSize: 11 }, splitLine: { lineStyle: { color: p.border, type: "dashed", opacity: 0.5 } } },
          series: echartsSeries
        }, true);
        if (!echartsSeries.length) {
          chart.setOption({ title: { text: "Keine Daten", left: "center", top: "middle", textStyle: { color: p.faint, fontSize: 13, fontWeight: "normal" } } }, false);
        }
      },
      barChartH: function (id, rows, nameFn) {
        var chart = this.getChart(id);
        if (!chart) return;
        var p = this.palette();
        var labels = [];
        var values = [];
        (rows || []).forEach(function (r) {
          var label = nameFn ? nameFn(r.metric || {}) : "";
          if (label.length > 46) label = label.slice(0, 44) + "…";
          labels.push(label);
          values.push(Math.round(r.value || 0));
        });
        chart.setOption({
          tooltip: { trigger: "axis", axisPointer: { type: "shadow" } },
          grid: { left: 6, right: 16, top: 10, bottom: 4, containLabel: true },
          xAxis: { type: "value", minInterval: 1, axisLabel: { color: p.faint, fontSize: 11 }, splitLine: { lineStyle: { color: p.border, type: "dashed", opacity: 0.5 } } },
          yAxis: { type: "category", inverse: true, data: labels, axisLabel: { color: p.muted, fontSize: 12 }, axisLine: { show: false }, axisTick: { show: false } },
          series: [{
            type: "bar", data: values, barMaxWidth: 18,
            itemStyle: { color: p.accent, borderRadius: [0, 4, 4, 0] },
            label: { show: true, position: "right", color: p.muted, fontSize: 11 }
          }]
        }, true);
        if (!labels.length) {
          chart.setOption({ title: { text: "Keine Daten", left: "center", top: "middle", textStyle: { color: p.faint, fontSize: 13, fontWeight: "normal" } } }, false);
        }
      },
      api: async function (path, opts) {
        opts = opts || {};
        var resp = await fetch(path, {
          credentials: "same-origin",
          headers: Object.assign({ "Content-Type": "application/json" }, opts.headers || {}),
          method: opts.method || "GET",
          body: opts.body ? JSON.stringify(opts.body) : undefined
        });
        var data = null;
        try { data = await resp.json(); } catch (e) { data = null; }
        if (!resp.ok) {
          if (resp.status === 401 && path.indexOf("/api/auth/") !== 0) this.user = null;
          var detail = (data && data.detail) || ("HTTP " + resp.status);
          throw new Error(String(detail));
        }
        return data;
      },
      fmtNum: function (n) {
        if (n === null || n === undefined || n === "") return "—";
        var v = Number(n);
        if (isNaN(v)) return String(n);
        return Math.round(v).toLocaleString("de-DE");
      },
      fmtTs: function (ms) {
        if (!ms) return "—";
        var d = new Date(Number(ms));
        return d.toLocaleString("de-DE", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
      },
      fmtTsIso: function (iso) {
        if (!iso) return "—";
        var d = new Date(iso);
        if (isNaN(d.getTime())) return String(iso);
        return d.toLocaleString("de-DE", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
      },
      fmtTsOrDash: function (iso) { return iso ? this.fmtTsIso(iso) : "—"; },
      rangeText: function (r) {
        return { "1h": "Stunde", "6h": "6 Stunden", "24h": "24 Stunden", "7d": "7 Tage" }[r] || r;
      },
      sevClass: function (sev) {
        if (String(sev) === "1") return "badge-danger";
        if (String(sev) === "2") return "badge-warning";
        return "";
      },
      sourceLabel: function (src) {
        return { suricata: "Suricata", firewall: "Firewall", auth: "Auth", audit: "Audit", misc: "Sonstiges" }[src] || src || "—";
      },
      httpPath: function (ev) {
        var parsed = this.tryParseJson(ev.line);
        if (parsed && parsed.http && parsed.http.url) return parsed.http.url;
        return "";
      },
      tryParseJson: function (line) {
        try { return JSON.parse(line); } catch (e) { return null; }
      },
      prettyJson: function (line) {
        var parsed = this.tryParseJson(line);
        return parsed ? JSON.stringify(parsed, null, 2) : null;
      },
      addr: function (f, ipKey, portKey) {
        var ip = f[ipKey] || "";
        var port = f[portKey] || "";
        if (!ip) return "";
        return port ? ip + ":" + port : ip;
      },
      eventTitle: function (ev) {
        var f = ev.fields || {};
        if (ev.source === "suricata") {
          if (f.eve_type === "alert") return f.signature || "Suricata-Alert";
          if (f.eve_type === "dns") return f.dns_query || "DNS";
          if (f.eve_type === "http") return (f.http_host || "HTTP") + this.httpPath(ev);
          if (f.eve_type === "tls") return f.tls_sni || "TLS";
          return "Suricata · " + (f.eve_type || "");
        }
        if (ev.source === "firewall") {
          return [f.action, f.proto].filter(Boolean).join(" ") || "Firewall";
        }
        if (ev.source === "auth") {
          return [f.result, f.service, f.username].filter(Boolean).join(" · ") || "Auth";
        }
        if (ev.source === "audit") {
          return [f.audit_type, f.exe].filter(Boolean).join(" · ") || "Audit";
        }
        return (ev.line || "").slice(0, 90);
      },
      eventSub: function (ev) {
        var f = ev.fields || {};
        if (ev.source === "suricata") {
          var parts = [];
          var src = this.addr(f, "src_ip", "src_port");
          var dst = this.addr(f, "dest_ip", "dest_port");
          if (src || dst) parts.push(src + " → " + dst);
          if (f.proto) parts.push(f.proto);
          if (f.category) parts.push(f.category);
          return parts.join(" · ");
        }
        if (ev.source === "firewall") {
          var parts2 = [];
          var src2 = this.addr(f, "src_ip", "src_port");
          var dst2 = this.addr(f, "dest_ip", "dest_port");
          if (src2 || dst2) parts2.push(src2 + " → " + dst2);
          if (f.in_iface) parts2.push("in: " + f.in_iface);
          if (f.out_iface) parts2.push("out: " + f.out_iface);
          return parts2.join(" · ");
        }
        if (ev.source === "auth") {
          return f.src_ip ? ("von " + f.src_ip) : (ev.line || "").slice(0, 140);
        }
        if (ev.source === "audit") {
          var parts3 = [];
          if (f.username) parts3.push("user: " + f.username);
          if (f.result) parts3.push("res: " + f.result);
          if (f.audit_key) parts3.push("key: " + f.audit_key);
          return parts3.join(" · ") || (ev.line || "").slice(0, 140);
        }
        return (ev.line || "").slice(0, 160);
      },
      sortedFields: function (ev) {
        var skip = { filename: true, detected_level: true };
        var out = {};
        Object.keys(ev.fields || {}).filter(function (k) { return !skip[k]; }).sort()
          .forEach(function (k) { out[k] = ev.fields[k]; });
        return out;
      },
      openEvent: function (ev) { this.selectedEvent = ev; },
      drilldown: function (source, params) {
        var qs = new URLSearchParams();
        qs.set("source", source || "all");
        Object.keys(params || {}).forEach(function (k) {
          if (params[k]) qs.set(k, params[k]);
        });
        location.hash = "#/search?" + qs.toString();
      },
      parseRoute: function () {
        var hash = (location.hash || "#/").replace(/^#\/?/, "");
        var parts = hash.split("?");
        var page = parts[0] || "overview";
        var allowed = ["overview", "suricata", "firewall", "auth", "search", "archive", "alerts", "users"];
        if (allowed.indexOf(page) === -1) page = "overview";
        this.route = { page: page, params: new URLSearchParams(parts.slice(1).join("?")) };
      },
      withBusy: async function (fn) {
        this.busy = true;
        this.pageError = "";
        try { await fn(); }
        catch (e) { this.pageError = e.message || String(e); }
        finally { this.busy = false; }
      },
      loadPage: async function () {
        if (!this.user) return;
        var page = this.route.page;
        this.pageNotice = "";
        try {
          if (page === "overview") await this.loadOverview();
          else if (page === "suricata") await this.loadSuricata();
          else if (page === "firewall") await this.loadFirewall();
          else if (page === "auth") await this.loadAuth();
          else if (page === "search") await this.loadSearchPage();
          else if (page === "archive") await this.loadArchive();
          else if (page === "alerts") await this.loadAlertsPage();
          else if (page === "users") await this.loadUsers();
        } catch (e) {
          this.pageError = e.message || String(e);
        }
      },
      loadOverview: async function () {
        var self = this;
        await this.withBusy(async function () {
          var data = await self.api("/api/overview?range=" + encodeURIComponent(self.ovRange));
          self.ov = Object.assign(self.ov, data);
          self.version = self.version || "";
          self.$nextTick(function () {
            self.lineChart("ov-severity", self.ov.severity_series, function (m) { return "Severity " + (m.severity || ""); }, self.rangeWindow(self.ovRange));
            self.lineChart("ov-eve", self.ov.eve_series, function (m) { return m.eve_type || ""; }, self.rangeWindow(self.ovRange));
            self.barChartH("ov-alert-src", self.ov.top_alert_src, function (m) { return m.src_ip || "—"; });
            self.barChartH("ov-fw-src", self.ov.top_firewall_src, function (m) { return m.src_ip || "—"; });
          });
        });
      },
      loadSuricata: async function () {
        var self = this;
        await this.withBusy(async function () {
          var data = await self.api("/api/suricata/stats?range=" + encodeURIComponent(self.suRange));
          self.su = Object.assign(self.su, data);
          if (!self.su.recent) self.su.recent = { dns: [], http: [], tls: [] };
          self.$nextTick(function () {
            self.barChartH("su-category", self.su.category_top, function (m) { return m.category || "—"; });
            self.barChartH("su-signature", self.su.signature_top, function (m) { return m.signature || "—"; });
            self.barChartH("su-port", self.su.port_top, function (m) { return m.dest_port || "—"; });
            self.lineChart("su-severity", self.su.severity_series, function (m) { return "Severity " + (m.severity || ""); }, self.rangeWindow(self.suRange));
            self.lineChart("su-eveproto", self.su.eve_proto_series, function (m) {
              return [m.eve_type, m.app_proto].filter(Boolean).join(" / ");
            }, self.rangeWindow(self.suRange));
          });
        });
      },
      loadFirewall: async function () {
        var self = this;
        await this.withBusy(async function () {
          var data = await self.api("/api/firewall/stats?range=" + encodeURIComponent(self.fwRange));
          self.fw = Object.assign(self.fw, data);
          self.$nextTick(function () {
            self.lineChart("fw-proto", self.fw.proto_series, function (m) { return m.proto || "—"; }, self.rangeWindow(self.fwRange));
            self.barChartH("fw-port", self.fw.port_top, function (m) { return m.dest_port || "—"; });
            self.barChartH("fw-src", self.fw.src_top, function (m) { return m.src_ip || "—"; });
            self.barChartH("fw-iface", self.fw.iface_top, function (m) { return m.in_iface || "—"; });
          });
        });
      },
      loadAuth: async function () {
        var self = this;
        await this.withBusy(async function () {
          var results = await Promise.all([
            self.api("/api/auth/stats?range=" + encodeURIComponent(self.auRange)),
            self.api("/api/audit/stats?range=" + encodeURIComponent(self.auRange))
          ]);
          self.au = Object.assign(self.au, results[0]);
          self.ad = Object.assign(self.ad, results[1]);
          self.$nextTick(function () {
            var combined = [];
            ((self.au.failed_vs_accepted || {}).failed || []).forEach(function (s) {
              combined.push({ metric: Object.assign({}, s.metric, { _kind: "Failed" }), points: s.points });
            });
            ((self.au.failed_vs_accepted || {}).accepted || []).forEach(function (s) {
              combined.push({ metric: Object.assign({}, s.metric, { _kind: "Accepted" }), points: s.points });
            });
            self.lineChart("au-vs", combined, function (m) { return m._kind + " · " + (m.service || ""); }, self.rangeWindow(self.auRange));
            self.barChartH("au-src", self.au.src_top, function (m) { return m.src_ip || "—"; });
            self.barChartH("au-user", self.au.user_top, function (m) { return m.username || "—"; });
            self.barChartH("au-service", self.au.service_top, function (m) { return m.service || "—"; });
            self.barChartH("ad-type", self.ad.type_top, function (m) { return m.audit_type || "—"; });
            self.barChartH("ad-fail-exe", self.ad.fail_exe_top, function (m) { return m.exe || "—"; });
            self.barChartH("ad-user", self.ad.user_top, function (m) { return m.username || "—"; });
          });
        });
      },
      loadSearchPage: async function () {
        var params = this.route.params;
        var hasParams = params && Array.from(params.keys()).length > 0;
        if (hasParams) {
          var keys = Object.keys(defaultSearchFilters());
          var self = this;
          keys.forEach(function (k) {
            if (params.has(k)) self.sf[k] = params.get(k);
          });
          await this.runSearch(true);
        }
      },
      runSearch: async function (reset) {
        var self = this;
        if (!reset && !this.searchState.next_before) return;
        this.searchBusy = true;
        this.pageError = "";
        try {
          if (reset) {
            this.searchState.events = [];
            this.searchState.next_before = null;
            this.searchState.searched = true;
          }
          var qs = new URLSearchParams();
          Object.keys(this.sf).forEach(function (k) {
            var v = self.sf[k];
            if (v !== "" && v !== null && v !== undefined) qs.set(k, v);
          });
          qs.set("limit", "100");
          if (!reset && this.searchState.next_before) qs.set("before", String(this.searchState.next_before));
          var data = await this.api("/api/events?" + qs.toString());
          var seen = {};
          this.searchState.events.forEach(function (e) { seen[e.ts_ns + "|" + e.source + "|" + e.line] = true; });
          (data.events || []).forEach(function (e) {
            var key = e.ts_ns + "|" + e.source + "|" + e.line;
            if (!seen[key]) { self.searchState.events.push(e); seen[key] = true; }
          });
          this.searchState.next_before = data.next_before;
        } catch (e) {
          this.pageError = e.message || String(e);
        } finally {
          this.searchBusy = false;
        }
      },
      clearSearchFilters: function () {
        this.sf = defaultSearchFilters();
        this.searchState = { events: [], next_before: null, searched: false };
      },
      loadArchive: async function () {
        var self = this;
        await this.withBusy(async function () {
          var data = await self.api("/api/archive?days=" + encodeURIComponent(self.arDays));
          self.arch = Object.assign(self.arch, data);
          self.$nextTick(function () {
            function dailySeries(rows, name) {
              return [{
                metric: { _name: name },
                points: (rows || []).map(function (r) { return [Date.parse(r.day + "T00:00:00"), r.value]; })
              }];
            }
            var arWin = null;
            if ((self.arch.series.alerts || []).length) {
              arWin = {
                min: Date.parse(self.arch.series.alerts[0].day + "T00:00:00") - 86400000,
                max: Date.now()
              };
            }
            self.lineChart("ar-alerts", dailySeries(self.arch.series.alerts, "Alerts"), function () { return "Alerts"; }, arWin);
            var byType = {};
            (self.arch.series.events_by_type || []).forEach(function (r) {
              if (!byType[r.eve_type]) byType[r.eve_type] = [];
              byType[r.eve_type].push([Date.parse(r.day + "T00:00:00"), r.value]);
            });
            var typeSeries = Object.keys(byType).map(function (t) {
              return { metric: { eve_type: t }, points: byType[t] };
            });
            self.lineChart("ar-events", typeSeries, function (m) { return m.eve_type || ""; }, arWin);
            self.lineChart("ar-auth", dailySeries(self.arch.series.auth_failed, "Fehlversuche"), function () { return "Failed"; }, arWin);
            self.lineChart("ar-fw", dailySeries(self.arch.series.firewall, "Firewall"), function () { return "Firewall"; }, arWin);
          });
        });
      },
      loadAlertsPage: async function () {
        var self = this;
        await this.withBusy(async function () {
          var results = await Promise.all([
            self.api("/api/alerts/rules"),
            self.api("/api/alerts/incidents?status=all&limit=100"),
            self.api("/api/settings/status")
          ]);
          self.alertRules = results[0].rules || [];
          self.incidents = results[1].incidents || [];
          self.smtpStatus = (results[2] && results[2].smtp) || self.smtpStatus;
        });
      },
      saveRule: async function (rule) {
        var self = this;
        await this.withBusy(async function () {
          var body = {
            enabled: !!rule.enabled,
            threshold: Number(rule.threshold),
            window_minutes: Number(rule.window_minutes),
            params: rule.params || {}
          };
          var data = await self.api("/api/alerts/rules/" + encodeURIComponent(rule.key), { method: "PUT", body: body });
          var idx = self.alertRules.findIndex(function (r) { return r.key === rule.key; });
          if (idx >= 0 && data.rule) self.alertRules[idx] = data.rule;
          self.pageNotice = "Regel „" + rule.name + "“ gespeichert.";
        });
      },
      silenceRule: async function (rule, hours) {
        var self = this;
        await this.withBusy(async function () {
          var data = await self.api("/api/alerts/rules/" + encodeURIComponent(rule.key) + "/silence", { method: "POST", body: { hours: Number(hours) } });
          var idx = self.alertRules.findIndex(function (r) { return r.key === rule.key; });
          if (idx >= 0 && data.rule) self.alertRules[idx] = data.rule;
          self.pageNotice = hours > 0 ? ("Regel für " + hours + " h stummgeschaltet.") : "Stummschaltung aufgehoben.";
        });
      },
      ackIncident: async function (inc) {
        var note = window.prompt("Notiz zur Bestätigung (optional):", "") || "";
        var self = this;
        await this.withBusy(async function () {
          await self.api("/api/alerts/incidents/" + inc.id + "/ack", { method: "POST", body: { note: note } });
          inc.status = "acked";
          inc.acked_by = self.user.username;
          self.pageNotice = "Incident bestätigt.";
        });
      },
      sendTestMail: async function () {
        var self = this;
        this.testMailBusy = true;
        this.testMailMsg = "";
        try {
          await this.api("/api/alerts/test", { method: "POST", body: {} });
          this.testMailMsg = "Testmail versandt — Postfach prüfen.";
        } catch (e) {
          this.testMailMsg = "Fehler: " + (e.message || String(e));
        } finally {
          this.testMailBusy = false;
        }
      },
      loadUsers: async function () {
        var self = this;
        if (!this.isAdmin) return;
        await this.withBusy(async function () {
          var data = await self.api("/api/users");
          self.users = data.users || [];
        });
      },
      createUser: async function () {
        var self = this;
        await this.withBusy(async function () {
          await self.api("/api/users", { method: "POST", body: self.newUser });
          self.newUser = { username: "", display_name: "", password: "", role: "viewer" };
          self.pageNotice = "Benutzer angelegt.";
          await self.loadUsers();
        });
      },
      saveUser: async function (u) {
        var self = this;
        await this.withBusy(async function () {
          await self.api("/api/users/" + u.id, {
            method: "PUT",
            body: { display_name: u.display_name, role: u.role, is_active: !!u.is_active }
          });
          self.pageNotice = "Benutzer gespeichert.";
          await self.loadUsers();
        });
      },
      removeUser: async function (u) {
        if (!window.confirm("Benutzer „" + u.username + "“ wirklich löschen?")) return;
        var self = this;
        await this.withBusy(async function () {
          await self.api("/api/users/" + u.id, { method: "DELETE" });
          self.pageNotice = "Benutzer gelöscht.";
          await self.loadUsers();
        });
      },
      changeOwnPassword: async function () {
        var self = this;
        await this.withBusy(async function () {
          await self.api("/api/auth/change-password", { method: "POST", body: self.pwForm });
          self.pwForm = { old_password: "", new_password: "" };
          self.pageNotice = "Passwort geändert.";
        });
      },
      doLogin: async function () {
        this.loginBusy = true;
        this.loginError = "";
        try {
          var data = await this.api("/api/auth/login", {
            method: "POST",
            body: { username: this.loginForm.username, password: this.loginForm.password }
          });
          this.user = data.user;
          this.version = data.version || "";
          this.loginForm.password = "";
          this.parseRoute();
          await this.loadPage();
          this.refreshOpenIncidents();
        } catch (e) {
          this.loginError = e.message || "Anmeldung fehlgeschlagen";
        } finally {
          this.loginBusy = false;
        }
      },
      doLogout: async function () {
        try { await this.api("/api/auth/logout", { method: "POST", body: {} }); } catch (e) { /* ignore */ }
        this.user = null;
        this.selectedEvent = null;
      },
      refreshOpenIncidents: async function () {
        try {
          var data = await this.api("/api/alerts/incidents?status=open&limit=1");
          this.ov.open_incidents = (data.incidents || []).length ? 1 : this.ov.open_incidents;
          // exact count via overview is expensive; incidents list for badge:
          var all = await this.api("/api/alerts/incidents?status=open&limit=100");
          this.incidents = (all.incidents || []).concat(
            this.incidents.filter(function (i) { return i.status !== "open"; }));
          this.ov.open_incidents = (all.incidents || []).length;
        } catch (e) { /* badge is best-effort */ }
      },
      loadMe: async function () {
        try {
          var data = await this.api("/api/auth/me");
          this.user = data.user;
          this.version = data.version || "";
          return true;
        } catch (e) {
          this.user = null;
          return false;
        }
      }
    },
    mounted: async function () {
      var self = this;
      this.syncThemeState();
      window.addEventListener("hashchange", function () {
        self.parseRoute();
        if (self.user) self.loadPage();
      });
      document.addEventListener("themechange", function () {
        self.syncThemeState();
        Object.keys(charts).forEach(function (id) { self.disposeChart(id); });
        if (self.user && self.route.page !== "search" && self.route.page !== "users") {
          self.loadPage();
        }
      });
      var resizeTimer = null;
      window.addEventListener("resize", function () {
        if (resizeTimer) clearTimeout(resizeTimer);
        resizeTimer = setTimeout(function () {
          Object.keys(charts).forEach(function (id) { charts[id].resize(); });
        }, 150);
      });
      setInterval(function () {
        if (self.user && !document.hidden &&
            (self.route.page === "overview" || self.route.page === "alerts")) {
          self.loadPage();
        }
      }, 60000);
      this.parseRoute();
      var ok = await this.loadMe();
      if (ok) {
        await this.loadPage();
        this.refreshOpenIncidents();
      }
    }
  });

  app.mount("#app");
})();
