/**
 * Interactive Visual Labs:
 * 1) Before vs. After Bug Lab (Seed=42 vs SeedSequence + 1/sqrt(N) convergence + Dartboard)
 * 2) Applied Finance Terminal (Options Sliders + 95% CI Gauge + GBM Paths + Throughput Chart)
 */
(function () {
  function normCdf(x) {
    const t = 1 / (1 + 0.2316419 * Math.abs(x));
    const d = 0.3989422804 * Math.exp((-x * x) / 2);
    const p = d * t * (0.31938153 + t * (-0.356563782 + t * (1.781477937 + t * (-1.821255978 + t * 1.330274429))));
    return x > 0 ? 1 - p : p;
  }

  function blackScholes(S0, K, r, sigma, T) {
    if (T <= 0) return Math.max(S0 - K, 0);
    const sqrtT = Math.sqrt(T);
    const d1 = (Math.log(S0 / K) + (r + 0.5 * sigma * sigma) * T) / (sigma * sqrtT);
    const d2 = d1 - sigma * sqrtT;
    return S0 * normCdf(d1) - K * Math.exp(-r * T) * normCdf(d2);
  }

  // ---- 1. Bug Lab Visuals ----
  function drawDartboard(pointsCount) {
    const canvas = document.getElementById("dartboard-canvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    const pad = 28;
    const size = Math.min(w, h) - pad * 2;
    const ox = (w - size) / 2;
    const oy = (h - size) / 2;

    // Unit square frame
    ctx.strokeStyle = "rgba(148, 163, 184, 0.35)";
    ctx.lineWidth = 1.4;
    ctx.strokeRect(ox, oy, size, size);

    // Quarter-circle arc centered at bottom-left (ox, oy + size)
    ctx.beginPath();
    ctx.arc(ox, oy + size, size, -Math.PI / 2, 0);
    ctx.strokeStyle = "#2dd4bf";
    ctx.lineWidth = 2.2;
    ctx.stroke();

    // Sample animated points
    const n = Math.min(1800, pointsCount || 1500);
    let inside = 0;
    for (let i = 0; i < n; i++) {
      const rx = Math.random();
      const ry = Math.random();
      const hit = rx * rx + ry * ry <= 1.0;
      if (hit) inside++;
      ctx.fillStyle = hit ? "rgba(45, 212, 191, 0.78)" : "rgba(244, 63, 94, 0.65)";
      ctx.fillRect(ox + rx * size, oy + (1 - ry) * size, 2.1, 2.1);
    }

    const est = (4 * inside) / n;
    ctx.fillStyle = "#e2e8f0";
    ctx.font = "600 12px ui-monospace, monospace";
    ctx.fillText(`Preview (${n} pts): inside=${inside} -> pi≈${est.toFixed(4)}`, ox, oy - 9);
  }

  function drawConvergenceChart() {
    const canvas = document.getElementById("convergence-canvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    const pad = { l: 54, r: 20, t: 30, b: 36 };
    const pw = w - pad.l - pad.r;
    const ph = h - pad.t - pad.b;

    // Axes
    ctx.strokeStyle = "rgba(148, 163, 184, 0.35)";
    ctx.lineWidth = 1.2;
    ctx.beginPath();
    ctx.moveTo(pad.l, pad.t);
    ctx.lineTo(pad.l, h - pad.b);
    ctx.lineTo(w - pad.r, h - pad.b);
    ctx.stroke();

    const labels = ["10^4", "10^5", "10^6", "10^7", "10^8"];
    // Theoretical & observed 1/sqrt(N) decay vs frozen 6-rank duplicate seed
    const fixedErr = [0.016, 0.0051, 0.0016, 0.00048, 0.000025];
    const buggyErr = [0.016, 0.014, 0.0135, 0.0135, 0.0135];

    const yMin = Math.log10(0.000015);
    const yMax = Math.log10(0.03);
    const xAt = (i) => pad.l + (i / (labels.length - 1)) * pw;
    const yAt = (val) => {
      const norm = (Math.log10(val) - yMin) / (yMax - yMin);
      return h - pad.b - Math.max(0, Math.min(1, norm)) * ph;
    };

    // Grid & labels
    ctx.font = "11px ui-monospace, monospace";
    ctx.fillStyle = "#94a3b8";
    labels.forEach((lbl, i) => {
      const x = xAt(i);
      ctx.strokeStyle = "rgba(148, 163, 184, 0.12)";
      ctx.beginPath();
      ctx.moveTo(x, pad.t);
      ctx.lineTo(x, h - pad.b);
      ctx.stroke();
      ctx.fillText(lbl, x - 12, h - 14);
    });

    // Plot Buggy line (stalled variance)
    ctx.strokeStyle = "#fb7185";
    ctx.lineWidth = 2.4;
    ctx.setLineDash([6, 4]);
    ctx.beginPath();
    buggyErr.forEach((v, i) => (i === 0 ? ctx.moveTo(xAt(i), yAt(v)) : ctx.lineTo(xAt(i), yAt(v))));
    ctx.stroke();
    ctx.setLineDash([]);

    // Plot Fixed 1/sqrt(N) line
    ctx.strokeStyle = "#2dd4bf";
    ctx.lineWidth = 2.6;
    ctx.beginPath();
    fixedErr.forEach((v, i) => (i === 0 ? ctx.moveTo(xAt(i), yAt(v)) : ctx.lineTo(xAt(i), yAt(v))));
    ctx.stroke();

    fixedErr.forEach((v, i) => {
      ctx.fillStyle = "#2dd4bf";
      ctx.beginPath();
      ctx.arc(xAt(i), yAt(v), 4, 0, Math.PI * 2);
      ctx.fill();
      ctx.fillStyle = "#fb7185";
      ctx.beginPath();
      ctx.arc(xAt(i), yAt(buggyErr[i]), 3.5, 0, Math.PI * 2);
      ctx.fill();
    });

    ctx.fillStyle = "#e2e8f0";
    ctx.font = "600 12px system-ui, sans-serif";
    ctx.fillText("Error Scaling: SeedSequence (1/√N) vs Duplicate seed=42", pad.l, 18);
    ctx.fillStyle = "#2dd4bf";
    ctx.fillText("— SeedSequence (2.5e-5 @ 10^8)", w - 215, 44);
    ctx.fillStyle = "#fb7185";
    ctx.fillText("-- Buggy Duplicate Seed", w - 215, 62);
  }

  // ---- 2. Finance Terminal Visuals ----
  function drawCIGauge(bs, mc, ciLow, ciHigh, inCi) {
    const canvas = document.getElementById("ci-canvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    const pad = 42;
    const barW = w - pad * 2;
    const cy = h * 0.54;

    const span = Math.max(ciHigh - ciLow, Math.abs(bs - mc) * 2.4, 0.02);
    const minV = Math.min(ciLow, bs) - span * 0.35;
    const maxV = Math.max(ciHigh, bs) + span * 0.35;
    const mapX = (v) => pad + ((v - minV) / Math.max(1e-9, maxV - minV)) * barW;

    // Axis
    ctx.strokeStyle = "rgba(148, 163, 184, 0.3)";
    ctx.lineWidth = 2;
    ctx.beginPath();
    ctx.moveTo(pad, cy);
    ctx.lineTo(w - pad, cy);
    ctx.stroke();

    // 95% CI Span Bar
    const xL = mapX(ciLow);
    const xH = mapX(ciHigh);
    ctx.strokeStyle = inCi ? "#10b981" : "#f43f5e";
    ctx.lineWidth = 8;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(xL, cy);
    ctx.lineTo(xH, cy);
    ctx.stroke();

    // MC Point
    const xMC = mapX(mc);
    ctx.fillStyle = "#38bdf8";
    ctx.beginPath();
    ctx.arc(xMC, cy, 7, 0, Math.PI * 2);
    ctx.fill();

    // Black-Scholes Exact Marker
    const xBS = mapX(bs);
    ctx.strokeStyle = "#f59e0b";
    ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(xBS, cy - 18);
    ctx.lineTo(xBS, cy + 18);
    ctx.stroke();

    ctx.font = "600 11.5px ui-monospace, monospace";
    ctx.fillStyle = "#e2e8f0";
    ctx.fillText(`95% CI: [${ciLow.toFixed(4)}, ${ciHigh.toFixed(4)}]`, pad, 22);
    ctx.fillStyle = inCi ? "#6ee7b7" : "#fda4af";
    ctx.fillText(inCi ? "PASS: Black-Scholes inside 95% CI" : "OUTSIDE 95% CI (increase paths)", w - 255, 22);

    ctx.fillStyle = "#38bdf8";
    ctx.fillText(`MC=${mc.toFixed(4)}`, Math.max(pad, xMC - 34), cy + 32);
    ctx.fillStyle = "#fbbf24";
    ctx.fillText(`BS=${bs.toFixed(4)}`, Math.max(pad, xBS - 34), cy - 24);
  }

  function drawGBMPaths(S0, K, r, sigma, T) {
    const canvas = document.getElementById("gbm-canvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    const pad = { l: 44, r: 16, t: 28, b: 28 };
    const pw = w - pad.l - pad.r;
    const ph = h - pad.t - pad.b;

    const steps = 36;
    const nPaths = 18;
    const dt = T / steps;
    const paths = [];
    let minS = Math.min(S0, K) * 0.75;
    let maxS = Math.max(S0, K) * 1.35;

    for (let p = 0; p < nPaths; p++) {
      const arr = [S0];
      let cur = S0;
      for (let s = 0; s < steps; s++) {
        // Box-Muller normal
        const u1 = Math.max(1e-7, Math.random());
        const u2 = Math.random();
        const z = Math.sqrt(-2 * Math.log(u1)) * Math.cos(2 * Math.PI * u2);
        cur = cur * Math.exp((r - 0.5 * sigma * sigma) * dt + sigma * Math.sqrt(dt) * z);
        arr.push(cur);
        if (cur < minS) minS = cur;
        if (cur > maxS) maxS = cur;
      }
      paths.push(arr);
    }

    const xAt = (s) => pad.l + (s / steps) * pw;
    const yAt = (val) => h - pad.b - ((val - minS) / Math.max(1, maxS - minS)) * ph;

    // Strike horizontal line
    const yK = yAt(K);
    ctx.strokeStyle = "#f59e0b";
    ctx.setLineDash([5, 4]);
    ctx.lineWidth = 1.6;
    ctx.beginPath();
    ctx.moveTo(pad.l, yK);
    ctx.lineTo(w - pad.r, yK);
    ctx.stroke();
    ctx.setLineDash([]);

    // Sample GBM trajectories
    paths.forEach((arr) => {
      const itm = arr[arr.length - 1] > K;
      ctx.strokeStyle = itm ? "rgba(45, 212, 191, 0.55)" : "rgba(148, 163, 184, 0.30)";
      ctx.lineWidth = itm ? 1.5 : 1.0;
      ctx.beginPath();
      arr.forEach((v, i) => (i === 0 ? ctx.moveTo(xAt(i), yAt(v)) : ctx.lineTo(xAt(i), yAt(v))));
      ctx.stroke();
    });

    ctx.fillStyle = "#e2e8f0";
    ctx.font = "600 11.5px ui-monospace, monospace";
    ctx.fillText(`GBM Sample Paths (S0=${S0}, K=${K}, σ=${(sigma * 100).toFixed(0)}%)`, pad.l, 18);
    ctx.fillStyle = "#fbbf24";
    ctx.fillText(`Strike K=${K}`, w - 102, Math.max(36, yK - 6));
  }

  function drawDistributionHistogram(bins, S0, targetPx, var95Price, pathsCount) {
    const canvas = document.getElementById("hist-canvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    const w = canvas.width;
    const h = canvas.height;
    ctx.clearRect(0, 0, w, h);

    if (!bins || !bins.length) return;
    const pad = { l: 36, r: 16, t: 30, b: 30 };
    const pw = w - pad.l - pad.r;
    const ph = h - pad.t - pad.b;

    const maxCnt = Math.max(...bins.map((b) => b.count), 1);
    const minP = bins[0].lo;
    const maxP = bins[bins.length - 1].hi;
    const bw = pw / bins.length;

    bins.forEach((b, i) => {
      const mid = 0.5 * (b.lo + b.hi);
      const bh = (b.count / maxCnt) * ph;
      const x = pad.l + i * bw;
      const y = h - pad.b - bh;

      if (mid <= var95Price) {
        ctx.fillStyle = "rgba(244, 63, 94, 0.78)"; // VaR 95% tail risk
      } else if (mid >= targetPx) {
        ctx.fillStyle = "rgba(20, 184, 166, 0.82)"; // Profit / Target region
      } else {
        ctx.fillStyle = "rgba(56, 189, 248, 0.45)";
      }
      ctx.fillRect(x + 0.5, y, Math.max(1, bw - 1.5), bh);
    });

    const xOf = (px) => pad.l + ((px - minP) / Math.max(1e-6, maxP - minP)) * pw;

    // Draw Target / Strike line
    if (targetPx >= minP && targetPx <= maxP) {
      const xt = xOf(targetPx);
      ctx.strokeStyle = "#2dd4bf";
      ctx.setLineDash([4, 3]);
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.moveTo(xt, pad.t);
      ctx.lineTo(xt, h - pad.b);
      ctx.stroke();
      ctx.setLineDash([]);
      ctx.fillStyle = "#5eead4";
      ctx.font = "600 10.5px ui-monospace, monospace";
      ctx.fillText(`Target=${targetPx.toFixed(0)}`, Math.min(w - 86, Math.max(pad.l, xt + 4)), pad.t + 12);
    }

    // Draw VaR 95% line
    if (var95Price >= minP && var95Price <= maxP) {
      const xv = xOf(var95Price);
      ctx.strokeStyle = "#fb7185";
      ctx.lineWidth = 1.8;
      ctx.beginPath();
      ctx.moveTo(xv, pad.t);
      ctx.lineTo(xv, h - pad.b);
      ctx.stroke();
      ctx.fillStyle = "#fda4af";
      ctx.font = "600 10.5px ui-monospace, monospace";
      ctx.fillText(`VaR95=${var95Price.toFixed(1)}`, Math.max(pad.l, xv - 38), pad.t + 26);
    }

    ctx.fillStyle = "#e2e8f0";
    ctx.font = "600 11.5px ui-monospace, monospace";
    const pLabel = pathsCount
      ? `${(pathsCount / 1_000_000).toFixed(pathsCount >= 1_000_000 ? 0 : 1)}M-Path Histogram`
      : "Preview · Run Simulation for Live Data";
    ctx.fillText(`Terminal Price Distribution (${pLabel})`, pad.l, 18);
    ctx.fillStyle = "#94a3b8";
    ctx.fillText(`$${minP.toFixed(0)}`, pad.l, h - 10);
    ctx.fillText(`Spot $${S0}`, Math.max(pad.l + 40, xOf(S0) - 22), h - 10);
    ctx.fillText(`$${maxP.toFixed(0)}`, w - 48, h - 10);
  }

  function init() {
    drawDartboard(1600);
    drawConvergenceChart();
    drawCIGauge(8.021352, 8.024409, 8.018625, 8.030193, true);
    drawGBMPaths(100, 105, 0.05, 0.20, 1.0);
    // Initial sample histogram bell curve preview
    const demoBins = Array.from({ length: 40 }, (_, i) => {
      const lo = 55 + i * 2.5;
      const mid = lo + 1.25;
      const z = (Math.log(mid / 100) - 0.03) / 0.2;
      const cnt = Math.round(1000 * Math.exp(-0.5 * z * z));
      return { lo, hi: lo + 2.5, count: cnt };
    });
    drawDistributionHistogram(demoBins, 100, 105, 75.5, 0);
  }

  window.ClusterLabs = {
    blackScholes,
    drawDartboard,
    drawConvergenceChart,
    drawCIGauge,
    drawGBMPaths,
    drawDistributionHistogram,
    init,
  };
})();
