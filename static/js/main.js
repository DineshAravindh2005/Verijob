/**
 * VERIJOB AI — Shared UI Navigation, FAQ Accordion, Animated Counters & CSRF Helper
 */
(function () {
  "use strict";

  window.VeriJob = {
    getCsrfToken: function () {
      const meta = document.querySelector('meta[name="csrf-token"]');
      return meta ? meta.getAttribute("content") : "";
    },
  };

  document.addEventListener("DOMContentLoaded", () => {
    // Mobile responsive navigation drawer
    const toggle = document.getElementById("mobileNavToggle");
    const nav = document.getElementById("primaryNav");
    if (toggle && nav) {
      toggle.addEventListener("click", () => {
        nav.classList.toggle("open");
      });
    }

    // FAQ interactive accordion
    document.querySelectorAll(".faq-question").forEach((btn) => {
      btn.addEventListener("click", () => {
        const parent = btn.closest(".faq-item");
        if (!parent) return;
        const isOpen = parent.classList.toggle("open");
        const icon = btn.querySelector("span");
        if (icon) icon.textContent = isOpen ? "−" : "+";
      });
    });

    // Subtle animated numeric counters on stats cards
    document.querySelectorAll("[data-count]").forEach((el) => {
      const target = parseInt(el.dataset.count || "0", 10);
      if (!target || target <= 0) return;
      const durationMs = 600;
      const start = performance.now();
      const step = (now) => {
        const progress = Math.min(1, (now - start) / durationMs);
        el.textContent = String(Math.round(target * progress));
        if (progress < 1) requestAnimationFrame(step);
      };
      requestAnimationFrame(step);
    });
  });
})();
