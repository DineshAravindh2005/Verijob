/**
 * VERIJOB AI — Kinetic Motion Engine, Reactive Signal Canvas & Interactive Showcases
 * Pure Vanilla JS + Canvas + IntersectionObserver (zero heavy bundle dependencies).
 */
(function () {
  "use strict";

  const prefersReduced =
    window.matchMedia &&
    window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* --------------------------------------------------------------------------
     1. Scroll-Driven Atmospheric Backdrop & Navbar Glass Compaction
     -------------------------------------------------------------------------- */
  function initScrollDynamics() {
    const navbar = document.querySelector(".navbar");
    let ticking = false;

    function applyScrollState() {
      ticking = false;
      const y = window.scrollY || window.pageYOffset || 0;
      if (navbar) {
        navbar.classList.toggle("scrolled", y > 24);
      }
    }

    window.addEventListener(
      "scroll",
      () => {
        if (!ticking) {
          ticking = true;
          requestAnimationFrame(applyScrollState);
        }
      },
      { passive: true }
    );
    applyScrollState();
  }

  /* --------------------------------------------------------------------------
     2. Blur-to-Focus Scroll Reveals & Expo Metric Roll-Ups
     -------------------------------------------------------------------------- */
  function animateCounter(el, targetText) {
    if (prefersReduced) {
      el.textContent = targetText;
      return;
    }
    const raw = String(targetText).trim();
    const match = raw.match(/^([\d.]+)(.*)$/);
    if (!match) return;
    const endVal = parseFloat(match[1]);
    const suffix = match[2] || "";
    const decimals = match[1].includes(".")
      ? match[1].split(".")[1].length
      : 0;
    const duration = 1150;
    const start = performance.now();

    function frame(now) {
      const t = Math.min(1, (now - start) / duration);
      // easeOutExpo
      const eased = t === 1 ? 1 : 1 - Math.pow(2, -10 * t);
      const current = endVal * eased;
      el.textContent = current.toFixed(decimals) + suffix;
      if (t < 1) {
        requestAnimationFrame(frame);
      } else {
        el.textContent = raw;
      }
    }
    requestAnimationFrame(frame);
  }

  function initScrollReveals() {
    const items = document.querySelectorAll("[data-reveal]");
    if (!items.length) return;

    if (prefersReduced || !("IntersectionObserver" in window)) {
      items.forEach((el) => el.classList.add("is-visible"));
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (!entry.isIntersecting) return;
          const el = entry.target;
          const delay = parseInt(el.dataset.stagger || "0", 10);
          if (delay > 0) {
            el.style.transitionDelay = `${delay}ms`;
          }
          el.classList.add("is-visible");

          // Trigger expo counter if stat value inside
          el.querySelectorAll("[data-roll]").forEach((numEl) => {
            if (!numEl.dataset.rolled) {
              numEl.dataset.rolled = "1";
              animateCounter(numEl, numEl.textContent);
            }
          });
          observer.unobserve(el);
        });
      },
      { threshold: 0.14, rootMargin: "0px 0px -40px 0px" }
    );

    items.forEach((el) => observer.observe(el));
  }

  /* Hero simulator constellation canvas removed for zero-flicker static background */

  /* --------------------------------------------------------------------------
     4. Interactive Hero Fraud Verification Console & Signal Equalizer Canvas
     -------------------------------------------------------------------------- */
  const SIM_SCENARIOS = {
    fee_trap: {
      title: "Graduate Data Analyst (Urgent Joining)",
      company: "GlobalApex Staffing Solutions",
      contact: "hr.globalapex.careers@gmail.com",
      snippet: "Pay Rs. 1,499 refundable ID & laptop security deposit via UPI before offer letter release.",
      score: 91,
      level: "High Risk Detected",
      badgeClass: "badge-high",
      color: "#EF4444",
      waveAmp: 1.35,
      waveChaos: 1.0,
      flags: [
        "Registration / Security Fee Requested",
        "Free Gmail Contact vs Corporate Domain",
        "Artificial 2-Hour Urgency Trap",
      ],
      scannerHref: "/scanner?demo=fraud",
    },
    legit_role: {
      title: "Junior Cloud Data Engineer",
      company: "StackGrid Analytics Pvt. Ltd.",
      contact: "careers@stackgrid.io",
      snippet: "Structured 3-round technical assessment via official portal. Zero fees or deposits.",
      score: 12,
      level: "Lower Detected Risk",
      badgeClass: "badge-low",
      color: "#10B981",
      waveAmp: 0.55,
      waveChaos: 0.15,
      flags: [
        "Verified Domain Match (stackgrid.io)",
        "No Pre-Employment Payment Language",
        "Transparent Interview Rubric",
      ],
      scannerHref: "/scanner?tab=text",
    },
    phish_url: {
      title: "Remote AI Evaluator — Instant Payroll",
      company: "Unverified External Portal",
      contact: "https://bit.ly/hr-kyc-fast-onboarding",
      snippet: "Submit Aadhaar/PAN PDF & bank passbook through shortened link for guaranteed selection.",
      score: 84,
      level: "High Risk Detected",
      badgeClass: "badge-high",
      color: "#F59E0B",
      waveAmp: 1.2,
      waveChaos: 0.85,
      flags: [
        "URL Shortener Obfuscation Detected",
        "Sensitive KYC / Bank Document Request",
        "Guaranteed Selection Claim",
      ],
      scannerHref: "/scanner?tab=url",
    },
  };

  function initHeroSimulator() {
    const shell = document.getElementById("heroDeviceShell");
    const waveCanvas = document.getElementById("signalWaveformCanvas");
    if (!shell) return;

    const pills = shell.querySelectorAll("[data-sim-scenario]");
    const quickInput = document.getElementById("simQuickInput");
    const companyEl = document.getElementById("simCompany");
    const titleEl = document.getElementById("simTitle");
    const snippetEl = document.getElementById("simSnippet");
    const scoreEl = document.getElementById("simScoreVal");
    const badgeEl = document.getElementById("simRiskBadge");
    const ringEl = document.getElementById("simScoreArc");
    const flagsEl = document.getElementById("simFlagsList");
    const launchEl = document.getElementById("simLaunchBtn");

    let activeState = { ...SIM_SCENARIOS.fee_trap };
    let currentRingScore = activeState.score;

    // Subtle 3D perspective tilt on mouse hover
    if (!prefersReduced) {
      shell.addEventListener(
        "mousemove",
        (e) => {
          const rect = shell.getBoundingClientRect();
          const rx = ((e.clientY - rect.top) / rect.height - 0.5) * -5;
          const ry = ((e.clientX - rect.left) / rect.width - 0.5) * 6;
          shell.style.transform = `perspective(1100px) rotateX(${rx.toFixed(2)}deg) rotateY(${ry.toFixed(2)}deg)`;
        },
        { passive: true }
      );
      shell.addEventListener("mouseleave", () => {
        shell.style.transform = "perspective(1100px) rotateX(0deg) rotateY(0deg)";
      });
    }

    function applyScenario(state) {
      activeState = { ...state };
      if (companyEl) companyEl.textContent = `${state.company} • ${state.contact}`;
      if (titleEl) titleEl.textContent = state.title;
      if (snippetEl) snippetEl.textContent = state.snippet;
      if (badgeEl) {
        badgeEl.textContent = state.level;
        badgeEl.className = `badge ${state.badgeClass}`;
      }
      if (launchEl) launchEl.setAttribute("href", state.scannerHref || "/scanner");

      if (ringEl) {
        const circumference = 2 * Math.PI * 36;
        ringEl.style.strokeDasharray = `${circumference}`;
        ringEl.style.strokeDashoffset = `${circumference * (1 - state.score / 100)}`;
        ringEl.style.stroke = state.color;
      }

      if (scoreEl) {
        const startScore = currentRingScore;
        const endScore = state.score;
        const startTime = performance.now();
        function stepScore(now) {
          const t = Math.min(1, (now - startTime) / 420);
          const val = Math.round(startScore + (endScore - startScore) * t);
          scoreEl.textContent = String(val);
          scoreEl.style.color = state.color;
          if (t < 1 && !prefersReduced) {
            requestAnimationFrame(stepScore);
          } else {
            scoreEl.textContent = String(endScore);
            currentRingScore = endScore;
          }
        }
        requestAnimationFrame(stepScore);
      }

      if (flagsEl) {
        flagsEl.innerHTML = "";
        state.flags.forEach((flag, idx) => {
          const li = document.createElement("li");
          li.className = "sim-chip";
          li.style.animationDelay = `${idx * 70}ms`;
          li.innerHTML = `<span class="sim-chip-dot" style="background:${state.color}"></span><span>${flag}</span>`;
          flagsEl.appendChild(li);
        });
      }
    }

    pills.forEach((btn) => {
      btn.addEventListener("click", () => {
        pills.forEach((p) => p.classList.remove("active"));
        btn.classList.add("active");
        const key = btn.dataset.simScenario;
        if (SIM_SCENARIOS[key]) {
          if (quickInput) quickInput.value = "";
          applyScenario(SIM_SCENARIOS[key]);
        }
      });
    });

    if (quickInput) {
      quickInput.addEventListener("input", () => {
        const val = quickInput.value.trim().toLowerCase();
        if (!val) {
          applyScenario(SIM_SCENARIOS.fee_trap);
          return;
        }
        const highSignals = [];
        let score = 18;
        if (/fee|deposit|upi|pay|rs\.?\s*\d+|registration|charge|training cost/.test(val)) {
          score += 52;
          highSignals.push("Advance Payment / Fee Pattern Matched");
        }
        if (/gmail|yahoo|whatsapp|telegram|guaranteed|urgent|no interview/.test(val)) {
          score += 24;
          highSignals.push("Messaging-Only HR / Urgency Pattern");
        }
        if (/pan|aadhaar|otp|bank|kyc|bit\.ly|tinyurl/.test(val)) {
          score += 28;
          highSignals.push("Sensitive KYC or Shortened Link Cue");
        }
        if (/official|careers\.|technical round|no fee/.test(val)) {
          score = Math.max(8, score - 12);
          highSignals.push("Standard Corporate Hiring Language");
        }
        score = Math.min(98, score);
        const isHigh = score >= 61;
        const isMed = score >= 31 && score < 61;
        applyScenario({
          title: "Live Phrase Telemetry Preview",
          company: "Custom Instant Input",
          contact: "Client-side Heuristic Preview",
          snippet: quickInput.value.trim(),
          score,
          level: isHigh ? "High Risk Detected" : isMed ? "Moderate Warning" : "Lower Detected Risk",
          badgeClass: isHigh ? "badge-high" : isMed ? "badge-medium" : "badge-low",
          color: isHigh ? "#EF4444" : isMed ? "#F59E0B" : "#10B981",
          waveAmp: isHigh ? 1.3 : isMed ? 0.9 : 0.55,
          waveChaos: isHigh ? 0.95 : isMed ? 0.5 : 0.16,
          flags: highSignals.length
            ? highSignals
            : ["No obvious trap keywords — run full TF-IDF scan"],
          scannerHref: "/scanner?tab=text",
        });
      });
    }

    // Live reactive 60fps spectral threat equalizer canvas
    if (waveCanvas) {
      const ctx = waveCanvas.getContext("2d");
      let phase = 0;

      function renderWave() {
        const rect = waveCanvas.getBoundingClientRect();
        if (rect.width > 0 && rect.height > 0) {
          const dpr = Math.min(window.devicePixelRatio || 1, 2);
          if (waveCanvas.width !== Math.floor(rect.width * dpr)) {
            waveCanvas.width = Math.floor(rect.width * dpr);
            waveCanvas.height = Math.floor(rect.height * dpr);
          }
          ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
          ctx.clearRect(0, 0, rect.width, rect.height);

          const midY = rect.height / 2;
          const layers = [
            { freq: 0.022, speed: 0.055, alpha: 0.85, width: 2.0 },
            { freq: 0.038, speed: -0.04, alpha: 0.38, width: 1.3 },
          ];

          layers.forEach((layer, idx) => {
            ctx.beginPath();
            ctx.strokeStyle = activeState.color;
            ctx.globalAlpha = layer.alpha;
            ctx.lineWidth = layer.width;
            for (let x = 0; x <= rect.width; x += 3) {
              const norm = x / rect.width;
              const envelope = Math.sin(norm * Math.PI);
              const harmonic =
                Math.sin(x * layer.freq + phase * (idx === 0 ? 1 : -1.2)) +
                activeState.waveChaos *
                  0.45 *
                  Math.sin(x * layer.freq * 2.7 + phase * 1.9);
              const y = midY + harmonic * 12 * activeState.waveAmp * envelope;
              if (x === 0) ctx.moveTo(x, y);
              else ctx.lineTo(x, y);
            }
            ctx.stroke();
          });
          ctx.globalAlpha = 1;
        }
        if (!prefersReduced) {
          phase += 0.045;
          requestAnimationFrame(renderWave);
        }
      }
      requestAnimationFrame(renderWave);
    }

    applyScenario(SIM_SCENARIOS.fee_trap);
  }

  /* --------------------------------------------------------------------------
     5. Interactive Sticky Workflow Stage (Scroll + Click Switcher)
     -------------------------------------------------------------------------- */
  function initWorkflowStage() {
    const steps = document.querySelectorAll("[data-stage-step]");
    const panels = document.querySelectorAll("[data-stage-panel]");
    if (!steps.length || !panels.length) return;

    function activate(stepId) {
      steps.forEach((s) =>
        s.classList.toggle("active", s.dataset.stageStep === stepId)
      );
      panels.forEach((p) =>
        p.classList.toggle("active", p.dataset.stagePanel === stepId)
      );
    }

    steps.forEach((step) => {
      step.addEventListener("click", () => activate(step.dataset.stageStep));
      step.addEventListener("mouseenter", () => activate(step.dataset.stageStep));
    });

    if ("IntersectionObserver" in window && !prefersReduced) {
      const obs = new IntersectionObserver(
        (entries) => {
          entries.forEach((entry) => {
            if (entry.isIntersecting) {
              activate(entry.target.dataset.stageStep);
            }
          });
        },
        { rootMargin: "-38% 0px -48% 0px", threshold: 0.1 }
      );
      steps.forEach((s) => obs.observe(s));
    }
  }

  /* --------------------------------------------------------------------------
     6. Fanned Interactive Card Deck (Testimonials / Case Studies)
     -------------------------------------------------------------------------- */
  function initFannedDeck() {
    const deck = document.getElementById("fannedStoryDeck");
    if (!deck) return;
    const cards = Array.from(deck.querySelectorAll(".fanned-card"));
    const nextBtn = document.getElementById("deckNextBtn");
    const prevBtn = document.getElementById("deckPrevBtn");
    const indicator = document.getElementById("deckCounter");
    if (!cards.length) return;

    let frontIdx = 0;

    function layout() {
      cards.forEach((card, i) => {
        const offset = (i - frontIdx + cards.length) % cards.length;
        card.setAttribute("data-pos", String(offset));
      });
      if (indicator) {
        indicator.textContent = `${frontIdx + 1} / ${cards.length}`;
      }
    }

    function step(delta) {
      frontIdx = (frontIdx + delta + cards.length) % cards.length;
      layout();
    }

    cards.forEach((card) => {
      card.addEventListener("click", () => step(1));
    });
    if (nextBtn) nextBtn.addEventListener("click", () => step(1));
    if (prevBtn) prevBtn.addEventListener("click", () => step(-1));

    layout();
  }

  document.addEventListener("DOMContentLoaded", () => {
    initScrollDynamics();
    initScrollReveals();
    initHeroSimulator();
    initWorkflowStage();
    initFannedDeck();
  });
})();
