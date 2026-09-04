/* ============================================================
   TMA/ASW Intelligence Dashboard — script.js
   ============================================================ */

'use strict';

/* ─── Utility ─────────────────────────────────────────── */
const qs  = (sel, ctx = document) => ctx.querySelector(sel);
const qsa = (sel, ctx = document) => [...ctx.querySelectorAll(sel)];
const lerp = (a, b, t) => a + (b - a) * t;
const clamp = (v, lo, hi) => Math.min(Math.max(v, lo), hi);
const TAU = Math.PI * 2;

/* ─── 1. Background sonar sweep canvas ───────────────── */
(function initSonarBG() {
  const canvas = qs('#sonar-bg');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  let w, h, cx, cy, angle = 0;
  const particles = [];

  function resize() {
    w = canvas.width  = window.innerWidth;
    h = canvas.height = window.innerHeight;
    cx = w / 2; cy = h / 2;
  }
  resize();
  window.addEventListener('resize', resize);

  function addParticle(a) {
    const dist = Math.random() * Math.min(w, h) * 0.45;
    particles.push({
      x: cx + Math.cos(a) * dist,
      y: cy + Math.sin(a) * dist,
      alpha: 1,
      size: Math.random() * 2.5 + 0.5,
      speed: Math.random() * 0.008 + 0.002,
    });
  }

  function draw() {
    ctx.clearRect(0, 0, w, h);

    // Concentric rings
    const R = Math.min(w, h) * 0.48;
    for (let i = 1; i <= 4; i++) {
      ctx.beginPath();
      ctx.arc(cx, cy, R * i / 4, 0, TAU);
      ctx.strokeStyle = `rgba(0,229,255,${0.15 - i * 0.025})`;
      ctx.lineWidth = 1;
      ctx.stroke();
    }

    // Sweep gradient
    const sweep = ctx.createConicalGradient
      ? null  // fallback below
      : null;

    // Manual sweep arc
    const sweepLen = Math.PI * 0.4;
    for (let i = 0; i < 24; i++) {
      const a = angle - (i / 24) * sweepLen;
      const alpha = (1 - i / 24) * 0.18;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.arc(cx, cy, R, a, a + 0.05);
      ctx.closePath();
      ctx.fillStyle = `rgba(0,229,255,${alpha})`;
      ctx.fill();
    }

    // Sweep line
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(cx + Math.cos(angle) * R, cy + Math.sin(angle) * R);
    ctx.strokeStyle = 'rgba(0,229,255,0.7)';
    ctx.lineWidth = 1.5;
    ctx.stroke();

    // Center dot
    ctx.beginPath();
    ctx.arc(cx, cy, 4, 0, TAU);
    ctx.fillStyle = 'rgba(0,229,255,0.9)';
    ctx.fill();

    // Particles
    if (Math.random() < 0.3) addParticle(angle);
    for (let i = particles.length - 1; i >= 0; i--) {
      const p = particles[i];
      p.alpha -= p.speed;
      if (p.alpha <= 0) { particles.splice(i, 1); continue; }
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.size, 0, TAU);
      ctx.fillStyle = `rgba(0,229,255,${p.alpha * 0.8})`;
      ctx.fill();
    }

    angle += 0.006;
    requestAnimationFrame(draw);
  }
  draw();
})();

/* ─── 2. Bearing simulation canvas (hero) ────────────── */
(function initBearingCanvas() {
  const canvas = qs('#bearing-canvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const SIZE = 480;
  canvas.width = SIZE; canvas.height = SIZE;
  const cx = SIZE / 2, cy = SIZE / 2;

  // Simulated targets
  const targets = [
    { angle: 0.8, dist: 0.55, speed: 0.0018, color: '#00e5ff', label: 'CONTACT α', trail: [] },
    { angle: 2.3, dist: 0.38, speed: -0.0012, color: '#9b4dff', label: 'CONTACT β', trail: [] },
    { angle: 4.1, dist: 0.62, speed: 0.0008, color: '#00e676', label: 'CONTACT γ', trail: [] },
  ];

  // Bearing lines state
  const bearingLines = [];
  let sweepAngle = 0;
  let frameCount = 0;

  function drawRings() {
    const R = SIZE / 2 - 10;
    for (let i = 1; i <= 5; i++) {
      const r = R * i / 5;
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, TAU);
      ctx.strokeStyle = `rgba(0,229,255,${0.08 + 0.02 * i})`;
      ctx.lineWidth = 1;
      ctx.stroke();

      // Range labels
      ctx.fillStyle = 'rgba(0,229,255,0.3)';
      ctx.font = '10px JetBrains Mono, monospace';
      ctx.fillText(`${i * 2}km`, cx + r + 3, cy + 3);
    }

    // Cross hairs
    ctx.strokeStyle = 'rgba(0,229,255,0.08)';
    ctx.lineWidth = 1;
    for (let a = 0; a < 360; a += 30) {
      const rad = (a * Math.PI) / 180;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(cx + Math.cos(rad) * (R), cy + Math.sin(rad) * R);
      ctx.stroke();
    }

    // Compass labels
    const labels = ['N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW'];
    labels.forEach((lbl, i) => {
      const rad = ((i * 45 - 90) * Math.PI) / 180;
      const r2 = R + 10;
      ctx.fillStyle = 'rgba(0,229,255,0.5)';
      ctx.font = 'bold 10px Inter, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(lbl, cx + Math.cos(rad) * r2, cy + Math.sin(rad) * r2);
    });
    ctx.textAlign = 'left';
    ctx.textBaseline = 'alphabetic';
  }

  function drawSweep() {
    const R = SIZE / 2 - 10;
    for (let i = 0; i < 30; i++) {
      const a = sweepAngle - (i / 30) * 1.2;
      const alpha = (1 - i / 30) * 0.25;
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.arc(cx, cy, R, a, a + 0.06);
      ctx.closePath();
      ctx.fillStyle = `rgba(0,229,255,${alpha})`;
      ctx.fill();
    }
    ctx.beginPath();
    ctx.moveTo(cx, cy);
    ctx.lineTo(cx + Math.cos(sweepAngle) * R, cy + Math.sin(sweepAngle) * R);
    ctx.strokeStyle = 'rgba(0,229,255,0.9)';
    ctx.lineWidth = 1.5;
    ctx.stroke();
  }

  function drawTargets() {
    const R = SIZE / 2 - 20;
    targets.forEach(t => {
      t.angle += t.speed;
      const tx = cx + Math.cos(t.angle) * t.dist * R;
      const ty = cy + Math.sin(t.angle) * t.dist * R;

      // Trail
      t.trail.push({ x: tx, y: ty });
      if (t.trail.length > 60) t.trail.shift();
      for (let i = 1; i < t.trail.length; i++) {
        const alpha = (i / t.trail.length) * 0.4;
        ctx.beginPath();
        ctx.moveTo(t.trail[i - 1].x, t.trail[i - 1].y);
        ctx.lineTo(t.trail[i].x, t.trail[i].y);
        ctx.strokeStyle = t.color.replace(')', `,${alpha})`).replace('rgb', 'rgba');
        ctx.lineWidth = 1.5;
        ctx.stroke();
      }

      // Bearing line from center
      if (frameCount % 40 < 5 || bearingLines.find(b => b.target === t)) {
        ctx.beginPath();
        ctx.moveTo(cx, cy);
        ctx.lineTo(tx, ty);
        ctx.strokeStyle = `${t.color}44`;
        ctx.lineWidth = 0.8;
        ctx.setLineDash([4, 4]);
        ctx.stroke();
        ctx.setLineDash([]);
      }

      // Target blip
      const sweep_diff = Math.abs(((sweepAngle - t.angle) % TAU + TAU) % TAU);
      const blipAlpha = sweep_diff < 0.5 ? 1 : 0.6;
      ctx.beginPath();
      ctx.arc(tx, ty, 5, 0, TAU);
      ctx.fillStyle = `${t.color}${Math.round(blipAlpha * 255).toString(16).padStart(2,'0')}`;
      ctx.fill();

      // Glow
      ctx.beginPath();
      ctx.arc(tx, ty, 10, 0, TAU);
      const grd = ctx.createRadialGradient(tx, ty, 2, tx, ty, 10);
      grd.addColorStop(0, `${t.color}50`);
      grd.addColorStop(1, `${t.color}00`);
      ctx.fillStyle = grd;
      ctx.fill();

      // Label
      ctx.fillStyle = t.color;
      ctx.font = '9px JetBrains Mono, monospace';
      ctx.fillText(t.label, tx + 8, ty - 4);
    });
  }

  function drawOwnship() {
    // Own ship at center
    ctx.beginPath();
    ctx.arc(cx, cy, 6, 0, TAU);
    ctx.fillStyle = '#ffffff';
    ctx.fill();
    ctx.beginPath();
    ctx.arc(cx, cy, 12, 0, TAU);
    ctx.strokeStyle = 'rgba(255,255,255,0.3)';
    ctx.lineWidth = 1;
    ctx.stroke();
    ctx.fillStyle = 'rgba(255,255,255,0.5)';
    ctx.font = 'bold 9px Inter, sans-serif';
    ctx.fillText('OWN', cx + 8, cy + 3);
  }

  function drawHUD() {
    // Corner HUD
    ctx.fillStyle = 'rgba(0,229,255,0.6)';
    ctx.font = '9px JetBrains Mono, monospace';
    const time = new Date().toLocaleTimeString('en-US', { hour12: false });
    ctx.fillText(`TIME: ${time}`, 12, 20);
    ctx.fillText(`CONTACTS: ${targets.length}`, 12, 34);
    ctx.fillText(`MODE: TMA`, 12, 48);
    ctx.fillText(`STATUS: TRACKING`, 12, 62);
  }

  function frame() {
    ctx.clearRect(0, 0, SIZE, SIZE);

    // BG
    const bg = ctx.createRadialGradient(cx, cy, 0, cx, cy, SIZE / 2);
    bg.addColorStop(0, 'rgba(0,20,35,0.95)');
    bg.addColorStop(1, 'rgba(0,8,16,0.98)');
    ctx.fillStyle = bg;
    ctx.beginPath();
    ctx.arc(cx, cy, SIZE / 2, 0, TAU);
    ctx.fill();

    drawRings();
    drawSweep();
    drawTargets();
    drawOwnship();
    drawHUD();

    sweepAngle += 0.012;
    frameCount++;
    requestAnimationFrame(frame);
  }
  frame();
})();

/* ─── 3. Counter animation ────────────────────────────── */
function animateCounter(el, target, duration = 1800) {
  const start = performance.now();
  function step(now) {
    const t = clamp((now - start) / duration, 0, 1);
    const eased = 1 - Math.pow(1 - t, 3);
    el.textContent = Math.round(lerp(0, target, eased));
    if (t < 1) requestAnimationFrame(step);
  }
  requestAnimationFrame(step);
}

/* ─── 4. Intersection Observer — reveals & counters ───── */
const revealObserver = new IntersectionObserver((entries) => {
  entries.forEach(entry => {
    if (!entry.isIntersecting) return;
    const el = entry.target;
    el.classList.add('visible');

    // Counters in hero stats
    const numEl = el.querySelector('.stat-number');
    if (numEl) {
      const target = parseInt(numEl.dataset.target, 10);
      animateCounter(numEl, target);
    }

    // Bar fills
    qsa('.bar-fill', el).forEach(bar => {
      const w = getComputedStyle(bar).getPropertyValue('--w').trim();
      bar.style.width = w;
    });

    // Overall bars in table rows
    qsa('.ob-fill', el).forEach(bar => {
      const pct = getComputedStyle(bar).getPropertyValue('--pct').trim();
      bar.style.width = pct;
    });

    revealObserver.unobserve(el);
  });
}, { threshold: 0.15 });

// Observe reveal elements
qsa('.stat-card, .method-card, .timeline-node, .adv-card, .roadmap-phase, .arch-node').forEach(el => {
  el.classList.add('reveal');
  revealObserver.observe(el);
});

// Table rows for bar animations
qsa('.comparison-table tbody tr').forEach(tr => revealObserver.observe(tr));

/* ─── 5. Timeline node stagger ────────────────────────── */
const tlObserver = new IntersectionObserver((entries) => {
  entries.forEach(entry => {
    if (!entry.isIntersecting) return;
    const nodes = qsa('.timeline-node');
    nodes.forEach((node, i) => {
      setTimeout(() => node.classList.add('visible'), i * 200);
    });
    tlObserver.disconnect();
  });
}, { threshold: 0.1 });
const tlSection = qs('#ai-ml');
if (tlSection) tlObserver.observe(tlSection);

/* ─── 6. Nav active state on scroll ──────────────────── */
(function initNavHighlight() {
  const sections = ['overview','traditional','ai-ml','comparison','pinns'];
  const navLinks = {
    'overview':    qs('#nav-overview'),
    'traditional': qs('#nav-traditional'),
    'ai-ml':       qs('#nav-ai'),
    'comparison':  qs('#nav-comparison'),
    'pinns':       qs('#nav-pinns'),
  };

  const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        const id = entry.target.id;
        qsa('.nav-link').forEach(l => l.classList.remove('active'));
        if (navLinks[id]) navLinks[id].classList.add('active');
      }
    });
  }, { threshold: 0.35 });

  sections.forEach(id => {
    const el = qs(`#${id}`);
    if (el) observer.observe(el);
  });
})();

/* ─── 7. Radar Chart (Canvas) ─────────────────────────── */
(function initRadarChart() {
  const canvas = qs('#radar-chart');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');
  const SIZE = 400;
  canvas.width = SIZE; canvas.height = SIZE;
  const cx = SIZE / 2, cy = SIZE / 2;
  const R = 150;

  const axes = ['Speed', 'Accuracy', 'Maneuver', 'Autonomy', 'Physics', 'Adaptability'];
  const N = axes.length;

  const datasets = [
    {
      label: 'EKF',
      color: '#00e5ff',
      data: [9, 6, 3, 2, 5, 4],
    },
    {
      label: 'Particle Filter',
      color: '#6c63ff',
      data: [2, 8, 8, 3, 6, 5],
    },
    {
      label: 'AI/ML (DRL)',
      color: '#00e676',
      data: [8, 8, 8, 9, 3, 9],
    },
    {
      label: 'PINNs (B-PIC)',
      color: '#9b4dff',
      data: [8, 9, 9, 8, 9, 10],
    },
  ];

  let animProgress = 0;
  let animStart = null;

  function getPoint(axisIdx, value, norm = 10) {
    const angle = (axisIdx / N) * TAU - Math.PI / 2;
    const r = (value / norm) * R;
    return {
      x: cx + Math.cos(angle) * r,
      y: cy + Math.sin(angle) * r,
    };
  }

  function drawGrid() {
    // Web lines
    for (let level = 1; level <= 5; level++) {
      ctx.beginPath();
      for (let i = 0; i < N; i++) {
        const pt = getPoint(i, (level / 5) * 10);
        i === 0 ? ctx.moveTo(pt.x, pt.y) : ctx.lineTo(pt.x, pt.y);
      }
      ctx.closePath();
      ctx.strokeStyle = `rgba(0,229,255,${0.06 + level * 0.02})`;
      ctx.lineWidth = 1;
      ctx.stroke();
    }

    // Spokes
    for (let i = 0; i < N; i++) {
      const pt = getPoint(i, 10);
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(pt.x, pt.y);
      ctx.strokeStyle = 'rgba(0,229,255,0.12)';
      ctx.lineWidth = 1;
      ctx.stroke();
    }

    // Axis labels
    for (let i = 0; i < N; i++) {
      const pt = getPoint(i, 11.5);
      ctx.fillStyle = 'rgba(122,155,181,0.9)';
      ctx.font = 'bold 11px Inter, sans-serif';
      ctx.textAlign = 'center';
      ctx.textBaseline = 'middle';
      ctx.fillText(axes[i], pt.x, pt.y);
    }
    ctx.textAlign = 'left';
    ctx.textBaseline = 'alphabetic';
  }

  function drawDataset(ds, progress) {
    ctx.beginPath();
    for (let i = 0; i < N; i++) {
      const val = ds.data[i] * progress;
      const pt = getPoint(i, val);
      i === 0 ? ctx.moveTo(pt.x, pt.y) : ctx.lineTo(pt.x, pt.y);
    }
    ctx.closePath();

    // Fill
    ctx.fillStyle = ds.color + '22';
    ctx.fill();

    // Stroke
    ctx.strokeStyle = ds.color + 'cc';
    ctx.lineWidth = 2;
    ctx.stroke();

    // Points
    for (let i = 0; i < N; i++) {
      const val = ds.data[i] * progress;
      const pt = getPoint(i, val);
      ctx.beginPath();
      ctx.arc(pt.x, pt.y, 4, 0, TAU);
      ctx.fillStyle = ds.color;
      ctx.fill();
    }
  }

  function draw(ts) {
    if (!animStart) animStart = ts;
    const elapsed = ts - animStart;
    animProgress = clamp(elapsed / 1200, 0, 1);
    const eased = 1 - Math.pow(1 - animProgress, 3);

    ctx.clearRect(0, 0, SIZE, SIZE);

    // BG
    ctx.fillStyle = 'rgba(8,15,28,0.8)';
    ctx.fillRect(0, 0, SIZE, SIZE);

    drawGrid();
    datasets.forEach(ds => drawDataset(ds, eased));

    if (animProgress < 1) requestAnimationFrame(draw);
  }

  // Start when visible
  const radarObserver = new IntersectionObserver((entries) => {
    entries.forEach(e => {
      if (e.isIntersecting) {
        animStart = null;
        requestAnimationFrame(draw);
        radarObserver.disconnect();
      }
    });
  }, { threshold: 0.3 });
  radarObserver.observe(canvas);
})();

/* ─── 8. Architecture node pulse animation ────────────── */
(function initArchPulse() {
  const nodes = qsa('.arch-node');
  let current = 0;

  function pulse() {
    nodes.forEach(n => n.style.boxShadow = '');
    const n = nodes[current];
    if (n) {
      n.style.boxShadow = '0 0 24px rgba(0,229,255,0.5), 0 0 48px rgba(0,229,255,0.2)';
    }
    current = (current + 1) % nodes.length;
  }

  const archObserver = new IntersectionObserver((entries) => {
    entries.forEach(e => {
      if (e.isIntersecting) {
        setInterval(pulse, 800);
        archObserver.disconnect();
      }
    });
  }, { threshold: 0.3 });
  const archEl = qs('#arch-diagram');
  if (archEl) archObserver.observe(archEl);
})();

/* ─── 9. Bar fills triggered on card enter ────────────── */
const barObserver = new IntersectionObserver((entries) => {
  entries.forEach(entry => {
    if (!entry.isIntersecting) return;
    qsa('.bar-fill', entry.target).forEach(bar => {
      const w = bar.style.getPropertyValue('--w') ||
                getComputedStyle(bar).getPropertyValue('--w').trim();
      setTimeout(() => { bar.style.width = w; }, 200);
    });
    barObserver.unobserve(entry.target);
  });
}, { threshold: 0.2 });
qsa('.method-card').forEach(c => barObserver.observe(c));

/* ─── 10. Table row overall bars ─────────────────────── */
const tableObserver = new IntersectionObserver((entries) => {
  entries.forEach(entry => {
    if (!entry.isIntersecting) return;
    qsa('.ob-fill', entry.target).forEach((bar, i) => {
      const pct = bar.style.getPropertyValue('--pct') ||
                  getComputedStyle(bar).getPropertyValue('--pct').trim();
      setTimeout(() => { bar.style.width = pct; }, i * 180);
    });
    tableObserver.unobserve(entry.target);
  });
}, { threshold: 0.2 });
const tableEl = qs('.table-container');
if (tableEl) tableObserver.observe(tableEl);

/* ─── 11. Smooth scroll for nav links ────────────────── */
qsa('.nav-link, .btn-primary, .btn-secondary').forEach(link => {
  link.addEventListener('click', e => {
    const href = link.getAttribute('href');
    if (href && href.startsWith('#')) {
      e.preventDefault();
      const target = qs(href);
      if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  });
});

/* ─── 12. Card tilt effect ────────────────────────────── */
qsa('.method-card, .timeline-card, .adv-card').forEach(card => {
  card.addEventListener('mousemove', e => {
    const rect = card.getBoundingClientRect();
    const mx = (e.clientX - rect.left) / rect.width  - 0.5;
    const my = (e.clientY - rect.top)  / rect.height - 0.5;
    card.style.transform = `
      translateY(-6px)
      rotateX(${-my * 6}deg)
      rotateY(${mx * 6}deg)
    `;
    card.style.transition = 'transform 0.05s ease';
  });
  card.addEventListener('mouseleave', () => {
    card.style.transform = '';
    card.style.transition = 'transform 0.35s ease';
  });
});

/* ─── 13. Particle burst on stat card hover ──────────── */
(function initStatParticles() {
  qsa('.stat-card').forEach(card => {
    card.addEventListener('mouseenter', () => {
      for (let i = 0; i < 6; i++) {
        const spark = document.createElement('span');
        spark.style.cssText = `
          position:absolute;
          width:3px;height:3px;
          background:rgba(0,229,255,0.9);
          border-radius:50%;
          pointer-events:none;
          left:50%;top:50%;
          z-index:10;
        `;
        card.style.position = 'relative';
        card.style.overflow = 'visible';
        card.appendChild(spark);

        const angle = (i / 6) * TAU;
        const dist  = 30 + Math.random() * 20;
        spark.animate([
          { transform: 'translate(-50%,-50%) scale(1)', opacity: 1 },
          {
            transform: `translate(calc(-50% + ${Math.cos(angle)*dist}px), calc(-50% + ${Math.sin(angle)*dist}px)) scale(0)`,
            opacity: 0,
          },
        ], { duration: 500, easing: 'ease-out', fill: 'forwards' }).onfinish = () => spark.remove();
      }
    });
  });
})();

/* ─── 14. Live status clock in hero HUD ──────────────── */
(function initLiveClock() {
  const statusEl = qs('.status-text');
  if (!statusEl) return;
  setInterval(() => {
    const now = new Date();
    const hh = String(now.getHours()).padStart(2, '0');
    const mm = String(now.getMinutes()).padStart(2, '0');
    const ss = String(now.getSeconds()).padStart(2, '0');
    statusEl.textContent = `${hh}:${mm}:${ss}`;
  }, 1000);
})();

/* ─── 15. Roadmap phase click expand ─────────────────── */
qsa('.roadmap-phase').forEach(phase => {
  phase.addEventListener('click', () => {
    phase.classList.toggle('expanded');
  });
});

/* ─── 16. Page init reveal ────────────────────────────── */
document.addEventListener('DOMContentLoaded', () => {
  // Stagger hero elements
  const heroEls = ['.hero-badge', '.hero-title', '.hero-subtitle', '.hero-stats', '.hero-cta'];
  heroEls.forEach((sel, i) => {
    const el = qs(sel);
    if (!el) return;
    el.style.opacity = '0';
    el.style.transform = 'translateY(24px)';
    el.style.transition = `opacity 0.7s ease ${i * 0.12}s, transform 0.7s ease ${i * 0.12}s`;
    requestAnimationFrame(() => {
      requestAnimationFrame(() => {
        el.style.opacity = '1';
        el.style.transform = 'translateY(0)';
      });
    });
  });

  // Section headers
  qsa('.section-header').forEach((header, i) => {
    header.style.opacity = '0';
    header.style.transform = 'translateY(20px)';

    const obs = new IntersectionObserver((entries) => {
      entries.forEach(e => {
        if (!e.isIntersecting) return;
        e.target.style.transition = 'opacity 0.7s ease, transform 0.7s ease';
        e.target.style.opacity = '1';
        e.target.style.transform = 'translateY(0)';
        obs.disconnect();
      });
    }, { threshold: 0.2 });
    obs.observe(header);
  });
});

console.log('%cTMA/ASW Dashboard v1.0 | Naval Analytics', 'color:#00e5ff;font-weight:bold;font-size:14px;');
console.log('%cPhysics-Informed Intelligence Systems', 'color:#9b4dff;font-size:11px;');
