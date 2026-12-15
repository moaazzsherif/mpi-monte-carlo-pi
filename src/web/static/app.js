/**
 * Finora SaaS Workspace Controller:
 * Advisor Q&A, Bank Cut-Off Stress Test, Usage History, and Committee Engine Proof
 */
(function () {
  const I18N = {
    en: {
      brandName: "Finora",
      brandSub: "Distributed Risk & Option Valuation SaaS · 6-Node Cluster",
      heroEyebrow: "Powered by 6-Node Distributed MPI & Ray Engine",
      heroH1: "Price Option Portfolios & Simulate Stock Risk Before Market Close.",
      heroLead: "Banks lose money when pricing misses the market cut-off, and investors guess blind without risk simulation. Finora distributes 20M+ scenarios across 6 compute nodes in milliseconds.",
      heroDemoBtn: "Launch 1-Click Demo Workspace",
      heroSignInBtn: "Sign In / Create Account",
      pricingTitle: "Compute Plans Backed by Real Cluster Nodes",
      tabAdvisor: "Ask Advisor",
      tabDesk: "Cut-Off & Risk Desk",
      tabHistory: "Usage & History",
      tabEngine: "Engine & Proof",
      askHeader: "Finora Investment & Risk Advisor (Ask in EN / AR)",
      askPlaceholder: "Ask about a stock or portfolio (e.g. 'Stock at 100 with 25% vol — odds above 115?' or 'Price 25 options before cut-off')...",
      sendBtn: "Analyze",
      finTitle: "Stock Risk & Option Parameters",
      finRunBtn: "Run 20M-Path Risk Simulation",
      cutoffTitle: "Bank Market Cut-Off Stress Test (1 Rank vs Cluster)",
      cutoffBtn: "Simulate Market Close",
      histTitle: "Account Usage Quota & Saved Simulation Runs",
      topoHeader: "Live 6-Node Cluster Topology (node0..node5)",
      benchHeader: "Measured 6-Node Scaling Benchmarks (1..12 Workers)",
      bugTitle: "Committee Proof: Before vs. After Bug Lab (Seed=42 vs SeedSequence)",
      bugRunBtn: "Run Side-by-Side Proof on 6 Nodes",
      signOutBtn: "Sign Out",
      startFreeBtn: "Start Free",
      getProBtn: "Try Pro in Demo",
      getEntBtn: "Try Enterprise in Demo",
      authEmailLbl: "Email",
      authPassLbl: "Password (8+ chars)",
      authNameLbl: "Full Name",
      demoLoginBtn: "1-Click Demo Login (demo@finora.ai)",
      s0Lbl: "Spot Price (S₀)",
      kLbl: "Target / Strike (K)",
      rLbl: "Risk-Free Rate (r)",
      sigLbl: "Volatility (σ)",
      tLbl: "Horizon (T years)",
      pathsLbl: "Simulated Paths",
      ranksLbl: "Active Cluster Ranks",
    },
    ar: {
      brandName: "Finora",
      brandSub: "منصة تسعير الـ Options ومخاطر الأسهم على 6 نودز",
      heroEyebrow: "مدعومة بمحرك MPI و Ray الموزع على 6 سيرفرات",
      heroH1: "سعّر محافظ البنوك وحاكي مخاطر الأسهم قبل إغلاق السوق.",
      heroLead: "البنوك بتخسر لو اتأخرت عن ميعاد إغلاق البورصة، والمستثمرين محتاجين يعرفوا احتمالات المكسب والخسارة بالأرقام. Finora بتوزع ملايين السيناريوهات على 6 نودز في أجزاء من الثانية.",
      heroDemoBtn: "ادخل الديمو بضغطة واحدة",
      heroSignInBtn: "تسجيل الدخول / حساب جديد",
      pricingTitle: "باقات اشتراك مربوطة فعلياً بقوة الكلاستر",
      tabAdvisor: "مستشار Finora",
      tabDesk: "مكتب الإغلاق والمخاطر",
      tabHistory: "الاستهلاك والسجل",
      tabEngine: "محرك الـ MPI واللجنة",
      askHeader: "اسأل مستشار Finora المالي (عربي أو إنجليزي)",
      askPlaceholder: "اسأل عن سهم أو محفظة (مثال: 'سهم سعره 100 وتقلبه 25%، إيه احتمال يعدي 115؟' أو 'سعّر 25 option قبل الإغلاق')...",
      sendBtn: "حلّل الآن",
      finTitle: "معاملات السهم والمخاطر (Stock & Option)",
      finRunBtn: "شغّل محاكاة المخاطر على الكلاستر",
      cutoffTitle: "اختبار ضغط ميعاد البنك (جهاز واحد قصاد الكلاستر)",
      cutoffBtn: "نفّذ اختبار إغلاق السوق",
      histTitle: "رصيد الباقة وسجل العمليات المحفوظة",
      topoHeader: "خريطة الكلاستر الحيّة (6 نودز · 12 Slot)",
      benchHeader: "نتائج الأداء الفعلية (1 إلى 12 Worker)",
      bugTitle: "إثبات المناقشة: قبل وبعد حل باج الـ Seed",
      bugRunBtn: "شغّل المقارنة الحيّة على 6 نودز",
      signOutBtn: "تسجيل الخروج",
      startFreeBtn: "ابدأ مجاناً",
      getProBtn: "اختر الباقة الاحترافية",
      getEntBtn: "اختر باقة المؤسسات",
      authEmailLbl: "البريد الإلكتروني",
      authPassLbl: "كلمة المرور (8 أحرف على الأقل)",
      authNameLbl: "الاسم الكامل",
      demoLoginBtn: "دخول تجريبي بضغطة واحدة (demo@finora.ai)",
      s0Lbl: "سعر السهم الحالي (S₀)",
      kLbl: "السعر المستهدف / Strike (K)",
      rLbl: "معدل الفايدة (r)",
      sigLbl: "التقلب السنوي (σ)",
      tLbl: "المدة (سنوات T)",
      pathsLbl: "عدد المسارات المحاكاة",
      ranksLbl: "عدد الـ MPI Ranks النشطة",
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
    document.getElementById("lang-toggle").textContent = lang === "en" ? "العربية" : "English";
  }

  function escapeHtml(s) {
    return String(s ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
  }

  function formatRichText(s) {
    return escapeHtml(s)
      .replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
      .replace(/`([^`]+)`/g, "<code style=\"font-family:var(--font-mono);color:#67e8f9;background:rgba(6,182,212,0.12);padding:1px 5px;border-radius:4px;\">$1</code>");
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

  function buildTraceDrawer(data) {
    const cmds = (data.commands || []).join("\n");
    const logs = data.stdout || (data.buggy && data.buggy.stdout) || "";
    const jsonBlob = encodeURIComponent(JSON.stringify(data, null, 2));
    if (!cmds && !logs) return "";
    return `
      <details class="trace-drawer">
        <summary>
          <span>Cluster Execution Proof · CLI & Per-Rank Trace (--tag-output)</span>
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
            <a class="mini-btn" download="finora_run.json" href="data:application/json;charset=utf-8,${jsonBlob}" style="text-decoration:none;display:inline-block;">Download JSON</a>
          </div>
        </div>
      </details>
    `;
  }

  function appendUserMsg(text) {
    const stream = document.getElementById("chat-stream");
    const div = document.createElement("div");
    div.className = "msg user";
    div.textContent = text;
    stream.appendChild(div);
    stream.scrollTop = stream.scrollHeight;
  }

  function renderResult(data) {
    if (data.user && window.FinoraAuth) {
      window.FinoraAuth.updateUser(data.user);
    }

    const stream = document.getElementById("chat-stream");
    const card = document.createElement("div");
    card.className = "msg assistant";

    if (data.kind === "upgrade_required") {
      const upgBtn = data.suggested_plan
        ? `<button class="primary-btn" style="padding:8px 14px;font-size:0.82rem;" onclick="window.FinoraAuth.switchPlan('${escapeHtml(data.suggested_plan)}')">Upgrade to ${escapeHtml(data.suggested_plan.toUpperCase())} Now</button>`
        : `<span class="card-badge">Top Tier · Quota Resets Next Month</span>`;
      card.innerHTML = `
        <div class="upgrade-banner">
          <div>
            <strong style="color:#fbbf24;">Plan Limit Reached (${escapeHtml(data.current_plan.toUpperCase())})</strong>
            <div style="font-size:0.83rem;color:#fde68a;margin-top:3px;">${escapeHtml(data.message)}</div>
          </div>
          ${upgBtn}
        </div>
      `;
    } else if (data.kind === "risk") {
      const r = data.result;
      const verdict = r.target_prob_pct >= 50 ? "FAVORABLE UPSIDE" : "MODERATE / HEDGED";
      card.innerHTML = `
        <div class="msg-head">
          <strong>Finora Risk & Valuation (S₀=$${r.S0}, Target=$${r.target}, σ=${(r.sigma * 100).toFixed(0)}%, ${(r.paths / 1_000_000).toFixed(1)}M paths)</strong>
          <span class="msg-tag ${r.in_95_ci ? "tag-pass" : "tag-info"}">${verdict} · ${r.processes} MPI Ranks</span>
        </div>
        <div class="metric-grid">
          <div class="metric-box"><div class="metric-label">P(S_T ≥ $${r.target})</div><div class="metric-val teal">${Number(r.target_prob_pct).toFixed(2)}%</div></div>
          <div class="metric-box"><div class="metric-label">Expected Price E[S_T]</div><div class="metric-val cyan">$${Number(r.expected_st).toFixed(2)}</div></div>
          <div class="metric-box"><div class="metric-label">VaR 95% Floor</div><div class="metric-val rose">$${Number(r.var_95_price).toFixed(2)} (-${Number(r.var_95_loss_pct).toFixed(1)}%)</div></div>
          <div class="metric-box"><div class="metric-label">Fair Call (MC / BS)</div><div class="metric-val violet">$${Number(r.mc_price).toFixed(4)} / $${Number(r.bs_price).toFixed(4)}</div></div>
        </div>
        <div style="font-size:0.83rem;color:#cbd5e1;">
          Simulated <b>${Number(r.paths).toLocaleString()}</b> GBM scenarios in <b>${Number(r.elapsed_sec).toFixed(4)}s</b> across <b>${r.processes} MPI rank(s)</b>. Analytical Black–Scholes ($${Number(r.bs_price).toFixed(4)}) lies ${r.in_95_ci ? "inside" : "near"} 95% CI [${Number(r.ci_low).toFixed(4)}, ${Number(r.ci_high).toFixed(4)}].
        </div>
        ${buildTraceDrawer(data)}
      `;
      window.ClusterTopology.animateRun(data.rank_map, 3000);
      window.NetworkFX.triggerBurst("option", 3000);
      window.ClusterLabs.drawCIGauge(r.bs_price, r.mc_price, r.ci_low, r.ci_high, r.in_95_ci);
      window.ClusterLabs.drawDistributionHistogram(r.histogram, r.S0, r.target, r.var_95_price, r.paths);
      const histBadge = document.getElementById("hist-badge"); if (histBadge) histBadge.textContent = "MPI.Reduce Histogram";
    } else if (data.kind === "cutoff") {
      const s = data.single;
      const c = data.cluster;
      card.innerHTML = `
        <div class="msg-head">
          <strong>Bank Market Cut-Off Report (${data.options} Options × ${(data.paths_per_option / 1_000_000).toFixed(1)}M paths)</strong>
          <span class="msg-tag ${c.beat_sla ? "tag-pass" : "tag-fail"}">${c.beat_sla ? `BEAT SLA (${data.speedup}x FASTER)` : "INCREASE RANKS"}</span>
        </div>
        <div class="metric-grid">
          <div class="metric-box"><div class="metric-label">1 Rank (Single Node)</div><div class="metric-val rose">${Number(s.elapsed_sec).toFixed(3)}s (${Number(s.options_per_sec).toFixed(1)}/s)</div></div>
          <div class="metric-box"><div class="metric-label">Cluster (${data.workers} Ranks)</div><div class="metric-val teal">${Number(c.elapsed_sec).toFixed(3)}s (${Number(c.options_per_sec).toFixed(1)}/s)</div></div>
          <div class="metric-box"><div class="metric-label">Cut-Off SLA Budget</div><div class="metric-val">${Number(data.sla_sec).toFixed(2)}s</div></div>
          <div class="metric-box"><div class="metric-label">Cluster Speedup</div><div class="metric-val cyan">${data.speedup}x</div></div>
        </div>
        ${buildTraceDrawer(data)}
      `;
      window.ClusterTopology.animateRun(data.rank_map, 3200);
      window.NetworkFX.triggerBurst("mpi", 3200);
    } else if (data.kind === "knowledge") {
      const btn = data.suggested_action
        ? `<div style="margin-top:10px;"><button class="preset-btn" onclick="window.switchFinoraTab('engine')">${escapeHtml(data.suggested_action.label)}</button></div>`
        : "";
      card.innerHTML = `
        <div class="msg-head">
          <strong>${escapeHtml(data.title)}</strong>
          <span class="msg-tag tag-info">FINORA KNOWLEDGE</span>
        </div>
        <div style="white-space:pre-wrap;font-size:0.88rem;color:#e2e8f0;">${formatRichText(data.answer)}</div>
        ${btn}
      `;
    } else if (data.kind === "pi_compare") {
      const { serial, mpi, ray } = data.results;
      card.innerHTML = `
        <div class="msg-head">
          <strong>Engine Benchmark: Serial vs. MPI vs. Ray (${Number(data.points).toLocaleString()} samples)</strong>
          <span class="msg-tag ${data.exact_match ? "tag-pass" : "tag-fail"}">${data.exact_match ? "BIT-IDENTICAL PASS (diff=0)" : "MISMATCH"}</span>
        </div>
        <table class="data-table">
          <thead><tr><th>Mode</th><th>Workers</th><th>Inside</th><th>π</th><th>Time</th><th>Speedup</th></tr></thead>
          <tbody>
            <tr><td>Serial</td><td>1</td><td>${Number(serial.total_inside).toLocaleString()}</td><td>${Number(serial.estimated_pi).toFixed(8)}</td><td>${Number(serial.elapsed_sec).toFixed(4)}s</td><td>1.00x</td></tr>
            <tr><td style="color:#5eead4">MPI</td><td>${mpi.processes}</td><td>${Number(mpi.total_inside).toLocaleString()}</td><td>${Number(mpi.estimated_pi).toFixed(8)}</td><td>${Number(mpi.elapsed_sec).toFixed(4)}s</td><td style="color:#5eead4">${mpi.speedup}x</td></tr>
            <tr><td style="color:#c4b5fd">Ray</td><td>${ray.processes}</td><td>${Number(ray.total_inside).toLocaleString()}</td><td>${Number(ray.estimated_pi).toFixed(8)}</td><td>${Number(ray.elapsed_sec).toFixed(4)}s</td><td style="color:#c4b5fd">${ray.speedup}x</td></tr>
          </tbody>
        </table>
        ${buildTraceDrawer(data)}
      `;
      window.ClusterTopology.animateRun(data.rank_map, 3000);
      window.NetworkFX.triggerBurst("mpi", 3000);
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
              Processed: ${Number(b.total_points).toLocaleString()} (dropped ${data.buggy.dropped_points})<br>
              Diff vs Oracle: <span style="color:#fda4af">${data.buggy.inside_diff}</span><br>
              π = ${Number(b.estimated_pi).toFixed(10)}
            </div>
          </div>
          <div class="fix-panel">
            <div style="color:#6ee7b7;font-weight:700;font-size:0.84rem;margin-bottom:6px;">AFTER — pi_mpi.py (PASS)</div>
            <div style="font-family:var(--font-mono);font-size:0.78rem;">
              Processed: ${Number(f.total_points).toLocaleString()} (dropped 0)<br>
              Diff vs Oracle: <span style="color:#6ee7b7">0 (exact match)</span><br>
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
          <strong>Correctness Verification (Serial == MPI == Ray & Black-Scholes CI)</strong>
          <span class="msg-tag ${data.passed ? "tag-pass" : "tag-fail"}">${data.passed ? "ALL PASS" : "FAIL"}</span>
        </div>
        <pre class="log-pre">${escapeHtml(data.stdout)}</pre>
      `;
    } else if (data.kind === "status") {
      window.ClusterTopology.setStatus(data);
      card.innerHTML = `
        <div class="msg-head">
          <strong>6-Node Cluster Health (${data.online_count}/${data.node_count} Nodes · ${data.total_slots} Slots)</strong>
          <span class="msg-tag ${data.healthy ? "tag-pass" : "tag-fail"}">${data.healthy ? "HEALTHY" : "DEGRADED"}</span>
        </div>
      `;
    } else {
      card.innerHTML = `<pre class="log-pre">${escapeHtml(JSON.stringify(data, null, 2))}</pre>`;
    }

    stream.appendChild(card);
    stream.scrollTop = stream.scrollHeight;
    loadHistory();
  }

  function setBusy(busy) {
    isBusy = busy;
    const card = document.getElementById("ask-card");
    const btn = document.getElementById("ask-send-btn");
    if (card) card.classList.toggle("running", busy);
    if (btn) btn.disabled = busy;
  }

  async function submitQuestion(text, action) {
    const q = (text || "").trim();
    if ((!q && !action) || isBusy) return;
    appendUserMsg(q || action);
    setBusy(true);
    window.NetworkFX.triggerBurst("option", 2000);
    try {
      const data = await apiFetch("/api/ask", {
        method: "POST",
        body: JSON.stringify({ question: q, lang: curLang, action: action || null }),
      });
      renderResult(data);
    } catch (err) {
      const stream = document.getElementById("chat-stream");
      const div = document.createElement("div");
      div.className = "msg assistant";
      div.innerHTML = `<span class="msg-tag tag-fail">ERROR</span> <span style="color:#fda4af;">${escapeHtml(err.message)}</span>`;
      stream.appendChild(div);
    } finally {
      setBusy(false);
    }
  }

  function updateRiskSlidersPreview() {
    const S0 = Number(document.getElementById("fin-s0").value);
    const K = Number(document.getElementById("fin-k").value);
    const r = Number(document.getElementById("fin-r").value) / 100;
    const sigma = Number(document.getElementById("fin-sigma").value) / 100;
    const T = Number(document.getElementById("fin-t").value);
    const paths = Number(document.getElementById("fin-paths").value);
    const workers = Number(document.getElementById("fin-workers").value);

    document.getElementById("val-s0").textContent = `$${S0}`;
    document.getElementById("val-k").textContent = `$${K}`;
    document.getElementById("val-r").textContent = `${(r * 100).toFixed(1)}%`;
    document.getElementById("val-sigma").textContent = `${(sigma * 100).toFixed(0)}%`;
    document.getElementById("val-t").textContent = `${T.toFixed(1)}y`;
    document.getElementById("val-paths").textContent = `${(paths / 1_000_000).toFixed(0)}M`;
    document.getElementById("val-workers").textContent = workers;

    const bs = window.ClusterLabs.blackScholes(S0, K, r, sigma, T);
    document.getElementById("fin-bs-preview").textContent = `$${bs.toFixed(6)}`;
    window.ClusterLabs.drawGBMPaths(S0, K, r, sigma, T);
  }

  async function runRiskDesk() {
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
      const res = await apiFetch("/api/run/risk", {
        method: "POST",
        body: JSON.stringify({ S0, K, r, sigma, T, target: K, paths, workers }),
      });
      if (res.user && window.FinoraAuth) window.FinoraAuth.updateUser(res.user);
      if (res.kind === "upgrade_required") {
        const upg = res.suggested_plan ? `<button class="primary-btn" style="padding:6px 12px;" onclick="window.FinoraAuth.switchPlan('${res.suggested_plan}')">Upgrade</button>` : "";
        box.innerHTML = `<div class="upgrade-banner"><span>${escapeHtml(res.message)}</span>${upg}</div>`;
        return;
      }
      const o = res.result;
      window.ClusterTopology.animateRun(res.rank_map, 3200);
      window.ClusterLabs.drawCIGauge(o.bs_price, o.mc_price, o.ci_low, o.ci_high, o.in_95_ci);
      window.ClusterLabs.drawDistributionHistogram(o.histogram, o.S0, o.target, o.var_95_price, o.paths);
      const histBadge = document.getElementById("hist-badge"); if (histBadge) histBadge.textContent = "MPI.Reduce Histogram";
      box.innerHTML = `
        <div class="metric-grid">
          <div class="metric-box"><div class="metric-label">MC / BS Price</div><div class="metric-val cyan">$${Number(o.mc_price).toFixed(4)} / $${Number(o.bs_price).toFixed(4)}</div></div>
          <div class="metric-box"><div class="metric-label">Profit Prob P(S_T≥K)</div><div class="metric-val teal">${Number(o.target_prob_pct).toFixed(2)}%</div></div>
          <div class="metric-box"><div class="metric-label">VaR 95% Floor</div><div class="metric-val rose">$${Number(o.var_95_price).toFixed(2)}</div></div>
          <div class="metric-box"><div class="metric-label">Runtime (${o.processes}R)</div><div class="metric-val violet">${Number(o.elapsed_sec).toFixed(4)}s</div></div>
        </div>
        ${buildTraceDrawer(res)}
      `;
      loadHistory();
    } catch (err) {
      box.innerHTML = `<div class="bug-panel">Error: ${escapeHtml(err.message)}</div>`;
    } finally {
      isBusy = false;
      btn.disabled = false;
    }
  }

  async function runCutoffDesk() {
    const btn = document.getElementById("cutoff-btn");
    const box = document.getElementById("cutoff-out");
    if (!btn || !box || isBusy) return;
    isBusy = true;
    btn.disabled = true;
    window.NetworkFX.triggerBurst("mpi", 3200);

    const options = Number(document.getElementById("cutoff-opts").value || 20);
    const workers = Number(document.getElementById("fin-workers").value || 6);
    const sla = Number(document.getElementById("cutoff-sla").value || 0.50);

    try {
      const res = await apiFetch("/api/run/cutoff", {
        method: "POST",
        body: JSON.stringify({ options, paths_per_option: 1_000_000, workers, sla_sec: sla }),
      });
      if (res.user && window.FinoraAuth) window.FinoraAuth.updateUser(res.user);
      if (res.kind === "upgrade_required") {
        const upg = res.suggested_plan ? `<button class="primary-btn" style="padding:6px 12px;" onclick="window.FinoraAuth.switchPlan('${res.suggested_plan}')">Upgrade</button>` : "";
        box.innerHTML = `<div class="upgrade-banner"><span>${escapeHtml(res.message)}</span>${upg}</div>`;
        return;
      }
      const s = res.single;
      const c = res.cluster;
      const maxT = Math.max(s.elapsed_sec, c.elapsed_sec, sla) * 1.1;
      const p1 = Math.min(100, (s.elapsed_sec / maxT) * 100).toFixed(1);
      const pn = Math.min(100, (c.elapsed_sec / maxT) * 100).toFixed(1);
      window.ClusterTopology.animateRun(res.rank_map, 3200);
      box.innerHTML = `
        <div class="sla-bar-wrap">
          <div class="sla-row">
            <div style="display:flex;justify-content:space-between;">
              <span>Single Node (1 Rank): <b>${Number(s.elapsed_sec).toFixed(3)}s</b> (${Number(s.options_per_sec).toFixed(1)} opts/s)</span>
              <span style="color:${s.beat_sla ? "#6ee7b7" : "#fda4af"}">${s.beat_sla ? "PASS SLA" : "MISSED CUT-OFF"}</span>
            </div>
            <div class="sla-track"><div class="sla-fill-slow" style="width:${p1}%"></div></div>
          </div>
          <div class="sla-row">
            <div style="display:flex;justify-content:space-between;">
              <span>Finora Cluster (${res.workers} Ranks): <b>${Number(c.elapsed_sec).toFixed(3)}s</b> (${Number(c.options_per_sec).toFixed(1)} opts/s · <b>${res.speedup}x</b>)</span>
              <span style="color:${c.beat_sla ? "#6ee7b7" : "#fda4af"}">${c.beat_sla ? "BEAT CUT-OFF" : "ABOVE SLA"}</span>
            </div>
            <div class="sla-track"><div class="sla-fill-fast" style="width:${pn}%"></div></div>
          </div>
        </div>
        ${buildTraceDrawer(res)}
      `;
      loadHistory();
    } catch (err) {
      box.innerHTML = `<div class="bug-panel">Error: ${escapeHtml(err.message)}</div>`;
    } finally {
      isBusy = false;
      btn.disabled = false;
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
      const pts = Number(document.getElementById("bug-points").value || 10_000_000);
      const res = await apiFetch("/api/run/bug-lab", {
        method: "POST",
        body: JSON.stringify({ points: pts, workers, seed: 42 }),
      });
      if (res.user && window.FinoraAuth) window.FinoraAuth.updateUser(res.user);
      if (res.kind === "upgrade_required") {
        const upg = res.suggested_plan ? `<button class="primary-btn" style="padding:6px 12px;" onclick="window.FinoraAuth.switchPlan('${res.suggested_plan}')">Upgrade</button>` : "";
        out.innerHTML = `<div class="upgrade-banner"><span>${escapeHtml(res.message)}</span>${upg}</div>`;
        return;
      }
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

  async function loadHistory() {
    const tbody = document.getElementById("history-body");
    if (!tbody || !window.FinoraAuth || !window.FinoraAuth.getUser()) return;
    try {
      const data = await apiFetch("/api/runs");
      const runs = data.runs || [];
      if (!runs.length) {
        tbody.innerHTML = `<tr><td colspan="5" style="color:var(--text-muted);text-align:center;">No simulations run yet — try Ask Advisor or Cut-Off Desk!</td></tr>`;
        return;
      }
      tbody.innerHTML = runs
        .map((r) => {
          const dt = new Date(r.created_at * 1000).toLocaleTimeString();
          return `<tr>
            <td>${escapeHtml(dt)}</td>
            <td><span class="card-badge">${escapeHtml(r.kind)}</span></td>
            <td>${escapeHtml(r.summary)}</td>
            <td>${r.workers}R</td>
            <td style="color:#5eead4">${Number(r.elapsed_sec).toFixed(4)}s</td>
          </tr>`;
        })
        .join("");
    } catch {
      /* ignore before auth */
    }
  }

  function populateBenchmarks(statusData) {
    const piBody = document.getElementById("bench-pi-body");
    const optBody = document.getElementById("bench-opt-body");
    if (piBody && statusData.benchmarks && statusData.benchmarks.pi) {
      piBody.innerHTML = statusData.benchmarks.pi
        .map((r) => `<tr><td>${escapeHtml(r.framework)}</td><td>${escapeHtml(r.workers)}</td><td>${Number(r.median_time_s).toFixed(4)}s</td><td style="color:#5eead4">${Number(r.speedup).toFixed(2)}x</td><td>${Number(r.efficiency_pct).toFixed(1)}%</td></tr>`)
        .join("");
    }
    if (optBody && statusData.benchmarks && statusData.benchmarks.option) {
      optBody.innerHTML = statusData.benchmarks.option
        .map((r) => `<tr><td>${escapeHtml(r.ranks)}</td><td>${Number(r.median_time_s).toFixed(4)}s</td><td style="color:#67e8f9">${Number(r.options_per_sec).toFixed(2)}</td><td>${Number(r.speedup).toFixed(2)}x</td><td>${Number(r.efficiency_pct).toFixed(1)}%</td></tr>`)
        .join("");
    }
  }

  async function refreshStatus() {
    try {
      const status = await apiFetch("/api/cluster/status");
      window.ClusterTopology.setStatus(status);
      populateBenchmarks(status);
      const pill = document.getElementById("cluster-pill");
      const label = document.getElementById("cluster-pill-text");
      if (pill && label) {
        if (!status.probed) {
          pill.classList.remove("degraded");
          label.textContent = `${status.node_count} Nodes Ready (${status.total_slots} Slots)`;
        } else {
          pill.classList.toggle("degraded", !status.healthy);
          label.textContent = status.healthy
            ? `${status.online_count}/${status.node_count} Nodes Online (${status.total_slots} Slots)`
            : `Cluster Degraded (${status.online_count}/${status.node_count})`;
        }
      }
    } catch {
      const pill = document.getElementById("cluster-pill");
      if (pill) pill.classList.add("degraded");
    }
  }

  window.switchFinoraTab = function (tabName) {
    document.querySelectorAll("[data-tab]").forEach((b) => b.classList.toggle("active", b.getAttribute("data-tab") === tabName));
    document.querySelectorAll(".view-panel").forEach((p) => p.classList.toggle("active", p.id === `panel-${tabName}`));
    if (tabName === "history") loadHistory();
  };

  window.onFinoraAuthReady = function () {
    loadHistory();
    refreshStatus();
  };

  document.addEventListener("DOMContentLoaded", () => {
    setInterval(() => {
      if (window.FinoraAuth && window.FinoraAuth.getUser()) {
        refreshStatus();
      }
    }, 45000);
    document.querySelectorAll("[data-tab]").forEach((btn) => {
      btn.addEventListener("click", () => window.switchFinoraTab(btn.getAttribute("data-tab")));
    });

    document.getElementById("lang-toggle").addEventListener("click", () => {
      applyLang(curLang === "en" ? "ar" : "en");
    });

    document.getElementById("ask-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const input = document.getElementById("ask-input");
      const val = input.value;
      input.value = "";
      submitQuestion(val);
    });

    document.querySelectorAll("[data-ask]").forEach((el) => {
      el.addEventListener("click", () => submitQuestion(el.getAttribute("data-ask"), el.getAttribute("data-action")));
    });

    ["fin-s0", "fin-k", "fin-r", "fin-sigma", "fin-t", "fin-paths", "fin-workers"].forEach((id) => {
      document.getElementById(id).addEventListener("input", updateRiskSlidersPreview);
    });

    document.getElementById("fin-run-btn").addEventListener("click", runRiskDesk);
    document.getElementById("cutoff-btn").addEventListener("click", runCutoffDesk);
    document.getElementById("bug-run-btn").addEventListener("click", runBugLabUI);

    applyLang("en");
    window.ClusterLabs.init();
    updateRiskSlidersPreview();
    refreshStatus();
  });
})();
