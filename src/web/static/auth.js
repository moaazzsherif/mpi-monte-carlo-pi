/**
 * Finora SaaS Authentication, Session Restore & Plan Switching Controller
 */
(function () {
  let currentUser = null;
  let allPlans = [];
  let modalMode = "login"; // "login" | "register"

  async function apiJson(url, opts) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json" },
      ...opts,
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.error || `HTTP ${res.status}`);
    return data;
  }

  function formatPaths(n) {
    if (n >= 1_000_000_000) return `${(n / 1_000_000_000).toFixed(1)}B`;
    if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
    return Number(n || 0).toLocaleString();
  }

  function updateWorkspaceUserUI(user) {
    currentUser = user;
    const landing = document.getElementById("landing-view");
    const workspace = document.getElementById("workspace-view");

    if (!user) {
      landing.classList.remove("hidden");
      workspace.classList.add("hidden");
      return;
    }

    landing.classList.add("hidden");
    workspace.classList.remove("hidden");

    const pInfo = user.plan_info || {};
    const planBtn = document.getElementById("user-plan-btn");
    const planLabel = document.getElementById("user-plan-label");
    if (planBtn) {
      planBtn.className = `plan-pill tier-${user.plan}`;
    }
    if (planLabel) planLabel.textContent = `${pInfo.name || user.plan} (${pInfo.max_workers || 1}R)`;

    const capsEl = document.getElementById("caps-summary");
    if (capsEl) {
      const rayTxt = pInfo.ray_enabled ? "✓ Ray + 12 Slots" : "🔒 Ray (Enterprise)";
      const bugTxt = (pInfo.max_workers || 1) >= 2 ? "✓ 6-Node MPI & Bug Lab" : "🔒 6-Node Scaling (Pro)";
      capsEl.innerHTML = `<b style="color:#f8fafc;">${pInfo.name}</b> · Max <code>${pInfo.max_workers}</code> Rank(s) · <code>${((pInfo.max_paths || 0) / 1_000_000).toFixed(0)}M</code> Paths/Run · <code>${pInfo.max_options}</code> Options · ${bugTxt} · ${rayTxt}`;
    }

    // Auto-select compatible Cut-Off portfolio size & Bug Lab ranks for active plan
    const cutoffSel = document.getElementById("cutoff-opts");
    if (cutoffSel && Number(cutoffSel.value) > (pInfo.max_options || 5)) {
      cutoffSel.value = user.plan === "starter" ? "5" : "20";
    }
    const bugWorkersSel = document.getElementById("bug-workers");
    if (bugWorkersSel && pInfo.max_workers >= 6 && Number(bugWorkersSel.value) > pInfo.max_workers) {
      bugWorkersSel.value = "6";
    }

    // Highlight locked tier tags on presets when below required plan
    const tierOrder = { starter: 0, pro: 1, enterprise: 2 };
    const curRank = tierOrder[user.plan] ?? 0;
    document.querySelectorAll("[data-min-plan]").forEach((el) => {
      const req = el.getAttribute("data-min-plan");
      const locked = curRank < (tierOrder[req] ?? 0);
      el.style.opacity = locked ? "0.62" : "1";
      el.title = locked ? `Requires ${req.toUpperCase()} plan (click to preview upgrade)` : "";
    });

    const userEmailEl = document.getElementById("user-name-label");
    if (userEmailEl) userEmailEl.textContent = user.name || user.email;

    const pct = Math.min(100, ((user.paths_used || 0) / Math.max(1, user.paths_quota || 1)) * 100);
    const quotaText = document.getElementById("quota-text");
    const quotaBar = document.getElementById("quota-fill");
    if (quotaText) quotaText.textContent = `${formatPaths(user.paths_used)} / ${formatPaths(user.paths_quota)} paths`;
    if (quotaBar) quotaBar.style.width = `${pct.toFixed(1)}%`;

    // Sync sliders caps to user's plan
    const rankSlider = document.getElementById("fin-workers");
    const pathsSlider = document.getElementById("fin-paths");
    if (rankSlider && pInfo.max_workers) {
      rankSlider.max = String(pInfo.max_workers);
      if (Number(rankSlider.value) > pInfo.max_workers) {
        rankSlider.value = String(pInfo.max_workers);
      }
      rankSlider.dispatchEvent(new Event("input"));
    }
    if (pathsSlider && pInfo.max_paths) {
      pathsSlider.max = String(pInfo.max_paths);
      if (Number(pathsSlider.value) > pInfo.max_paths) {
        pathsSlider.value = String(pInfo.max_paths);
      }
      pathsSlider.dispatchEvent(new Event("input"));
    }

    if (typeof window.onFinoraAuthReady === "function") {
      window.onFinoraAuthReady(user);
    }
  }

  function openAuthModal(mode, preselectPlan) {
    modalMode = mode || "login";
    const modal = document.getElementById("auth-modal");
    const nameGroup = document.getElementById("auth-name-group");
    const planGroup = document.getElementById("auth-plan-group");
    const title = document.getElementById("auth-modal-title");
    const submitBtn = document.getElementById("auth-submit-btn");
    const switchBtn = document.getElementById("auth-mode-switch");
    const errBox = document.getElementById("auth-error");

    errBox.classList.add("hidden");
    if (modalMode === "register") {
      nameGroup.classList.remove("hidden");
      planGroup.classList.remove("hidden");
      title.textContent = "Create Finora Account";
      submitBtn.textContent = "Create Account & Launch";
      if (preselectPlan) document.getElementById("auth-plan").value = preselectPlan;
      switchBtn.textContent = "Already have an account? Sign In";
    } else {
      nameGroup.classList.add("hidden");
      planGroup.classList.add("hidden");
      title.textContent = "Sign In to Finora";
      submitBtn.textContent = "Sign In";
      switchBtn.textContent = "New to Finora? Create Account";
    }
    modal.classList.remove("hidden");
  }

  function closeAuthModal() {
    document.getElementById("auth-modal").classList.add("hidden");
  }

  function openPlanModal() {
    const modal = document.getElementById("plan-modal");
    const container = document.getElementById("plan-modal-cards");
    const curId = currentUser ? currentUser.plan : "starter";
    container.innerHTML = allPlans
      .map((p) => {
        const isCurrent = p.id === curId;
        const quotaLabel = p.monthly_paths_quota >= 1_000_000_000
          ? `${(p.monthly_paths_quota / 1_000_000_000).toFixed(0)}B`
          : `${(p.monthly_paths_quota / 1_000_000).toFixed(0)}M`;
        return `
          <div class="glass-card plan-card tier-${p.id}" style="padding:18px;">
            <div class="plan-head">
              <span class="card-badge">${p.badge}</span>
              <strong class="plan-title">${p.name}</strong>
            </div>
            <div class="plan-price">$${p.price_usd}<span>/mo</span></div>
            <ul class="plan-features" style="font-size:0.8rem;">
              <li class="ok">Up to ${p.max_workers} MPI rank(s)</li>
              <li class="ok">${(p.max_paths / 1_000_000).toFixed(0)}M paths/run · ${p.max_options} options</li>
              <li class="ok">${quotaLabel} monthly path quota</li>
              <li class="${p.max_workers >= 6 ? "ok" : "locked"}">6-Node Cut-Off & Bug Lab</li>
              <li class="${p.ray_enabled ? "ok" : "locked"}">Ray Engine & Correctness Suite</li>
            </ul>
            <button class="${isCurrent ? "secondary-btn" : "primary-btn"}" style="padding:8px 12px;font-size:0.82rem;width:100%;"
              ${isCurrent ? "disabled" : ""} onclick="window.FinoraAuth.switchPlan('${p.id}')">
              ${isCurrent ? "Current Active Plan" : `Switch to ${p.name}`}
            </button>
          </div>
        `;
      })
      .join("");
    modal.classList.remove("hidden");
  }

  async function switchPlan(planId) {
    try {
      const res = await apiJson("/api/auth/plan", {
        method: "POST",
        body: JSON.stringify({ plan: planId }),
      });
      document.getElementById("plan-modal").classList.add("hidden");
      updateWorkspaceUserUI(res.user);
      window.NetworkFX.triggerBurst("option", 2200);
    } catch (err) {
      alert(err.message);
    }
  }

  async function loginDemo() {
    try {
      const res = await apiJson("/api/auth/demo", { method: "POST", body: "{}" });
      closeAuthModal();
      updateWorkspaceUserUI(res.user);
      window.NetworkFX.triggerBurst("mpi", 2400);
    } catch (err) {
      openAuthModal("login");
      const errBox = document.getElementById("auth-error");
      errBox.textContent = err.message;
      errBox.classList.remove("hidden");
    }
  }

  async function logout() {
    await apiJson("/api/auth/logout", { method: "POST", body: "{}" });
    updateWorkspaceUserUI(null);
  }

  async function bootstrap() {
    const path = window.location.pathname;
    try {
      const me = await apiJson("/api/auth/me");
      allPlans = me.plans || [];
      updateWorkspaceUserUI(me.authenticated ? me.user : null);
      if (!me.authenticated && (path === "/login" || path === "/auth" || path === "/register")) {
        openAuthModal(path === "/register" ? "register" : "login");
      }
    } catch {
      updateWorkspaceUserUI(null);
      if (path === "/login" || path === "/auth" || path === "/register") {
        openAuthModal(path === "/register" ? "register" : "login");
      }
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.getElementById("auth-close-btn").addEventListener("click", closeAuthModal);
    document.getElementById("plan-close-btn").addEventListener("click", () => {
      document.getElementById("plan-modal").classList.add("hidden");
    });

    // Close modals on Escape key or backdrop click
    document.getElementById("auth-modal").addEventListener("click", (e) => {
      if (e.target === e.currentTarget) closeAuthModal();
    });
    document.getElementById("plan-modal").addEventListener("click", (e) => {
      if (e.target === e.currentTarget) e.currentTarget.classList.add("hidden");
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        closeAuthModal();
        document.getElementById("plan-modal").classList.add("hidden");
      }
    });

    document.getElementById("auth-mode-switch").addEventListener("click", () => {
      openAuthModal(modalMode === "login" ? "register" : "login");
    });

    document.getElementById("auth-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const errBox = document.getElementById("auth-error");
      errBox.classList.add("hidden");
      const email = document.getElementById("auth-email").value;
      const password = document.getElementById("auth-password").value;
      const name = document.getElementById("auth-name").value;
      try {
        const endpoint = modalMode === "register" ? "/api/auth/register" : "/api/auth/login";
        const body = modalMode === "register" ? { name, email, password } : { email, password };
        let res = await apiJson(endpoint, { method: "POST", body: JSON.stringify(body) });
        if (modalMode === "register") {
          const wantedPlan = document.getElementById("auth-plan").value;
          if (wantedPlan && wantedPlan !== res.user.plan) {
            res = await apiJson("/api/auth/plan", { method: "POST", body: JSON.stringify({ plan: wantedPlan }) });
          }
        }
        closeAuthModal();
        updateWorkspaceUserUI(res.user);
      } catch (err) {
        errBox.textContent = err.message;
        errBox.classList.remove("hidden");
      }
    });

    document.querySelectorAll("[data-demo-login]").forEach((btn) => {
      btn.addEventListener("click", loginDemo);
    });
    document.querySelectorAll("[data-open-auth]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const targetPlan = btn.getAttribute("data-plan");
        if (targetPlan === "pro" || targetPlan === "enterprise") {
          // Demo Sandbox directly logs in and switches to Pro/Enterprise when clicking Try in Demo
          await loginDemo();
          await switchPlan(targetPlan);
          return;
        }
        openAuthModal(btn.getAttribute("data-open-auth"), targetPlan);
      });
    });
    document.getElementById("user-plan-btn").addEventListener("click", openPlanModal);
    document.getElementById("logout-btn").addEventListener("click", logout);

    bootstrap();
  });

  window.FinoraAuth = {
    getUser: () => currentUser,
    updateUser: updateWorkspaceUserUI,
    openAuthModal,
    openPlanModal,
    switchPlan,
    loginDemo,
  };
})();
