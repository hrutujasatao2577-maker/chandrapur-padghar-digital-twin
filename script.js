'use strict';

/* ── Helpers ── */
const qs  = s => document.querySelector(s);
const qsa = s => [...document.querySelectorAll(s)];
const TAU = Math.PI * 2;
const clamp = (v,a,b) => Math.min(Math.max(v,a),b);
const lerp  = (a,b,t) => a + (b-a)*t;

/* ══════════════════════════════════════════
   BOM DATA
══════════════════════════════════════════ */
const BOM = [
  { id:1, name:'MEMS Microphone',      part:'SPH0645LM4H',      fn:'Sound capture (I²S)',          src:'Mouser India',    cost:200,  qty:4, cat:'Sensors',      color:'#00e5ff' },
  { id:2, name:'Microcontroller',      part:'STM32H743VIT6',    fn:'TDOA + ML inference',          src:'STMicro India',   cost:1200, qty:1, cat:'Processing',   color:'#6c63ff' },
  { id:3, name:'IMU Sensor',           part:'ICM-42688-P',      fn:'Orientation correction',       src:'Mouser India',    cost:600,  qty:1, cat:'Sensors',      color:'#00e5ff' },
  { id:4, name:'NavIC/GPS Module',     part:'LC29H (Quectel)',  fn:'Position (indigenous NavIC)',  src:'Quectel India',   cost:1500, qty:1, cat:'NavIC/GPS',    color:'#ff9800' },
  { id:5, name:'BLE Radio Module',     part:'nRF52840',         fn:'Squad mesh network',           src:'Nordic Semi',     cost:800,  qty:1, cat:'Comms',        color:'#ffd740' },
  { id:6, name:'OLED Display (wrist)', part:'0.96" SSD1306',    fn:'Bearing/range display',        src:'Robu.in',         cost:400,  qty:1, cat:'Display',      color:'#9b4dff' },
  { id:7, name:'LiPo Battery',         part:'2000mAh flat',     fn:'72-hour runtime',              src:'Local (Bengaluru)',cost:350,  qty:1, cat:'Power',        color:'#00e676' },
  { id:8, name:'Custom PCB (4-layer)', part:'KiCad → PCBWay',   fn:'All-in-one integration board', src:'PCBWay / JLCPCB', cost:800,  qty:1, cat:'PCB',          color:'#ff4444' },
  { id:9, name:'IP67 Enclosure',       part:'3D Print PETG',    fn:'Weatherproof housing',         src:'In-house',        cost:600,  qty:1, cat:'Mechanical',   color:'#6c63ff' },
  {id:10, name:'Haptic + Buzzer',      part:'ERM + Piezo',      fn:'Alert feedback (eyes-free)',   src:'Local',           cost:200,  qty:1, cat:'Feedback',     color:'#00e5ff' },
  {id:11, name:'Passives & Connectors',part:'Resistors/Caps/JST',fn:'Support components',          src:'Local',           cost:400,  qty:1, cat:'Misc',         color:'#2e4a66' },
];

/* Render BOM table */
(function renderBOM(){
  const tbody = qs('#bom-tbody');
  if(!tbody) return;
  BOM.forEach(r => {
    const total = r.cost * r.qty;
    const tr = document.createElement('tr');
    tr.innerHTML = `
      <td class="bom-num">${r.id}</td>
      <td><strong>${r.name}</strong></td>
      <td class="bom-part">${r.part}</td>
      <td style="font-size:.78rem;color:var(--txt2)">${r.fn}</td>
      <td class="bom-source">${r.src}</td>
      <td class="bom-cost">₹${r.cost.toLocaleString()}</td>
      <td class="bom-qty">×${r.qty}</td>
      <td class="bom-cost" style="color:var(--cyan)">₹${total.toLocaleString()}</td>
    `;
    tbody.appendChild(tr);
  });
})();

/* ══════════════════════════════════════════
   PIE CHART
══════════════════════════════════════════ */
(function renderPie(){
  const canvas = qs('#pie-chart');
  if(!canvas) return;
  const ctx = canvas.getContext('2d');
  const SIZE = 280; const cx = SIZE/2, cy = SIZE/2, R = 100;

  // Group by category
  const groups = {};
  BOM.forEach(r => {
    groups[r.cat] = (groups[r.cat] || 0) + r.cost * r.qty;
  });
  const total = Object.values(groups).reduce((a,b)=>a+b,0);
  const catColors = {
    'Sensors':'#00e5ff','Processing':'#6c63ff','NavIC/GPS':'#ff9800',
    'Comms':'#ffd740','Display':'#9b4dff','Power':'#00e676',
    'PCB':'#ff4444','Mechanical':'#6c63ff','Feedback':'#00e5ff','Misc':'#2e4a66'
  };

  const entries = Object.entries(groups).map(([k,v])=>({label:k,val:v,color:catColors[k]||'#444'}));
  let startAngle = -Math.PI/2;

  ctx.clearRect(0,0,SIZE,SIZE);
  entries.forEach(e => {
    const slice = (e.val/total) * TAU;
    ctx.beginPath();
    ctx.moveTo(cx,cy);
    ctx.arc(cx,cy,R,startAngle,startAngle+slice);
    ctx.closePath();
    ctx.fillStyle = e.color;
    ctx.fill();
    ctx.strokeStyle = '#04080f';
    ctx.lineWidth = 2;
    ctx.stroke();
    startAngle += slice;
  });

  // Center text
  ctx.fillStyle = '#e2eef8';
  ctx.font = 'bold 18px JetBrains Mono';
  ctx.textAlign = 'center';
  ctx.textBaseline = 'middle';
  ctx.fillText('₹7,650', cx, cy-8);
  ctx.font = '11px Inter';
  ctx.fillStyle = '#6a8faa';
  ctx.fillText('Total BOM', cx, cy+12);

  // Legend
  const legend = qs('#pie-legend');
  if(legend){
    entries.forEach(e => {
      const pct = ((e.val/total)*100).toFixed(0);
      const item = document.createElement('div');
      item.className = 'pie-leg-item';
      item.innerHTML = `
        <div class="pie-leg-dot" style="background:${e.color}"></div>
        <span>${e.label}</span>
        <span style="margin-left:auto;font-family:var(--fm);color:var(--yellow)">₹${e.val} (${pct}%)</span>
      `;
      legend.appendChild(item);
    });
  }

  // Scale rows
  const scales = [
    {qty:'1 unit',  bom:'₹7,650',  sell:'₹40,000', margin:'81%'},
    {qty:'50 units',bom:'₹6,800',  sell:'₹38,000', margin:'82%'},
    {qty:'500 units',bom:'₹5,200', sell:'₹35,000', margin:'85%'},
    {qty:'10,000+', bom:'₹3,800',  sell:'₹30,000', margin:'87%'},
  ];
  const scaleWrap = qs('#scale-rows');
  if(scaleWrap){
    scales.forEach(s => {
      const row = document.createElement('div');
      row.className = 'scale-row';
      row.innerHTML = `
        <span class="scale-qty">${s.qty}</span>
        <span class="scale-bom">${s.bom} BOM</span>
        <span class="scale-margin">${s.margin} margin</span>
      `;
      scaleWrap.appendChild(row);
    });
  }
})();

/* ══════════════════════════════════════════
   REVENUE PHASES
══════════════════════════════════════════ */
(function renderRevenue(){
  const wrap = qs('#phase-rows');
  if(!wrap) return;
  const phases = [
    {phase:'Phase 1 (Year 1)',  rev:'₹20 lakh',   detail:'50 units pilot'},
    {phase:'Phase 2 (Year 2–3)',rev:'₹2 crore',   detail:'500 units, iDEX grant'},
    {phase:'Phase 3 (Year 3–5)',rev:'₹400 crore', detail:'1 lakh Army units'},
    {phase:'Export Markets',    rev:'₹100+ crore', detail:'Nepal, Sri Lanka, Vietnam'},
  ];
  phases.forEach(p => {
    const row = document.createElement('div');
    row.className = 'phase-row reveal';
    row.innerHTML = `
      <div>
        <div class="pr-phase">${p.phase}</div>
        <div class="pr-detail">${p.detail}</div>
      </div>
      <div class="pr-rev">${p.rev}</div>
    `;
    wrap.appendChild(row);
  });
})();

/* ══════════════════════════════════════════
   TDOA SIMULATION CANVAS
══════════════════════════════════════════ */
(function initTDOA(){
  const canvas = qs('#tdoa-canvas');
  if(!canvas) return;
  const ctx = canvas.getContext('2d');
  const W = 420, H = 420, cx = W/2, cy = H/2;
  canvas.width = W; canvas.height = H;

  const SOUND_SPEED = 343; // m/s
  const SCALE = 0.8;       // pixels per meter (vest is ~0.4m wide)
  // Mic positions relative to center (meters, scaled to canvas)
  const MIC_POS_M = [
    { x:-0.18, y:-0.15, label:'MIC1\n(L.Shoulder)', id:'mic1' },
    { x: 0.18, y:-0.15, label:'MIC2\n(R.Shoulder)', id:'mic2' },
    { x:-0.18, y: 0.15, label:'MIC3\n(L.Chest)',    id:'mic3' },
    { x: 0.18, y: 0.15, label:'MIC4\n(R.Chest)',    id:'mic4' },
  ];
  const CANVAS_SCALE = 220; // pixels per meter in display

  // Convert meter coords to canvas pixels
  const toCanvas = (mx, my) => ({ x: cx + mx * CANVAS_SCALE, y: cy + my * CANVAS_SCALE });

  let simState = null;
  let animFrame = null;

  function drawBackground(){
    ctx.fillStyle = '#04080f';
    ctx.fillRect(0,0,W,H);
    // Grid
    ctx.strokeStyle = 'rgba(0,229,255,.05)';
    ctx.lineWidth = 1;
    for(let x=0;x<W;x+=40){
      ctx.beginPath();ctx.moveTo(x,0);ctx.lineTo(x,H);ctx.stroke();
    }
    for(let y=0;y<H;y+=40){
      ctx.beginPath();ctx.moveTo(0,y);ctx.lineTo(W,y);ctx.stroke();
    }
    // Range rings
    for(let r=60;r<=200;r+=60){
      ctx.beginPath();ctx.arc(cx,cy,r,0,TAU);
      ctx.strokeStyle = `rgba(0,229,255,${0.06 + r/1200})`;
      ctx.lineWidth=1; ctx.stroke();
    }
    // Scale label
    ctx.fillStyle='rgba(0,229,255,.3)';
    ctx.font='9px JetBrains Mono';
    ctx.textAlign='right';
    ctx.fillText('1m', cx + CANVAS_SCALE + 2, cy+3);
    ctx.beginPath();ctx.moveTo(cx,cy+4);ctx.lineTo(cx+CANVAS_SCALE,cy+4);
    ctx.strokeStyle='rgba(0,229,255,.2)';ctx.lineWidth=1;ctx.stroke();
  }

  function drawMics(hitTimes){
    MIC_POS_M.forEach((m,i) => {
      const p = toCanvas(m.x, m.y);
      const hit = hitTimes && hitTimes[i] !== undefined;
      const isFirst = hitTimes && hitTimes[i] === Math.min(...hitTimes);

      // Glow ring if hit
      if(hit){
        ctx.beginPath(); ctx.arc(p.x, p.y, 16, 0, TAU);
        const g = ctx.createRadialGradient(p.x,p.y,4,p.x,p.y,16);
        g.addColorStop(0,'rgba(0,229,255,.6)'); g.addColorStop(1,'rgba(0,229,255,0)');
        ctx.fillStyle = g; ctx.fill();
      }

      // Mic circle
      ctx.beginPath(); ctx.arc(p.x, p.y, isFirst?9:7, 0, TAU);
      ctx.fillStyle = isFirst ? '#00e5ff' : (hit ? 'rgba(0,229,255,.7)' : 'rgba(0,229,255,.25)');
      ctx.fill();
      ctx.strokeStyle = '#00e5ff'; ctx.lineWidth=1.5; ctx.stroke();

      // Label
      const lines = m.label.split('\n');
      ctx.fillStyle = 'rgba(0,229,255,.7)';
      ctx.font = '9px JetBrains Mono';
      ctx.textAlign = 'center';
      const lx = p.x, ly = p.y + (m.y < 0 ? -16 : 20);
      ctx.fillText(lines[0], lx, ly);
      if(lines[1]) ctx.fillText(lines[1], lx, ly+11);

      // Hit time label
      if(hit && hitTimes[i] !== undefined){
        const ms = (hitTimes[i]*1000).toFixed(2);
        ctx.fillStyle = isFirst ? '#ffd740' : '#6a8faa';
        ctx.font='bold 9px JetBrains Mono';
        ctx.textAlign='center';
        ctx.fillText(`+${ms}ms`, p.x, p.y + (m.y<0?24:-18));
      }
    });
    ctx.textAlign='left';
  }

  function drawSoldier(){
    ctx.fillStyle='rgba(255,255,255,.08)';
    ctx.beginPath();
    ctx.ellipse(cx,cy,14,18,0,0,TAU);
    ctx.fill();
    ctx.strokeStyle='rgba(255,255,255,.2)';ctx.lineWidth=1;ctx.stroke();
    ctx.fillStyle='rgba(255,255,255,.4)';
    ctx.font='bold 8px Inter'; ctx.textAlign='center';
    ctx.fillText('YOU',cx,cy+3);
    ctx.textAlign='left';
  }

  function drawWave(shotX, shotY, radius, alpha){
    ctx.beginPath();
    ctx.arc(shotX, shotY, radius, 0, TAU);
    ctx.strokeStyle = `rgba(255,100,100,${alpha})`;
    ctx.lineWidth = 2;
    ctx.stroke();
  }

  function drawBearingArrow(bearingDeg){
    const rad = (bearingDeg - 90) * Math.PI/180;
    const len = 70;
    const ex = cx + Math.cos(rad)*len;
    const ey = cy + Math.sin(rad)*len;
    ctx.beginPath(); ctx.moveTo(cx,cy); ctx.lineTo(ex,ey);
    ctx.strokeStyle='rgba(255,215,64,.9)';ctx.lineWidth=2.5;ctx.stroke();
    // Arrowhead
    const headLen=12, headAngle=0.4;
    ctx.beginPath();
    ctx.moveTo(ex,ey);
    ctx.lineTo(ex-headLen*Math.cos(rad-headAngle), ey-headLen*Math.sin(rad-headAngle));
    ctx.lineTo(ex-headLen*Math.cos(rad+headAngle), ey-headLen*Math.sin(rad+headAngle));
    ctx.closePath();
    ctx.fillStyle='rgba(255,215,64,.9)'; ctx.fill();
    // Label
    ctx.fillStyle='#ffd740';
    ctx.font='bold 11px Inter';
    ctx.textAlign='center';
    const lx = cx + Math.cos(rad)*90;
    const ly = cy + Math.sin(rad)*90;
    ctx.fillText(`${Math.round(bearingDeg)}°`, lx, ly);
    ctx.textAlign='left';
  }

  function drawShotMarker(sx, sy){
    ctx.beginPath();ctx.arc(sx,sy,6,0,TAU);
    ctx.fillStyle='rgba(255,80,80,.9)';ctx.fill();
    ctx.beginPath();ctx.arc(sx,sy,12,0,TAU);
    ctx.strokeStyle='rgba(255,80,80,.5)';ctx.lineWidth=1.5;ctx.stroke();
    ctx.fillStyle='rgba(255,80,80,.8)';
    ctx.font='bold 9px Inter';ctx.textAlign='left';
    ctx.fillText('SHOT',sx+10,sy+3);
    ctx.textAlign='left';
  }

  function runSim(){
    if(animFrame) cancelAnimationFrame(animFrame);

    // Random shot position (1-3m away from center, random bearing)
    const bearing = Math.random()*360;
    const distM   = 1.2 + Math.random()*1.5;
    const bearingRad = (bearing - 90)*Math.PI/180;
    const shotMx = Math.cos(bearingRad)*distM;
    const shotMy = Math.sin(bearingRad)*distM;
    const shotPx = toCanvas(shotMx, shotMy);

    // Calculate hit times for each mic
    const hitTimes = MIC_POS_M.map(m => {
      const dx = shotMx - m.x;
      const dy = shotMy - m.y;
      return Math.sqrt(dx*dx + dy*dy) / SOUND_SPEED;
    });
    const minT = Math.min(...hitTimes);
    const relTimes = hitTimes.map(t => t - minT);

    // Update info
    const infoEl = qs('#sim-info');
    if(infoEl) infoEl.textContent = `Bearing: ${Math.round(bearing)}° | Range: ~${distM.toFixed(1)}m | First hit: MIC${hitTimes.indexOf(minT)+1}`;

    // Update wrist display
    const bd = qs('#bearing-display');
    const dd = qs('#dist-display');
    const td = qs('#type-display');
    const dirs = ['N','NE','E','SE','S','SW','W','NW'];
    const dir  = dirs[Math.round(bearing/45)%8];
    if(bd) bd.textContent = `↑ ${Math.round(bearing)}°`;
    if(dd) dd.textContent = `${Math.round(distM * 100)}m (scaled)`;
    if(td) td.textContent = `⚠ SNIPER ${dir}`;

    // Highlight mics
    qsa('.mic').forEach(m=>m.classList.remove('active'));
    const firstMicId = MIC_POS_M[hitTimes.indexOf(minT)].id;
    const firstMicEl = qs(`#${firstMicId}`);
    if(firstMicEl) firstMicEl.classList.add('active');

    // Animation
    const startTime = performance.now();
    const WAVE_SPEED_PX = SOUND_SPEED * CANVAS_SCALE; // px/s
    const revealed = [false,false,false,false];

    function anim(ts){
      const elapsed = (ts - startTime)/1000;
      const waveRadius = elapsed * WAVE_SPEED_PX;

      drawBackground();
      drawSoldier();

      // Draw mics with hit state
      const currentHits = relTimes.map((t,i)=>{
        const absT = hitTimes[i];
        return elapsed >= absT ? relTimes[i] : undefined;
      });
      drawMics(currentHits.map((t,i)=> elapsed >= hitTimes[i] ? relTimes[i] : undefined));

      // Expanding wave
      const alpha = clamp(1 - elapsed/1.5, 0, 1);
      if(alpha > 0) drawWave(shotPx.x, shotPx.y, waveRadius, alpha*0.7);

      // Shot marker
      drawShotMarker(shotPx.x, shotPx.y);

      // Bearing arrow after 0.6s
      if(elapsed > 0.6){
        drawBearingArrow(bearing);
      }

      // Bearing lines from mics to shot
      if(elapsed > 0.4){
        MIC_POS_M.forEach((m,i)=>{
          if(elapsed >= hitTimes[i]){
            const p = toCanvas(m.x,m.y);
            ctx.beginPath();ctx.moveTo(p.x,p.y);ctx.lineTo(shotPx.x,shotPx.y);
            ctx.strokeStyle=`rgba(0,229,255,${0.15 - i*0.02})`;
            ctx.lineWidth=0.8;ctx.setLineDash([3,3]);ctx.stroke();ctx.setLineDash([]);
          }
        });
      }

      if(elapsed < 2.5) animFrame = requestAnimationFrame(anim);
      else {
        // Final state
        drawBackground();
        drawSoldier();
        drawMics(relTimes);
        drawShotMarker(shotPx.x,shotPx.y);
        drawBearingArrow(bearing);
        MIC_POS_M.forEach((m)=>{
          const p = toCanvas(m.x,m.y);
          ctx.beginPath();ctx.moveTo(p.x,p.y);ctx.lineTo(shotPx.x,shotPx.y);
          ctx.strokeStyle='rgba(0,229,255,.12)';ctx.lineWidth=0.8;
          ctx.setLineDash([3,3]);ctx.stroke();ctx.setLineDash([]);
        });
      }
    }

    animFrame = requestAnimationFrame(anim);
  }

  // Initial draw
  drawBackground(); drawSoldier(); drawMics();

  const btn = qs('#fire-btn');
  if(btn) btn.addEventListener('click', runSim);
})();

/* ══════════════════════════════════════════
   BACKGROUND CANVAS (sonar sweep)
══════════════════════════════════════════ */
(function initBG(){
  const canvas = qs('#bg-canvas');
  if(!canvas) return;
  const ctx = canvas.getContext('2d');
  let W,H,angle=0;
  function resize(){W=canvas.width=innerWidth;H=canvas.height=innerHeight}
  resize(); addEventListener('resize',resize);
  function draw(){
    ctx.clearRect(0,0,W,H);
    const cx=W*.75,cy=H*.5,R=Math.min(W,H)*.4;
    for(let i=1;i<=4;i++){
      ctx.beginPath();ctx.arc(cx,cy,R*i/4,0,TAU);
      ctx.strokeStyle=`rgba(0,229,255,${.12-i*.02})`;ctx.lineWidth=1;ctx.stroke();
    }
    for(let i=0;i<20;i++){
      const a=angle-(i/20)*1.0;
      ctx.beginPath();ctx.moveTo(cx,cy);ctx.arc(cx,cy,R,a,a+.07);ctx.closePath();
      ctx.fillStyle=`rgba(0,229,255,${(1-i/20)*.12})`;ctx.fill();
    }
    ctx.beginPath();ctx.moveTo(cx,cy);
    ctx.lineTo(cx+Math.cos(angle)*R,cy+Math.sin(angle)*R);
    ctx.strokeStyle='rgba(0,229,255,.5)';ctx.lineWidth=1;ctx.stroke();
    angle+=.005; requestAnimationFrame(draw);
  }
  draw();
})();

/* ══════════════════════════════════════════
   INTERSECTION OBSERVERS
══════════════════════════════════════════ */
// Counter animation
function animCounter(el, target, dur=1600){
  const start=performance.now();
  function step(now){
    const t=clamp((now-start)/dur,0,1);
    const e=1-Math.pow(1-t,3);
    el.textContent=Math.round(lerp(0,target,e));
    if(t<1) requestAnimationFrame(step);
  }
  requestAnimationFrame(step);
}

const counterObs = new IntersectionObserver(entries=>{
  entries.forEach(e=>{
    if(!e.isIntersecting) return;
    const n=e.target.querySelector('.hstat-n');
    if(n) animCounter(n, parseInt(n.dataset.target));
    counterObs.unobserve(e.target);
  });
},{threshold:.3});
qsa('.hstat').forEach(el=>counterObs.observe(el));

// Reveal observer
const revObs = new IntersectionObserver(entries=>{
  entries.forEach(e=>{
    if(e.isIntersecting){ e.target.classList.add('vis'); revObs.unobserve(e.target); }
  });
},{threshold:.15});
qsa('.explain-step,.tl-month,.phase-row,.reveal').forEach(el=>{
  el.style.opacity='0';
  revObs.observe(el);
});

// Stagger timeline
const tlObs = new IntersectionObserver(entries=>{
  entries.forEach(e=>{
    if(!e.isIntersecting) return;
    qsa('.tl-month').forEach((el,i)=>setTimeout(()=>el.classList.add('vis'),i*150));
    tlObs.disconnect();
  });
},{threshold:.1});
const tlEl=qs('#timeline');
if(tlEl) tlObs.observe(tlEl);

// Stagger explain steps
const esObs = new IntersectionObserver(entries=>{
  entries.forEach(e=>{
    if(!e.isIntersecting) return;
    qsa('.explain-step').forEach((el,i)=>setTimeout(()=>el.classList.add('vis'),i*120));
    esObs.disconnect();
  });
},{threshold:.1});
const esEl=qs('#how');
if(esEl) esObs.observe(esEl);

/* ── Nav active highlight ── */
(function initNavActive(){
  const ids=['hero','how','bom','arch','timeline','market'];
  const obs=new IntersectionObserver(entries=>{
    entries.forEach(e=>{
      if(!e.isIntersecting) return;
      qsa('.pill').forEach(p=>p.classList.remove('active'));
      const link=qs(`.pill[href="#${e.target.id}"]`);
      if(link) link.classList.add('active');
    });
  },{threshold:.4});
  ids.forEach(id=>{const el=qs(`#${id}`);if(el)obs.observe(el)});
})();

/* ── Smooth scroll ── */
qsa('.pill,[href^="#"]').forEach(a=>{
  a.addEventListener('click',e=>{
    const href=a.getAttribute('href');
    if(href&&href.startsWith('#')){
      e.preventDefault();
      const t=qs(href);
      if(t) t.scrollIntoView({behavior:'smooth',block:'start'});
    }
  });
});

/* ── Wrist display cycling ── */
(function cycleWrist(){
  const bearings=[
    {b:'↑ 012°',d:'580 m',t:'⚠ SNIPER N'},
    {b:'↗ 045°',d:'320 m',t:'⚠ SNIPER NE'},
    {b:'→ 090°',d:'210 m',t:'⚠ AK-47 E'},
    {b:'↙ 225°',d:'740 m',t:'⚠ SNIPER SW'},
  ];
  let idx=0;
  setInterval(()=>{
    idx=(idx+1)%bearings.length;
    const bd=qs('#bearing-display');
    const dd=qs('#dist-display');
    const td=qs('#type-display');
    if(bd) bd.textContent=bearings[idx].b;
    if(dd) dd.textContent=bearings[idx].d;
    if(td) td.textContent=bearings[idx].t;
  },2800);
})();

console.log('%cAcouShield — Gunshot Detection Wearable','color:#00e5ff;font-weight:bold;font-size:13px');
console.log('%cMade in India · iDEX Ready · NavIC Enabled','color:#9b4dff;font-size:10px');
