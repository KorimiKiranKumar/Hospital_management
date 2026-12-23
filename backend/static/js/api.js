/**
 * Medicare Plus Hospital — Unified JWT REST API Client
 * Handles separate Patient/Admin auth contexts, automatic token refresh,
 * error handling, toast messages, blob downloads, and HTML escaping.
 */
(function (global) {
  "use strict";

  const TOKEN_KEYS = {
    patient: "hms_patient_auth",
    admin: "hms_admin_auth",
  };

  function currentPortal() {
    return global.location.pathname.startsWith("/admin-panel") ? "admin" : "patient";
  }

  function getAuth(portal) {
    const key = TOKEN_KEYS[portal || currentPortal()];
    try {
      const raw = localStorage.getItem(key);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  function setAuth(portal, payload) {
    const key = TOKEN_KEYS[portal];
    if (!payload) {
      localStorage.removeItem(key);
      return;
    }
    localStorage.setItem(key, JSON.stringify(payload));
  }

  function clearAuth(portal) {
    localStorage.removeItem(TOKEN_KEYS[portal || currentPortal()]);
  }

  function esc(val) {
    return String(val ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function formatINR(val) {
    const num = Number(val || 0);
    return "₹" + num.toLocaleString("en-IN", { maximumFractionDigits: num % 1 === 0 ? 0 : 2 });
  }

  function formatDate(iso) {
    if (!iso) return "—";
    try {
      const d = new Date(iso.length === 10 ? iso + "T00:00:00" : iso);
      return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
    } catch {
      return iso;
    }
  }

  function formatDateTime(iso) {
    if (!iso) return "—";
    try {
      const d = new Date(iso);
      return d.toLocaleString("en-IN", {
        day: "2-digit",
        month: "short",
        year: "numeric",
        hour: "2-digit",
        minute: "2-digit",
      });
    } catch {
      return iso;
    }
  }

  function statusBadge(status) {
    const s = String(status || "").toUpperCase();
    const map = {
      CONFIRMED: "hms-badge-green",
      COMPLETED: "hms-badge-teal",
      PAID_OFFLINE: "hms-badge-green",
      AVAILABLE: "hms-badge-green",
      ACTIVE: "hms-badge-green",
      PENDING: "hms-badge-amber",
      UNPAID: "hms-badge-amber",
      RESCHEDULED: "hms-badge-blue",
      ADVANCE: "hms-badge-blue",
      EMERGENCY: "hms-badge-red",
      REJECTED: "hms-badge-red",
      CANCELLED: "hms-badge-gray",
      REFUNDED: "hms-badge-gray",
      INACTIVE: "hms-badge-gray",
      UNAVAILABLE: "hms-badge-amber",
    };
    const labelMap = {
      PAID_OFFLINE: "Paid Offline",
      UNPAID: "Unpaid",
      EMERGENCY: "Emergency",
      ADVANCE: "Advance",
    };
    const cls = map[s] || "hms-badge-gray";
    const label = labelMap[s] || (s ? s.charAt(0) + s.slice(1).toLowerCase().replace(/_/g, " ") : "—");
    return `<span class="hms-badge ${cls}">${esc(label)}</span>`;
  }

  function toast(message, type = "info", durationMs = 4200) {
    let root = document.getElementById("hms-toast-root");
    if (!root) {
      root = document.createElement("div");
      root.id = "hms-toast-root";
      root.className = "hms-toast-root";
      document.body.appendChild(root);
    }
    const el = document.createElement("div");
    el.className = `hms-toast hms-toast--${type}`;
    const iconMap = { success: "check_circle", error: "error", warning: "warning", info: "info" };
    const colorMap = { success: "#006B54", error: "#BA1A1A", warning: "#9A5B00", info: "#087F8C" };
    el.innerHTML = `
      <span class="material-symbols-outlined" style="font-size:18px;color:${colorMap[type] || "#087F8C"};margin-top:1px;">${iconMap[type] || "info"}</span>
      <div style="flex:1;">${esc(message)}</div>
    `;
    root.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      el.style.transition = "opacity 0.25s ease";
      setTimeout(() => el.remove(), 260);
    }, durationMs);
  }

  let refreshPromises = { patient: null, admin: null };

  async function refreshTokens(portal) {
    if (refreshPromises[portal]) return refreshPromises[portal];
    const auth = getAuth(portal);
    if (!auth || !auth.tokens || !auth.tokens.refresh) return false;

    refreshPromises[portal] = (async () => {
      try {
        const res = await fetch("/api/auth/token/refresh/", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ refresh: auth.tokens.refresh }),
        });
        if (!res.ok) {
          clearAuth(portal);
          return false;
        }
        const data = await res.json();
        setAuth(portal, { tokens: data.tokens, user: data.user });
        return true;
      } catch {
        clearAuth(portal);
        return false;
      } finally {
        refreshPromises[portal] = null;
      }
    })();

    return refreshPromises[portal];
  }

  async function apiFetch(url, options = {}) {
    const portal = options.portal || currentPortal();
    const skipAuth = Boolean(options.skipAuth);
    const isFormData = options.body instanceof FormData;

    const buildHeaders = () => {
      const h = Object.assign({}, options.headers || {});
      if (!isFormData && !h["Content-Type"] && options.body !== undefined) {
        h["Content-Type"] = "application/json";
      }
      if (!skipAuth) {
        const auth = getAuth(portal);
        if (auth && auth.tokens && auth.tokens.access) {
          h["Authorization"] = `Bearer ${auth.tokens.access}`;
        }
      }
      return h;
    };

    const fetchOpts = {
      method: options.method || "GET",
      headers: buildHeaders(),
    };
    if (options.body !== undefined) {
      fetchOpts.body = isFormData ? options.body : JSON.stringify(options.body);
    }

    let res = await fetch(url, fetchOpts);

    // Attempt one automatic token refresh on 401
    if (res.status === 401 && !skipAuth && !options._retried) {
      const refreshed = await refreshTokens(portal);
      if (refreshed) {
        fetchOpts.headers = buildHeaders();
        res = await fetch(url, fetchOpts);
      } else if (!options.noRedirect) {
        const loginUrl = portal === "admin" ? "/admin-panel/login/" : "/login/";
        if (!global.location.pathname.startsWith(loginUrl)) {
          global.location.href = loginUrl + "?next=" + encodeURIComponent(global.location.pathname + global.location.search);
        }
      }
    }

    if (options.rawResponse) return res;

    let data = null;
    const ct = res.headers.get("content-type") || "";
    if (ct.includes("application/json")) {
      data = await res.json();
    } else {
      data = await res.text();
    }

    if (!res.ok) {
      const msg = (data && data.message) || (data && data.detail) || `Request failed (${res.status})`;
      const err = new Error(msg);
      err.status = res.status;
      err.data = data;
      throw err;
    }
    return data;
  }

  async function download(url, fallbackFilename, portal) {
    try {
      const res = await apiFetch(url, { rawResponse: true, portal });
      if (!res.ok) {
        let msg = `Download failed (${res.status})`;
        try { const j = await res.json(); msg = j.message || msg; } catch {}
        throw new Error(msg);
      }
      const blob = await res.blob();
      const cd = res.headers.get("Content-Disposition") || "";
      const match = cd.match(/filename="?([^";]+)"?/i);
      const filename = (match && match[1]) || fallbackFilename || "download";
      const objUrl = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = objUrl;
      a.download = filename;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(objUrl);
      toast(`Downloaded ${filename}`, "success");
    } catch (err) {
      toast(err.message, "error");
    }
  }

  async function logout(portal) {
    const p = portal || currentPortal();
    const auth = getAuth(p);
    try {
      if (auth && auth.tokens && auth.tokens.refresh) {
        await apiFetch("/api/auth/logout/", {
          method: "POST",
          body: { refresh: auth.tokens.refresh },
          skipAuth: true,
          noRedirect: true,
        });
      }
    } catch {
      // Clear local session regardless
    }
    clearAuth(p);
    global.location.href = p === "admin" ? "/admin-panel/login/" : "/login/";
  }

  function requireAuth(portal, requiredRole) {
    const auth = getAuth(portal);
    const loginUrl = portal === "admin" ? "/admin-panel/login/" : "/login/";
    if (!auth || !auth.tokens || !auth.tokens.access || !auth.user) {
      global.location.href = loginUrl + "?next=" + encodeURIComponent(global.location.pathname + global.location.search);
      return null;
    }
    if (requiredRole && auth.user.role !== requiredRole) {
      clearAuth(portal);
      global.location.href = loginUrl;
      return null;
    }
    return auth;
  }

  function openModal({ title, bodyHtml, onMount }) {
    const backdrop = document.createElement("div");
    backdrop.className = "hms-modal-backdrop";
    backdrop.innerHTML = `
      <div class="hms-modal">
        <div class="flex items-center justify-between mb-4">
          <h3 class="font-title text-lg font-semibold text-on-surface">${esc(title)}</h3>
          <button type="button" data-close-modal class="p-1 rounded hover:bg-surface-light text-on-surface-muted">
            <span class="material-symbols-outlined">close</span>
          </button>
        </div>
        <div data-modal-body>${bodyHtml}</div>
      </div>
    `;
    const close = () => backdrop.remove();
    backdrop.addEventListener("click", (e) => {
      if (e.target === backdrop || e.target.closest("[data-close-modal]")) close();
    });
    document.body.appendChild(backdrop);
    if (onMount) onMount(backdrop, close);
    return { backdrop, close };
  }

  function qs(param) {
    return new URLSearchParams(global.location.search).get(param);
  }

  function resultsOf(data) {
    if (Array.isArray(data)) return data;
    if (data && Array.isArray(data.results)) return data.results;
    return [];
  }

  global.HMS = {
    currentPortal,
    getAuth,
    setAuth,
    clearAuth,
    apiFetch,
    download,
    logout,
    requireAuth,
    toast,
    openModal,
    esc,
    formatINR,
    formatDate,
    formatDateTime,
    statusBadge,
    qs,
    resultsOf,
  };
})(window);
