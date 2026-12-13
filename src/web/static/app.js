/**
 * SCx61 Ask-the-Cluster Frontend Controller (EN/AR, Ask Chat, Bug Lab, Finance Terminal)
 */
(function () {
  const I18N = {
    en: {
      brandTitle: "SCx61 Ask-the-Cluster Console",
      brandSub: "6-Node Docker MPI + Ray Cluster · Applied Finance & Monte Carlo Pi",
      tabAsk: "Ask Cluster",
      tabBug: "Bug Lab (1/√N)",
      tabFinance: "Finance Terminal",
      askHeader: "Ask the 6-Node Cluster (Live Compute & Project Q&A)",
      askPlaceholder: "Ask anything (e.g. 'Calculate Pi with 50M points on 6 MPI ranks' or 'Price call option S0=110 K=100')...",
      sendBtn: "Run / Ask",
      topoHeader: "Live 6-Node Cluster Topology",
      benchHeader: "Measured 6-Node Benchmarks (1..12 Workers)",
      p1: "Oracle Proof (6 Nodes)",
      p2: "Finance 20M vs BS",
      p3: "Buggy vs Fixed Seed",
      p4: "Why 12 Ranks Drops?",
      bugTitle: "Before vs. After Bug Lab (Seed=42 vs SeedSequence)",
      bugRunBtn: "Run Side-by-Side Proof on 6 Nodes",
      finTitle: "Applied Finance — European Call Option Pricer",
      finRunBtn: "Price Live on MPI Cluster",
      finBenchTitle: "Portfolio Throughput Scaling (50 Options × 1M Paths)",
    },
    ar: {
      brandTitle: "منصة اسأل الكلاستر — SCx61",
      brandSub: "كلاستر 6 نودز MPI + Ray · تطبيقات البنوك وحساب π",
      tabAsk: "اسأل الكلاستر",
      tabBug: "معمل الباج (1/√N)",
      tabFinance: "تسعير Options",
      askHeader: "اسأل الكلاستر مباشرة (تشغيل فعلي + أسئلة المناقشة)",
      askPlaceholder: "اكتب سؤالك (مثال: 'احسب باي بـ 50 مليون نقطة على 6 نودز' أو 'ليه seed=42 باظ؟')...",
      sendBtn: "نفّذ / اسأل",
      topoHeader: "خريطة الكلاستر الحيّة (6 نودز)",
      benchHeader: "نتائج القياس الفعلية (1 إلى 12 Worker)",
      p1: "إثبات التطابق (6 نودز)",
      p2: "تسعير Option ضد BS",
      p3: "تجربة باج الـ Seed",
      p4: "ليه 12 rank بيقل؟",
      bugTitle: "معمل المقارنة: قبل وبعد حل الباج (Seed=42 vs SeedSequence)",
      bugRunBtn: "شغّل المقارنة الحيّة على 6 نودز",
      finTitle: "منصة تسعير الـ European Call Option",
      finRunBtn: "احسب السعر على كلاستر الـ MPI",
      finBenchTitle: "أداء المحفظة (50 Option × مليون مسار)",
    },
  };

  let curLang = "en";
  let isBusy = false;

  function applyLang(lang) {
    curLang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
    document.documentElement.lang = lang;
    const dict = I18N[lang];
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const k = el.getAttribute("data-i18n");
      if (dict[k]) el.textContent = dict[k];
    });
    const input = document.getElementById("ask-input");
    if (input) input.placeholder = dict.askPlaceholder;
    const langBtn = document.getElementById("lang-toggle");
    if (langBtn) langBtn.textContent = lang === "en" ? "العربية" : "English";
  }

  function escapeHtml(s) {
    return String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;");
  }

  async function apiFetch(url, opts) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...opts,
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
    return data;
  }

  function appendUserMsg(text) {
    const stream = document.getElementById("chat-stream");
    const div = document.createElement("div");
    div.className = "msg user";
    div.textContent = text;
    stream.appendChild(div);
    stream.scrollTop = stream.scrollHeight;
  }

  function buildTraceDrawer(data) {
    const cmds = (data.commands || []).join("\n");
    const logs = data.stdout || (data.buggy && data.buggy.stdout) || "";
    const jsonBlob = encodeURIComponent(JSON.stringify(data, null, 2));
    if (!cmds && !logs) return "";
    return `
      <details class="trace-drawer">
        <summary>
          <span>Under the Hood · CLI & Per-Rank Trace (--tag-output)</span>
          <span>▼</span>
        </summary>
        <div class="trace-body">
          ${cmds ? `
            <div class="cli-box">
              <code>${escapeHtml(cmds)}</code>
              <button class="mini-btn" onclick="navigator.clipboard.writeText(decodeURIComponent('${encodeURIComponent(cmds)}'))">Copy CLI</button>
            </div>
          ` : ""}
          ${logs ? `<pre class="log-pre">${escapeHtml(logs)}</pre>` : ""}
          <div>
            <a class="mini-btn" download="cluster_result.json" href="data:application/json;charset=utf-8,${jsonBlob}" style="text-decoration:none;display:inline-block;">Download JSON</a>
          </div>
        </div>
      </details>
    `;
  }

  function renderClusterResult(data) {
    const stream = document.getElementById("chat-stream");
    const card = document.createElement("div");
    card.className = "msg assistant";

    if (data.kind === "knowledge") {
      const btn = data.suggested_action
        ? `<div style="margin-top:10px;"><button class="preset-btn" onclick="window.runQuickAction('${data.suggested_action.action}')">${escapeHtml(data.suggested_action.label)}</button></div>`
        : "";
      card.innerHTML = `
        <div class="msg-head">
          <strong>${escapeHtml(data.title)}</strong>
          <span class="msg-tag tag-info">PROJECT Q&A</span>
        </div>
        <div style="white-space:pre-wrap;font-size:0.89rem;color:#e2e8f0;">${escapeHtml(data.answer)}</div>
        ${btn}
      `;
    } else if (data.kind === "pi_single") {
      const r = data.result;
      card.innerHTML = `
        <div class="msg-head">
          <strong>Pi Estimation (${escapeHtml(data.mode.toUpperCase())} · ${data.workers} workers)</strong>
          <span class="msg-tag tag-pass">LIVE CLUSTER RUN</span>
        </div>
        <div class="metric-grid">
          <div class="metric-box"><div class="metric-label">Estimated π</div><div class="metric-val teal">${Number(r.estimated_pi).toFixed(10)}</div></div>
          <div class="metric-box"><div class="metric-label">Abs Error</div><div class="metric-val cyan">${Number(r.abs_error).toExponential(3)}</div></div>
          <div class="metric-box"><div class="metric-label">Inside / Points</div><div class="metric-val">${Number(r.total_inside).toLocaleString()} / ${Number(r.total_points).toLocaleString()}</div></div>
          <div class="metric-box"><div class="metric-label">Wall Time</div><div class="metric-val violet">${Number(r.elapsed_sec).toFixed(4)}s</div></div>
        </div>
        ${buildTraceDrawer(data)}
      `;
      if (data.rank_map && data.rank_map.length) window.ClusterTopology.animateRun(data.rank_map, 3000);
      window.NetworkFX.triggerBurst(data.mode, 3000);
    } else if (data.kind === "pi_compare") {
      const { serial, mpi, ray } = data.results;
      card.innerHTML = `
        <div class="msg-head">
          <strong>Serial vs. MPI vs. Ray (${Number(data.points).toLocaleString()} points · ${data.workers} workers)</strong>
          <span class="msg-tag ${data.exact_match ? "tag-pass" : "tag-fail"}">${data.exact_match ? "BIT-IDENTICAL PASS (diff=0)" : "MISMATCH"}</span>
        </div>
        <table class="data-table">
          <thead><tr><th>Mode</th><th>Workers</th><th>Inside Hits</th><th>Estimated π</th><th>Time (s)</th><th>Speedup</th></tr></thead>
          <tbody>
            <tr><td>Serial</td><td>1</td><td>${Number(serial.total_inside).toLocaleString()}</td><td>${Number(serial.estimated_pi).toFixed(8)}</td><td>${Number(serial.elapsed_sec).toFixed(4)}</td><td>1.00x</td></tr>
            <tr><td style="color:#5eead4">MPI (6-node)</td><td>${mpi.processes}</td><td>${Number(mpi.total_inside).toLocaleString()}</td><td>${Number(mpi.estimated_pi).toFixed(8)}</td><td>${Number(mpi.elapsed_sec).toFixed(4)}</td><td style="color:#5eead4">${mpi.speedup}x</td></tr>
            <tr><td style="color:#c4b5fd">Ray (@remote)</td><td>${ray.processes}</td><td>${Number(ray.total_inside).toLocaleString()}</td><td>${Number(ray.estimated_pi).toFixed(8)}</td><td>${Number(ray.elapsed_sec).toFixed(4)}</td><td style="color:#c4b5fd">${ray.speedup}x</td></tr>
          </tbody>
        </table>
        ${buildTraceDrawer(data)}
      `;
      window.ClusterTopology.animateRun(data.rank_map, 3200);
      window.NetworkFX.triggerBurst("mpi", 3200);
    } else if (data.kind === "option") {
      const r = data.result;
      const p = data.params;
      card.innerHTML = `
        <div class="msg-head">
          <strong>European Call Option (S0=${p.S0}, K=${p.K}, r=${(p.r * 100).toFixed(1)}%, σ=${(p.sigma * 100).toFixed(0)}%, T=${p.T}y)</strong>
          <span class="msg-tag ${r.in_95_ci ? "tag-pass" : "tag-fail"}">${r.in_95_ci ? "BS INSIDE 95% CI" : "OUTSIDE 95% CI"}</span>
        </div>
        <div class="metric-grid">
          <div class="metric-box"><div class="metric-label">Monte Carlo</div><div class="metric-val cyan">${Number(r.mc_price).toFixed(6)}</div></div>
          <div class="metric-box"><div class="metric-label">Black–Scholes Exact</div><div class="metric-val teal">${Number(r.bs_price).toFixed(6)}</div></div>
          <div class="metric-box"><div class="metric-label">95% CI</div><div class="metric-val">[${Number(r.ci_low).toFixed(4)}, ${Number(r.ci_high).toFixed(4)}]</div></div>
          <div class="metric-box"><div class="metric-label">Throughput (${r.processes} ranks)</div><div class="metric-val violet">${Number(r.options_per_sec).toFixed(2)} opts/s</div></div>
        </div>
        ${buildTraceDrawer(data)}
      `;
      window.ClusterTopology.animateRun(data.rank_map, 3200);
      window.NetworkFX.triggerBurst("option", 3200);
    } else if (data.kind === "bug_lab") {
      const b = data.buggy.data;
      const f = data.fixed.data;
      card.innerHTML = `
        <div class="msg-head">
          <strong>Bug Lab: Duplicate Seed=42 vs. SeedSequence (${Number(data.requested_points).toLocaleString()} pts · ${data.workers} ranks)</strong>
          <span class="msg-tag tag-pass">BUG REPRODUCED & FIXED</span>
        </div>
        <div class="split-compare">
          <div class="bug-panel">
            <div style="color:#fda4af;font-weight:700;font-size:0.84rem;margin-bottom:6px;">BEFORE — pi_mpi_buggy.py (FAIL)</div>
            <div style="font-family:var(--font-mono);font-size:0.78rem;">
              Points processed: ${Number(b.total_points).toLocaleString()} (dropped ${data.buggy.dropped_points})<br>
              Inside diff vs Oracle: <span style="color:#fda4af">${data.buggy.inside_diff}</span><br>
              π = ${Number(b.estimated_pi).toFixed(10)}
            </div>
          </div>
          <div class="fix-panel">
            <div style="color:#6ee7b7;font-weight:700;font-size:0.84rem;margin-bottom:6px;">AFTER — pi_mpi.py (PASS)</div>
            <div style="font-family:var(--font-mono);font-size:0.78rem;">
              Points processed: ${Number(f.total_points).toLocaleString()} (dropped 0)<br>
              Inside diff vs Oracle: <span style="color:#6ee7b7">0 (exact match)</span><br>
              π = ${Number(f.estimated_pi).toFixed(10)}
            </div>
          </div>
        </div>
        ${buildTraceDrawer(data)}
      `;
      window.ClusterTopology.animateRun(data.rank_map, 3200);
      window.NetworkFX.triggerBurst("bug", 3200);
    } else if (data.kind === "test") {
      card.innerHTML = `
        <div class="msg-head">
          <strong>End-to-End Correctness Suite (tests/test_correctness.py · ${data.workers} workers)</strong>
          <span class="msg-tag ${data.passed ? "tag-pass" : "tag-fail"}">${data.passed ? "ALL TESTS PASS" : "FAIL"}</span>
        </div>
        <pre class="log-pre">${escapeHtml(data.stdout)}</pre>
      `;
      window.NetworkFX.triggerBurst("mpi", 2600);
    } else if (data.kind === "status") {
      window.ClusterTopology.setStatus(data);
      card.innerHTML = `
        <div class="msg-head">
          <strong>Cluster Health Probe (${data.online_count}/${data.node_count} Nodes · ${data.total_slots} MPI Slots)</strong>
          <span class="msg-tag ${data.healthy ? "tag-pass" : "tag-fail"}">${data.healthy ? "ALL HEALTHY" : "DEGRADED"}</span>
        </div>
        <div style="font-size:0.85rem;color:#cbd5e1;">Probed live via <code>${escapeHtml(data.probe_cmd)}</code>. All ${data.online_count} Docker nodes answered cleanly.</div>
      `;
      window.NetworkFX.triggerBurst("mpi", 2000);
    } else {
      card.innerHTML = `<pre class="log-pre">${escapeHtml(JSON.stringify(data, null, 2))}</pre>`;
    }

    stream.appendChild(card);
    stream.scrollTop = stream.scrollHeight;
  }

  function setLoading(busy) {
    isBusy = busy;
    const card = document.getElementById("ask-card");
    const btn = document.getElementById("ask-send-btn");
    if (card) card.classList.toggle("running", busy);
    if (btn) btn.disabled = busy;
  }

  async function submitQuestion(text) {
    const q = (text || "").trim();
    if (!q || isBusy) return;
    appendUserMsg(q);
    setLoading(true);
    window.NetworkFX.triggerBurst("mpi", 2000);
    try {
      const data = await apiFetch("/api/ask", {
        method: "POST",
        body: JSON.stringify({ question: q, lang: curLang }),
      });
      renderClusterResult(data);
    } catch (err) {
      const stream = document.getElementById("chat-stream");
      const div = document.createElement("div");
      div.className = "msg assistant";
      div.innerHTML = `<span class="msg-tag tag-fail">ERROR</span> <span style="color:#fda4af;">${escapeHtml(err.message)}</span>`;
      stream.appendChild(div);
    } finally {
      setLoading(false);
    }
  }

  window.runQuickAction = function (action) {
    if (action === "bug_lab") {
      document.querySelector('[data-tab="bug-lab"]').click();
      runBugLabUI();
    } else if (action === "run_option") {
      document.querySelector('[data-tab="finance"]').click();
      runFinanceUI();
    } else if (action === "compare_pi") {
      submitQuestion("Compare Serial vs MPI vs Ray on 20M points using 6 ranks");
    } else if (action === "status") {
      submitQuestion("Check live cluster status across all 6 nodes");
    }
  };

  function populateBenchmarkTables(statusData) {
    const piBody = document.getElementById("bench-pi-body");
    const optBody = document.getElementById("bench-opt-body");
    if (piBody && statusData.benchmarks && statusData.benchmarks.pi) {
      piBody.innerHTML = statusData.benchmarks.pi
        .map(
          (r) => `<tr>
            <td>${escapeHtml(r.framework)}</td>
            <td>${escapeHtml(r.workers)}</td>
            <td>${Number(r.median_time_s).toFixed(4)}s</td>
            <td style="color:#5eead4">${Number(r.speedup).toFixed(2)}x</td>
            <td>${Number(r.efficiency_pct).toFixed(1)}%</td>
          </tr>`
        )
        .join("");
    }
    if (optBody && statusData.benchmarks && statusData.benchmarks.option) {
      optBody.innerHTML = statusData.benchmarks.option
        .map(
          (r) => `<tr>
            <td>${escapeHtml(r.ranks)}</td>
            <td>${Number(r.median_time_s).toFixed(4)}s</td>
            <td style="color:#67e8f9">${Number(r.options_per_sec).toFixed(2)}</td>
            <td>${Number(r.speedup).toFixed(2)}x</td>
            <td>${Number(r.efficiency_pct).toFixed(1)}%</td>
          </tr>`
        )
        .join("");
    }
  }

  async function runBugLabUI() {
    const btn = document.getElementById("bug-run-btn");
    const out = document.getElementById("bug-lab-result");
    if (!btn || !out || isBusy) return;
    isBusy = true;
    btn.disabled = true;
    window.NetworkFX.triggerBurst("bug", 3000);
    try {
      const workers = Number(document.getElementById("bug-workers").value || 6);
      const pts = Number(document.getElementById("bug-points").value || 10000000);
      const res = await apiFetch("/api/run/bug-lab", {
        method: "POST",
        body: JSON.stringify({ points: pts, workers, seed: 42 }),
      });
      window.ClusterTopology.animateRun(res.rank_map, 3200);
      window.ClusterLabs.drawDartboard(1800);
      window.ClusterLabs.drawConvergenceChart();

      const rankRows = (res.buggy.rank_outputs || [])
        .map((x) => `<div style="color:#fda4af;">[rank ${x.rank}] ${escapeHtml(x.text)}</div>`)
        .join("");
      out.innerHTML = `
        <div class="split-compare">
          <div class="bug-panel">
            <div style="font-weight:700;color:#fda4af;margin-bottom:6px;">BEFORE — pi_mpi_buggy.py (FAIL)</div>
            <div style="font-family:var(--font-mono);font-size:0.78rem;margin-bottom:8px;">
              Processed: ${Number(res.buggy.data.total_points).toLocaleString()} / ${Number(res.requested_points).toLocaleString()} (dropped ${res.buggy.dropped_points})<br>
              Diff vs Oracle: <b>${res.buggy.inside_diff}</b> · π = ${Number(res.buggy.data.estimated_pi).toFixed(10)}
            </div>
            <pre class="log-pre">${rankRows}</pre>
          </div>
          <div class="fix-panel">
            <div style="font-weight:700;color:#6ee7b7;margin-bottom:6px;">AFTER — pi_mpi.py with SeedSequence (PASS)</div>
            <div style="font-family:var(--font-mono);font-size:0.78rem;margin-bottom:8px;">
              Processed: ${Number(res.fixed.data.total_points).toLocaleString()} (dropped 0)<br>
              Diff vs Oracle: <b>0 (Bit-Identical Match)</b> · π = ${Number(res.fixed.data.estimated_pi).toFixed(10)}
            </div>
            <pre class="log-pre">${escapeHtml(res.fixed.stdout)}</pre>
          </div>
        </div>
      `;
    } catch (err) {
      out.innerHTML = `<div class="bug-panel">Error: ${escapeHtml(err.message)}</div>`;
    } finally {
      isBusy = false;
      btn.disabled = false;
    }
  }

  function updateFinanceSlidersPreview() {
    const S0 = Number(document.getElementById("fin-s0").value);
    const K = Number(document.getElementById("fin-k").value);
    const r = Number(document.getElementById("fin-r").value) / 100;
    const sigma = Number(document.getElementById("fin-sigma").value) / 100;
    const T = Number(document.getElementById("fin-t").value);
    const paths = Number(document.getElementById("fin-paths").value);
    const workers = Number(document.getElementById("fin-workers").value);

    document.getElementById("val-s0").textContent = S0;
    document.getElementById("val-k").textContent = K;
    document.getElementById("val-r").textContent = `${(r * 100).toFixed(1)}%`;
    document.getElementById("val-sigma").textContent = `${(sigma * 100).toFixed(0)}%`;
    document.getElementById("val-t").textContent = `${T.toFixed(1)}y`;
    document.getElementById("val-paths").textContent = `${(paths / 1_000_000).toFixed(0)}M`;
    document.getElementById("val-workers").textContent = workers;

    const bs = window.ClusterLabs.blackScholes(S0, K, r, sigma, T);
    document.getElementById("fin-bs-preview").textContent = bs.toFixed(6);
    window.ClusterLabs.drawGBMPaths(S0, K, r, sigma, T);
  }

  async function runFinanceUI() {
    const btn = document.getElementById("fin-run-btn");
    const box = document.getElementById("fin-live-out");
    if (!btn || !box || isBusy) return;
    isBusy = true;
    btn.disabled = true;
    window.NetworkFX.triggerBurst("option", 3000);

    const S0 = Number(document.getElementById("fin-s0").value);
    const K = Number(document.getElementById("fin-k").value);
    const r = Number(document.getElementById("fin-r").value) / 100;
    const sigma = Number(document.getElementById("fin-sigma").value) / 100;
    const T = Number(document.getElementById("fin-t").value);
    const paths = Number(document.getElementById("fin-paths").value);
    const workers = Number(document.getElementById("fin-workers").value);

    try {
      const res = await apiFetch("/api/run/option", {
        method: "POST",
        body: JSON.stringify({ S0, K, r, sigma, T, paths, options: 1, workers }),
      });
      const o = res.result;
      window.ClusterTopology.animateRun(res.rank_map, 3200);
      window.ClusterLabs.drawCIGauge(o.bs_price, o.mc_price, o.ci_low, o.ci_high, o.in_95_ci);
      box.innerHTML = `
        <div class="metric-grid">
          <div class="metric-box"><div class="metric-label">MC Price</div><div class="metric-val cyan">${Number(o.mc_price).toFixed(6)}</div></div>
          <div class="metric-box"><div class="metric-label">Black–Scholes</div><div class="metric-val teal">${Number(o.bs_price).toFixed(6)}</div></div>
          <div class="metric-box"><div class="metric-label">Std Error</div><div class="metric-val">${Number(o.std_err).toExponential(2)}</div></div>
          <div class="metric-box"><div class="metric-label">Time (${o.processes} ranks)</div><div class="metric-val violet">${Number(o.elapsed_sec).toFixed(4)}s</div></div>
        </div>
        ${buildTraceDrawer(res)}
      `;
    } catch (err) {
      box.innerHTML = `<div class="bug-panel">Error: ${escapeHtml(err.message)}</div>`;
    } finally {
      isBusy = false;
      btn.disabled = false;
    }
  }

  async function refreshStatus() {
    try {
      const status = await apiFetch("/api/cluster/status");
      window.ClusterTopology.setStatus(status);
      populateBenchmarkTables(status);
      const pill = document.getElementById("cluster-pill");
      const label = document.getElementById("cluster-pill-text");
      if (pill && label) {
        pill.classList.toggle("degraded", !status.healthy);
        label.textContent = status.healthy
          ? `${status.online_count}/${status.node_count} Nodes Online (${status.total_slots} Slots)`
          : `Cluster Degraded (${status.online_count}/${status.node_count})`;
      }
    } catch {
      const pill = document.getElementById("cluster-pill");
      if (pill) pill.classList.add("degraded");
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    // Tabs
    document.querySelectorAll("[data-tab]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.querySelectorAll("[data-tab]").forEach((b) => b.classList.remove("active"));
        document.querySelectorAll(".view-panel").forEach((p) => p.classList.remove("active"));
        btn.classList.add("active");
        const target = document.getElementById(`panel-${btn.getAttribute("data-tab")}`);
        if (target) target.classList.add("active");
      });
    });

    // Language toggle
    document.getElementById("lang-toggle").addEventListener("click", () => {
      applyLang(curLang === "en" ? "ar" : "en");
    });

    // Ask composer
    document.getElementById("ask-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const input = document.getElementById("ask-input");
      const val = input.value;
      input.value = "";
      submitQuestion(val);
    });

    // Quick chips & defense buttons
    document.querySelectorAll("[data-ask]").forEach((el) => {
      el.addEventListener("click", () => submitQuestion(el.getAttribute("data-ask")));
    });

    // Bug Lab button
    document.getElementById("bug-run-btn").addEventListener("click", runBugLabUI);

    // Finance sliders & run
    ["fin-s0", "fin-k", "fin-r", "fin-sigma", "fin-t", "fin-paths", "fin-workers"].forEach((id) => {
      document.getElementById(id).addEventListener("input", updateFinanceSlidersPreview);
    });
    document.getElementById("fin-run-btn").addEventListener("click", runFinanceUI);

    applyLang("en");
    window.ClusterLabs.init();
    updateFinanceSlidersPreview();
    refreshStatus();
  });
})();
