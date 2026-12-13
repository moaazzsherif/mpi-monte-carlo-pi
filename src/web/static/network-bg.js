/**
 * Living 60fps Distributed Cluster Network Mesh Backdrop
 * Renders an interconnected mesh of nodes with glowing edges, cursor parallax,
 * and reactive burst packets when the 6-node MPI/Ray cluster executes workloads.
 */
(function () {
  const canvas = document.getElementById("bg-network");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");

  let w = 0;
  let h = 0;
  let dpr = Math.min(window.devicePixelRatio || 1, 2);

  const mouse = { x: 0.5, y: 0.5, tx: 0.5, ty: 0.5 };
  window.addEventListener("mousemove", (e) => {
    mouse.tx = e.clientX / Math.max(1, w);
    mouse.ty = e.clientY / Math.max(1, h);
  });

  // Ambient mesh particles
  const NODES = 42;
  const nodes = [];
  const packets = [];

  // Six anchor cluster hubs (node0..node5) gently anchored across the backdrop
  const anchors = [
    { name: "node0", rx: 0.22, ry: 0.28, hub: true },
    { name: "node1", rx: 0.52, ry: 0.20, hub: false },
    { name: "node2", rx: 0.80, ry: 0.30, hub: false },
    { name: "node3", rx: 0.25, ry: 0.72, hub: false },
    { name: "node4", rx: 0.54, ry: 0.78, hub: false },
    { name: "node5", rx: 0.82, ry: 0.68, hub: false },
  ];

  let burstUntil = 0;
  let burstColor = "#14b8a6";

  function resize() {
    w = window.innerWidth;
    h = window.innerHeight;
    dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.floor(w * dpr);
    canvas.height = Math.floor(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function initNodes() {
    nodes.length = 0;
    for (let i = 0; i < NODES; i++) {
      nodes.push({
        x: Math.random() * w,
        y: Math.random() * h,
        vx: (Math.random() - 0.5) * 0.36,
        vy: (Math.random() - 0.5) * 0.36,
        r: 1.4 + Math.random() * 2.0,
        phase: Math.random() * Math.PI * 2,
      });
    }
  }

  function spawnPacket(x1, y1, x2, y2, color, speed) {
    packets.push({
      x1, y1, x2, y2,
      t: 0,
      speed: speed || (0.012 + Math.random() * 0.014),
      color: color || "#2dd4bf",
    });
    if (packets.length > 75) packets.shift();
  }

  function triggerBurst(mode, durationMs) {
    const now = performance.now();
    burstUntil = now + (durationMs || 2600);
    if (mode === "ray") burstColor = "#a78bfa";
    else if (mode === "bug") burstColor = "#fb7185";
    else if (mode === "option") burstColor = "#38bdf8";
    else burstColor = "#2dd4bf";

    // Immediate packet wave between node0 and worker anchors
    const px = (mouse.x - 0.5) * 28;
    const py = (mouse.y - 0.5) * 20;
    const hub = anchors[0];
    const hx = hub.rx * w + px;
    const hy = hub.ry * h + py;
    for (let i = 1; i < anchors.length; i++) {
      const a = anchors[i];
      const ax = a.rx * w + px;
      const ay = a.ry * h + py;
      spawnPacket(hx, hy, ax, ay, "#38bdf8", 0.025);
      setTimeout(() => spawnPacket(ax, ay, hx, hy, burstColor, 0.028), 320 + i * 70);
    }
  }

  window.NetworkFX = { triggerBurst };

  function frame(now) {
    mouse.x += (mouse.tx - mouse.x) * 0.05;
    mouse.y += (mouse.ty - mouse.y) * 0.05;
    const px = (mouse.x - 0.5) * 28;
    const py = (mouse.y - 0.5) * 20;

    ctx.clearRect(0, 0, w, h);

    const activeBurst = now < burstUntil;
    const maxDist = Math.min(210, Math.max(135, w * 0.14));

    // Update & draw ambient mesh links
    for (let i = 0; i < nodes.length; i++) {
      const n = nodes[i];
      n.x += n.vx * (activeBurst ? 1.8 : 1.0);
      n.y += n.vy * (activeBurst ? 1.8 : 1.0);
      if (n.x < 0 || n.x > w) n.vx *= -1;
      if (n.y < 0 || n.y > h) n.vy *= -1;
      n.x = Math.max(0, Math.min(w, n.x));
      n.y = Math.max(0, Math.min(h, n.y));
      n.phase += 0.025;
    }

    for (let i = 0; i < nodes.length; i++) {
      const a = nodes[i];
      for (let j = i + 1; j < nodes.length; j++) {
        const b = nodes[j];
        const dx = a.x - b.x;
        const dy = a.y - b.y;
        const dist = Math.hypot(dx, dy);
        if (dist < maxDist) {
          const alpha = (1 - dist / maxDist) * (activeBurst ? 0.28 : 0.14);
          ctx.strokeStyle = activeBurst
            ? `rgba(45, 212, 191, ${alpha.toFixed(3)})`
            : `rgba(56, 189, 248, ${alpha.toFixed(3)})`;
          ctx.lineWidth = activeBurst ? 1.2 : 0.85;
          ctx.beginPath();
          ctx.moveTo(a.x, a.y);
          ctx.lineTo(b.x, b.y);
          ctx.stroke();
        }
      }
    }

    // Draw ambient nodes
    for (let i = 0; i < nodes.length; i++) {
      const n = nodes[i];
      const glow = 0.35 + 0.25 * Math.sin(n.phase);
      ctx.fillStyle = `rgba(103, 232, 249, ${glow.toFixed(3)})`;
      ctx.beginPath();
      ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
      ctx.fill();
    }

    // Draw 6-node cluster anchor backbone (with subtle parallax)
    const hub = anchors[0];
    const hx = hub.rx * w + px;
    const hy = hub.ry * h + py;

    for (let i = 1; i < anchors.length; i++) {
      const a = anchors[i];
      const ax = a.rx * w + px;
      const ay = a.ry * h + py;

      ctx.strokeStyle = activeBurst
        ? "rgba(45, 212, 191, 0.30)"
        : "rgba(20, 184, 166, 0.13)";
      ctx.lineWidth = activeBurst ? 1.6 : 1.0;
      ctx.beginPath();
      ctx.moveTo(hx, hy);
      ctx.lineTo(ax, ay);
      ctx.stroke();

      // Occasional ambient heartbeat packet
      if (Math.random() < (activeBurst ? 0.08 : 0.008)) {
        const toHub = Math.random() > 0.35;
        spawnPacket(
          toHub ? ax : hx,
          toHub ? ay : hy,
          toHub ? hx : ax,
          toHub ? hy : ay,
          activeBurst ? burstColor : "#14b8a6",
          activeBurst ? 0.022 : 0.011
        );
      }
    }

    // Cross-connect adjacent worker anchors subtly
    for (let i = 1; i < anchors.length - 1; i++) {
      const a = anchors[i];
      const b = anchors[i + 1];
      ctx.strokeStyle = "rgba(139, 92, 246, 0.10)";
      ctx.lineWidth = 0.8;
      ctx.beginPath();
      ctx.moveTo(a.rx * w + px, a.ry * h + py);
      ctx.lineTo(b.rx * w + px, b.ry * h + py);
      ctx.stroke();
    }

    // Draw anchor halos
    for (let i = 0; i < anchors.length; i++) {
      const a = anchors[i];
      const ax = a.rx * w + px;
      const ay = a.ry * h + py;
      const pulse = 1 + 0.18 * Math.sin(now * 0.003 + i);
      const rad = (a.hub ? 26 : 18) * pulse;
      const grad = ctx.createRadialGradient(ax, ay, 2, ax, ay, rad);
      grad.addColorStop(0, a.hub ? "rgba(45, 212, 191, 0.38)" : "rgba(56, 189, 248, 0.25)");
      grad.addColorStop(1, "rgba(0, 0, 0, 0)");
      ctx.fillStyle = grad;
      ctx.beginPath();
      ctx.arc(ax, ay, rad, 0, Math.PI * 2);
      ctx.fill();
    }

    // Update & draw glowing data packets
    for (let i = packets.length - 1; i >= 0; i--) {
      const p = packets[i];
      p.t += p.speed;
      if (p.t >= 1) {
        packets.splice(i, 1);
        continue;
      }
      const cx = p.x1 + (p.x2 - p.x1) * p.t;
      const cy = p.y1 + (p.y2 - p.y1) * p.t;

      ctx.fillStyle = p.color;
      ctx.shadowBlur = 12;
      ctx.shadowColor = p.color;
      ctx.beginPath();
      ctx.arc(cx, cy, 3.0, 0, Math.PI * 2);
      ctx.fill();
      ctx.shadowBlur = 0;
    }

    requestAnimationFrame(frame);
  }

  resize();
  initNodes();
  window.addEventListener("resize", () => {
    resize();
    initNodes();
  });
  requestAnimationFrame(frame);
})();
