/**
 * VERIJOB AI — Background Paths (36-Curve Dual SVG Bezier Flow) & Glossy Micro-Interactions
 * Adapted cleanly for Flask / Static HTML5 without React or Node build dependencies.
 */
(function () {
  "use strict";

  const SVG_NS = "http://www.w3.org/2000/svg";

  function buildFloatingPathsSvg(position, strokeColorHex, baseOpacity) {
    const svg = document.createElementNS(SVG_NS, "svg");
    svg.setAttribute("viewBox", "0 0 696 316");
    svg.setAttribute("fill", "none");
    svg.setAttribute("preserveAspectRatio", "xMidYMid slice");
    svg.classList.add("bg-paths-svg");

    const title = document.createElementNS(SVG_NS, "title");
    title.textContent = "Background Paths";
    svg.appendChild(title);

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    for (let i = 0; i < 36; i++) {
      const d = `M-${380 - i * 5 * position} -${189 + i * 6}C-${
        380 - i * 5 * position
      } -${189 + i * 6} -${312 - i * 5 * position} ${216 - i * 6} ${
        152 - i * 5 * position
      } ${343 - i * 6}C${616 - i * 5 * position} ${470 - i * 6} ${
        684 - i * 5 * position
      } ${875 - i * 6} ${684 - i * 5 * position} ${875 - i * 6}`;

      const path = document.createElementNS(SVG_NS, "path");
      path.setAttribute("d", d);
      path.setAttribute("stroke", strokeColorHex);
      path.setAttribute("stroke-width", (0.55 + i * 0.032).toFixed(3));
      path.setAttribute("stroke-opacity", Math.min(0.65, baseOpacity + i * 0.012).toFixed(3));
      path.setAttribute("stroke-linecap", "round");

      if (!reducedMotion) {
        const dashLen = 220 + (i % 7) * 45;
        const dashGap = 140 + (i % 5) * 35;
        path.style.strokeDasharray = `${dashLen} ${dashGap}`;
        path.style.setProperty("--path-travel", `${(dashLen + dashGap) * (position > 0 ? 1 : -1)}px`);
        path.style.animation = `bgPathFlow ${(20 + (i % 10) * 1.1).toFixed(1)}s linear -${(i * 0.7).toFixed(1)}s infinite`;
      }

      svg.appendChild(path);
    }

    return svg;
  }

  function mountBackgroundPaths(targetId, opacityScale) {
    const host = document.getElementById(targetId);
    if (!host) return;
    host.innerHTML = "";
    host.appendChild(buildFloatingPathsSvg(1, "#2563EB", 0.10 * opacityScale));
    host.appendChild(buildFloatingPathsSvg(-1, "#C2831A", 0.085 * opacityScale));
  }

  function initSpringHeroTitle() {
    const el = document.querySelector("[data-spring-title]");
    if (!el) return;
    const lines = (el.getAttribute("data-spring-title") || "").split("|");
    if (!lines.length || !lines[0]) return;

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    el.innerHTML = "";

    lines.forEach((lineText, lineIdx) => {
      const lineSpan = document.createElement("span");
      lineSpan.className = lineIdx === 1 ? "hero-line hero-gold-gradient" : "hero-line";
      const words = lineText.trim().split(/\s+/);

      words.forEach((word, wordIdx) => {
        const wordSpan = document.createElement("span");
        wordSpan.className = "spring-word";
        Array.from(word).forEach((ch, charIdx) => {
          const chSpan = document.createElement("span");
          chSpan.textContent = ch;
          if (!reducedMotion) {
            chSpan.className = "spring-char";
            const delayMs = lineIdx * 160 + wordIdx * 75 + charIdx * 22;
            chSpan.style.animationDelay = `${delayMs}ms`;
          }
          wordSpan.appendChild(chSpan);
        });
        lineSpan.appendChild(wordSpan);
      });

      el.appendChild(lineSpan);
    });
  }

  function initGlossySpotlight() {
    const cards = document.querySelectorAll(".card, .cta-showcase, .hero-visual, .hero-device-shell");
    cards.forEach((card) => {
      card.addEventListener("pointermove", (e) => {
        const rect = card.getBoundingClientRect();
        const x = ((e.clientX - rect.left) / Math.max(1, rect.width)) * 100;
        const y = ((e.clientY - rect.top) / Math.max(1, rect.height)) * 100;
        card.style.setProperty("--mx", `${x.toFixed(1)}%`);
        card.style.setProperty("--my", `${y.toFixed(1)}%`);
      });
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    mountBackgroundPaths("heroBgPaths", 1.15);
    mountBackgroundPaths("ambientBgPaths", 0.55);
    initSpringHeroTitle();
    initGlossySpotlight();
  });
})();
