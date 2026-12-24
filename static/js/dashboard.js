/**
 * VERIJOB AI — Chart.js Analytics Rendering for User & Admin Dashboards
 */
(function () {
  "use strict";

  function readJsonScript(id) {
    const el = document.getElementById(id);
    if (!el) return null;
    try {
      return JSON.parse(el.textContent);
    } catch (_err) {
      return null;
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    if (typeof window.Chart === "undefined") {
      return;
    }

    Chart.defaults.color = "#475569";
    Chart.defaults.borderColor = "rgba(15, 23, 42, 0.08)";
    Chart.defaults.font.family = "'Inter', sans-serif";

    // User Dashboard Charts
    const userPayload = readJsonScript("dashboardChartData");
    if (userPayload) {
      const distCanvas = document.getElementById("riskDistributionChart");
      if (distCanvas) {
        new Chart(distCanvas, {
          type: "doughnut",
          data: {
            labels: ["Lower Risk (0-30)", "Moderate Risk (31-60)", "Higher Risk (61-100)"],
            datasets: [
              {
                data: userPayload.distribution || [0, 0, 0],
                backgroundColor: ["#10B981", "#F59E0B", "#EF4444"],
                borderColor: "#FFFFFF",
                borderWidth: 3,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: "66%",
            plugins: {
              legend: { position: "bottom" },
            },
          },
        });
      }

      const trendCanvas = document.getElementById("riskTrendChart");
      if (trendCanvas) {
        new Chart(trendCanvas, {
          type: "line",
          data: {
            labels: userPayload.trend_labels && userPayload.trend_labels.length ? userPayload.trend_labels : ["No Scans Yet"],
            datasets: [
              {
                label: "Risk Score (0-100)",
                data: userPayload.trend_scores && userPayload.trend_scores.length ? userPayload.trend_scores : [0],
                borderColor: "#2563EB",
                backgroundColor: "rgba(37, 99, 235, 0.12)",
                fill: true,
                tension: 0.32,
                pointBackgroundColor: "#C2831A",
                pointRadius: 4,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
              y: { min: 0, max: 100 },
            },
            plugins: {
              legend: { display: false },
            },
          },
        });
      }
    }

    // Admin Dashboard Charts
    const adminPayload = readJsonScript("adminChartData");
    if (adminPayload) {
      const adminRiskCanvas = document.getElementById("adminRiskChart");
      if (adminRiskCanvas) {
        new Chart(adminRiskCanvas, {
          type: "bar",
          data: {
            labels: ["Lower Risk", "Moderate Risk", "Higher Risk"],
            datasets: [
              {
                label: "Scanned Jobs",
                data: adminPayload.risk_counts || [0, 0, 0],
                backgroundColor: ["rgba(16,185,129,0.75)", "rgba(245,158,11,0.75)", "rgba(239,68,68,0.8)"],
                borderRadius: 8,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: { y: { beginAtZero: true, ticks: { precision: 0 } } },
          },
        });
      }

      const adminReportCanvas = document.getElementById("adminReportChart");
      if (adminReportCanvas) {
        new Chart(adminReportCanvas, {
          type: "doughnut",
          data: {
            labels: ["Pending Review", "Approved", "Rejected"],
            datasets: [
              {
                data: adminPayload.report_counts || [0, 0, 0],
                backgroundColor: ["#F59E0B", "#10B981", "#2563EB"],
                borderColor: "#FFFFFF",
                borderWidth: 3,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: "65%",
            plugins: { legend: { position: "bottom" } },
          },
        });
      }
    }
  });
})();
