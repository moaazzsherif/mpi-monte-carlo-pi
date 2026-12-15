/**
 * Live 6-Node Cluster Topology SVG Visualizer (node0..node5, 12 MPI slots)
 */
(function () {
  const NODE_POS = [
    { name: "node0", x: 95,  y: 78,  color: "#14b8a6", role: "Head / Master" },
    { name: "node1", x: 255, y: 78,  color: "#06b6d4", role: "Worker" },
    { name: "node2", x: 415, y: 78,  color: "#8b5cf6", role: "Worker" },
    { name: "node3", x: 95,  y: 218, color: "#10b981", role: "Worker" },
    { name: "node4", x: 255, y: 218, color: "#3b82f6", role: "Worker" },
    { name: "node5", x: 415, y: 218, color: "#a855f7", role: "Worker" },
  ];

  let clusterData = null;
  let activeRankMap = [];
  let isFlowing = false;
  let flowTimer = null;

  function groupRanksByHost(rankMap) {
    const map = {};
    for (const item of rankMap || []) {
      if (!map[item.host]) map[item.host] = [];
      map[item.host].push(item.rank);
    }
    return map;
  }

  function render() {
    const svg = document.getElementById("topo-svg");
    const grid = document.getElementById("node-pills");
    if (!svg || !grid) return;

    const nodesState = {};
    if (clusterData && Array.isArray(clusterData.nodes)) {
      for (const n of clusterData.nodes) nodesState[n.name] = n;
    }

    const ranksByHost = groupRanksByHost(activeRankMap);
    const hub = NODE_POS[0];

    let linksSvg = "";
    for (let i = 1; i < NODE_POS.length; i++) {
      const n = NODE_POS[i];
      const hostActive = (ranksByHost[n.name] || []).length > 0;
      const stroke = hostActive ? "#2dd4bf" : "rgba(100, 116, 139, 0.35)";
      const width = hostActive ? 2.5 : 1.3;
      const cls = isFlowing && hostActive ? "flow-active" : "";
      // Curved quadratic path from worker back to node0
      const mx = (n.x + hub.x) / 2;
      const my = (n.y + hub.y) / 2 + (i >= 3 ? 28 : -34);
      linksSvg += `<path d="M ${n.x} ${n.y} Q ${mx} ${my} ${hub.x} ${hub.y}" fill="none" stroke="${stroke}" stroke-width="${width}" class="${cls}" />`;
    }

    let nodesSvg = "";
    for (let i = 0; i < NODE_POS.length; i++) {
      const pos = NODE_POS[i];
      const info = nodesState[pos.name] || { online: true, slots: 2 };
      const ranks = ranksByHost[pos.name] || [];
      const active = ranks.length > 0;
      const online = info.online;
      const statusColor = online === false ? "#f43f5e" : online === true ? "#10b981" : "#38bdf8";

      const fill = active ? "rgba(15, 38, 56, 0.96)" : "rgba(10, 18, 36, 0.9)";
      const stroke = online === false ? "#f43f5e" : active ? pos.color : "rgba(148, 163, 184, 0.35)";
      const glowAttr = active ? `filter="url(#nodeGlow)"` : "";
      const rankLabel = ranks.length ? `Ranks: ${ranks.join(", ")}` : `slots=${info.slots || 2}`;

      nodesSvg += `
        <g transform="translate(${pos.x - 66}, ${pos.y - 38})" ${glowAttr}>
          <rect width="132" height="76" rx="12" fill="${fill}" stroke="${stroke}" stroke-width="${active ? 2.2 : 1.3}" />
          <circle cx="116" cy="15" r="4.5" fill="${statusColor}" class="${online !== false ? "node-glow-pulse" : ""}" />
          <text x="14" y="21" fill="#f8fafc" font-size="13" font-weight="700" font-family="ui-monospace, monospace">${pos.name}</text>
          <text x="14" y="39" fill="#94a3b8" font-size="10.5" font-family="system-ui, sans-serif">${i === 0 ? "Head / Rank 0" : "Worker Node"}</text>
          <text x="14" y="59" fill="${active ? "#5eead4" : "#64748b"}" font-size="10.5" font-weight="600" font-family="ui-monospace, monospace">${rankLabel}</text>
        </g>
      `;
    }

    svg.innerHTML = `
      <defs>
        <filter id="nodeGlow" x="-25%" y="-25%" width="150%" height="150%">
          <feDropShadow dx="0" dy="0" stdDeviation="4" flood-color="#14b8a6" flood-opacity="0.55" />
        </filter>
      </defs>
      <rect x="6" y="6" width="498" height="284" rx="14" fill="rgba(4, 10, 22, 0.55)" stroke="rgba(56, 189, 248, 0.22)" stroke-dasharray="6 5" />
      <text x="255" y="24" text-anchor="middle" fill="#67e8f9" font-size="10.5" font-weight="600" font-family="ui-monospace, monospace">
        clusternet (Docker Bridge) · MPI.Reduce(op=MPI.SUM, root=0)
      </text>
      ${linksSvg}
      ${nodesSvg}
    `;

    // Mini status pills
    grid.innerHTML = NODE_POS.map((pos, idx) => {
      const info = nodesState[pos.name] || { online: true, slots: 2 };
      const ranks = ranksByHost[pos.name] || [];
      const active = ranks.length > 0;
      const online = info.online;
      const pillLabel = online === false ? "DOWN" : online === true ? "UP" : "READY";
      const pillColor = online === false ? "#fda4af" : online === true ? "#6ee7b7" : "#67e8f9";
      return `
        <div class="node-pill ${active ? "active-rank" : ""}">
          <div class="node-pill-top">
            <span>${pos.name}</span>
            <span style="color:${pillColor}">${pillLabel}</span>
          </div>
          <div class="node-pill-sub">${ranks.length ? `R[${ranks.join(",")}]` : `${info.slots || 2} slots · ${idx === 0 ? "Head" : "Worker"}`}</div>
        </div>
      `;
    }).join("");
  }

  function setStatus(data) {
    clusterData = data;
    render();
  }

  function animateRun(rankMap, durationMs) {
    activeRankMap = rankMap || [];
    isFlowing = true;
    render();
    if (flowTimer) clearTimeout(flowTimer);
    flowTimer = setTimeout(() => {
      isFlowing = false;
      render();
    }, durationMs || 2800);
  }

  window.ClusterTopology = { setStatus, animateRun, render };
})();
