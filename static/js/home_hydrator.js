/**
 * VERIJOB AI — Progressive Hydration & Dual-Environment Route Resolver
 * Works seamlessly on BOTH Flask (http://127.0.0.1:5000/) and VS Code Live Server (:5500) / file://
 */
(function () {
  "use strict";

  const FLASK_ORIGIN = "http://127.0.0.1:5000";
  const isStaticLivePreview =
    window.location.protocol === "file:" ||
    window.location.port === "5500";
  const isFlaskOrigin = !isStaticLivePreview;

  function resolveAppUrl(routePath) {
    if (!routePath) return FLASK_ORIGIN + "/";
    if (routePath.startsWith("#")) return routePath;
    if (routePath.startsWith("http://") || routePath.startsWith("https://")) return routePath;
    if (isFlaskOrigin) return routePath;
    return FLASK_ORIGIN + (routePath.startsWith("/") ? routePath : "/" + routePath);
  }

  document.addEventListener("DOMContentLoaded", async () => {
    // Rewrite data-route links dynamically so Live Server (:5500) / file:// links connect straight to Flask (:5000)
    document.querySelectorAll("a[data-route]").forEach((anchor) => {
      const route = anchor.getAttribute("data-route");
      anchor.setAttribute("href", resolveAppUrl(route));
    });

    // Fetch live DB stats cleanly from Flask
    const statsBase = isFlaskOrigin ? "" : FLASK_ORIGIN;
    try {
      const resp = await fetch(statsBase + "/api/public-stats");
      if (!resp.ok) return;
      const stats = await resp.json();

      const map = {
        statTotalScans: stats.total_scans,
        statHighRisk: stats.high_risk_detected,
        statVerifiedCompanies: stats.verified_companies,
      };
      Object.entries(map).forEach(([id, val]) => {
        const el = document.getElementById(id);
        if (el && typeof val === "number") {
          el.textContent = String(val);
        }
      });

      const accEl = document.getElementById("statModelAccuracy");
      if (accEl && stats.model_accuracy) {
        accEl.textContent = `${stats.model_accuracy}%`;
      }
      const samplesEl = document.getElementById("statTrainingHint");
      if (samplesEl && stats.training_samples) {
        samplesEl.textContent = `Evaluated on ${stats.training_samples} benchmark samples`;
      }

      const isLocalHost =
        window.location.hostname === "127.0.0.1" ||
        window.location.hostname === "localhost";
      if (isFlaskOrigin && isLocalHost && stats.db_mode === "sqlite_fallback") {
        const banner = document.getElementById("dbPreviewBanner");
        if (banner) banner.classList.remove("hidden");
      }

      // Swap Login nav item cleanly when signed in on Flask origin
      if (isFlaskOrigin && stats.logged_in) {
        const authNavItem = document.getElementById("navAuthItem");
        if (authNavItem) {
          let html = `<li><a href="/dashboard">Dashboard</a></li><li><a href="/scan-history">History</a></li>`;
          if (stats.is_admin) {
            html += `<li><a href="/admin/dashboard">Admin</a></li>`;
          }
          authNavItem.outerHTML = html;
        }
      }
    } catch (_err) {
      // Static preview remains graceful even if backend server is stopped
      const offlineBanner = document.getElementById("liveServerNotice");
      if (!isFlaskOrigin && offlineBanner) {
        offlineBanner.classList.remove("hidden");
      }
    }
  });
})();
