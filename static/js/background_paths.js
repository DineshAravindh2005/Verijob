/**
 * VERIJOB AI — Glossy Card Spotlight Helper (Zero Background Repaint)
 */
(function () {
  "use strict";

  function initGlossySpotlight() {
    const cards = document.querySelectorAll(".card, .cta-showcase, .hero-visual, .hero-device-shell");
    cards.forEach((card) => {
      card.addEventListener(
        "pointermove",
        (e) => {
          const rect = card.getBoundingClientRect();
          const x = ((e.clientX - rect.left) / Math.max(1, rect.width)) * 100;
          const y = ((e.clientY - rect.top) / Math.max(1, rect.height)) * 100;
          card.style.setProperty("--mx", `${x.toFixed(1)}%`);
          card.style.setProperty("--my", `${y.toFixed(1)}%`);
        },
        { passive: true }
      );
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    initGlossySpotlight();
  });
})();
