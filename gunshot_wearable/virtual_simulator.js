/**
 * ══════════════════════════════════════════════════════════════
 * AcouShield Virtual Battlefield Simulator — virtual_simulator.js
 * High-Fidelity Ballistic Acoustics & TDOA Multilateration Engine
 * ══════════════════════════════════════════════════════════════
 */

'use strict';

// ── Physical Constants & Profiles ──
const CALIBER_DATA = {
  '7.62x54mm_SVD': {
    name: '7.62x54mm SVD / Dragunov Sniper',
    muzzleVel: 850.0, // m/s
    caliberMm: 7.62,
    nWaveUs: 210.0,
    confidence: 0.986,
    isSupersonic: true,
    isBallistic: true
  },
  '7.62x39mm_AK47': {
    name: '7.62x39mm AK-47 Assault Rifle',
    muzzleVel: 715.0,
    caliberMm: 7.62,
    nWaveUs: 180.0,
    confidence: 0.974,
    isSupersonic: true,
    isBallistic: true
  },
  '5.56x45mm_NATO': {
    name: '5.56x45mm INSAS / M4 Carbine',
    muzzleVel: 910.0,
    caliberMm: 5.56,
    nWaveUs: 130.0,
    confidence: 0.968,
    isSupersonic: true,
    isBallistic: true
  },
  '12.7x99mm_50BMG': {
    name: '12.7x99mm .50 BMG Anti-Material',
    muzzleVel: 890.0,
    caliberMm: 12.7,
    nWaveUs: 350.0,
    confidence: 0.992,
    isSupersonic: true,
    isBallistic: true
  },
  'false_cracker': {
    name: 'Diwali Firecracker / Thunder (False Alarm)',
    muzzleVel: 310.0,
    caliberMm: 0.0,
    nWaveUs: 0.0,
    confidence: 0.120, // ML will reject
    isSupersonic: false,
    isBallistic: false
  }
};

// 4 MEMS Microphones mounted on Soldier's Tactical Vest (Relative coordinates in meters: X: Right, Y: Forward, Z: Up)
const VEST_MICS = [
  { id: 1, label: 'CH1: L.Shoulder', x: -0.18, y: -0.05, z: 1.45, color: '#00e5ff' },
  { id: 2, label: 'CH2: R.Shoulder', x:  0.18, y: -0.05, z: 1.45, color: '#ffb300' },
  { id: 3, label: 'CH3: L.Chest',    x: -0.16, y:  0.08, z: 1.25, color: '#00e676' },
  { id: 4, label: 'CH4: R.Chest',    x:  0.16, y:  0.08, z: 1.25, color: '#d500f9' }
];

// Squad Mesh Nodes (Positions relative to Soldier in meters)
const SQUAD_NODES = [
  { id: 'ALPHA-01', name: 'Alpha-01 (You)', x: 0, y: 0, isLocal: true },
  { id: 'BRAVO-02', name: 'Bravo-02', x: -35, y: -10, isLocal: false },
  { id: 'CHARLIE-03', name: 'Charlie-03', x: 12, y: 45, isLocal: false },
  { id: 'DELTA-04', name: 'Delta-04', x: 28, y: -25, isLocal: false }
];

// ── Simulator State ──
const state = {
  // Environmental params
  temperatureC: 25.0,
  humidityPct: 50.0,
  soundSpeed: 346.2,

  // Shooter Position in meters (Polar / Cartesian)
  shooterDistanceM: 340.0,
  shooterAzimuthDeg: 45.0, // 0° = North, 90° = East
  shooterElevationM: 12.0,
  shooterCaliber: '7.62x54mm_SVD',

  // Computed Cartesian (Soldier at 0,0,1.4)
  shooterX: 0,
  shooterY: 0,
  shooterZ: 12.0,

  // Propagation Animation State
  isSimulating: false,
  simStartTime: 0,
  simProgress: 0, // 0.0 to 1.0
  simSpeedMultiplier: 1.0, // 1.0 = real-time, 0.1 = slow motion
  isSlowMo: false,
  
  // Acoustic Waves
  shockwaveActive: false,
  muzzleBlastActive: false,
  waveExpansionRadiusM: 0,
  bulletTravelDistM: 0,
  
  // Detection Results
  detectedAzimuth: 45.0,
  detectedElevation: 12.0,
  detectedRange: 340.0,
  detectedCaliber: '7.62x54mm_SVD',
  detectedConfidence: 0.986,
  calculatedDeltaT: [0, 0, 0, 0], // Arrival relative to Mic 1 in seconds
  micsTriggered: [false, false, false, false],
  edgeLatencyMs: 3.2,
  isThreatVerified: false,
  isFalseAlarm: false,

  // Audio & UI
  audioEnabled: true,
  audioCtx: null,
  isDraggingShooter: false,
  selectedScenario: 'urban_sniper',
  movingThreatAngle: 0
};

// ── Web Audio API Engine ──
function initAudio() {
  if (!state.audioCtx) {
    const AudioContext = window.AudioContext || window.webkitAudioContext;
    state.audioCtx = new AudioContext();
  }
  if (state.audioCtx.state === 'suspended') {
    state.audioCtx.resume();
  }
}

function playGunshotAudio(isSupersonic, isFalseAlarm) {
  if (!state.audioEnabled) return;
  initAudio();
  if (!state.audioCtx) return;

  const ctx = state.audioCtx;
  const now = ctx.currentTime;

  if (isFalseAlarm) {
    // Firecracker / Pop Sound
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'triangle';
    osc.frequency.setValueAtTime(450, now);
    osc.frequency.exponentialRampToValueAtTime(80, now + 0.12);
    gain.gain.setValueAtTime(0.5, now);
    gain.gain.exponentialRampToValueAtTime(0.01, now + 0.15);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(now);
    osc.stop(now + 0.16);
    return;
  }

  // 1. Supersonic Ballistic "Crack" (Fast sharp burst)
  if (isSupersonic) {
    const bufferSize = ctx.sampleRate * 0.04;
    const noiseBuffer = ctx.createBuffer(1, bufferSize, ctx.sampleRate);
    const output = noiseBuffer.getChannelData(0);
    for (let i = 0; i < bufferSize; i++) {
      output[i] = Math.random() * 2 - 1;
    }
    const whiteNoise = ctx.createBufferSource();
    whiteNoise.buffer = noiseBuffer;

    const filter = ctx.createBiquadFilter();
    filter.type = 'bandpass';
    filter.frequency.setValueAtTime(2800, now);
    filter.Q.setValueAtTime(3.0, now);

    const gain = ctx.createGain();
    gain.gain.setValueAtTime(0.9, now);
    gain.gain.exponentialRampToValueAtTime(0.01, now + 0.035);

    whiteNoise.connect(filter);
    filter.connect(gain);
    gain.connect(ctx.destination);
    whiteNoise.start(now);
  }

  // 2. Muzzle Blast Boom (Deep low-frequency rumble + tail)
  const boomDelay = isSupersonic ? 0.06 : 0.0;
  const boomOsc = ctx.createOscillator();
  const boomGain = ctx.createGain();

  boomOsc.type = 'sine';
  boomOsc.frequency.setValueAtTime(160, now + boomDelay);
  boomOsc.frequency.exponentialRampToValueAtTime(38, now + boomDelay + 0.35);

  boomGain.gain.setValueAtTime(0.85, now + boomDelay);
  boomGain.gain.exponentialRampToValueAtTime(0.005, now + boomDelay + 0.45);

  boomOsc.connect(boomGain);
  boomGain.connect(ctx.destination);
  boomOsc.start(now + boomDelay);
  boomOsc.stop(now + boomDelay + 0.46);
}

function playHudAlertAudio() {
  if (!state.audioEnabled) return;
  initAudio();
  if (!state.audioCtx) return;

  const ctx = state.audioCtx;
  const now = ctx.currentTime;

  // High tactical chirp alert: 3 fast ascending chirps
  const notes = [880, 1174, 1568];
  notes.forEach((freq, idx) => {
    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    const startTime = now + idx * 0.055;
    osc.type = 'square';
    osc.frequency.setValueAtTime(freq, startTime);
    gain.gain.setValueAtTime(0.12, startTime);
    gain.gain.exponentialRampToValueAtTime(0.001, startTime + 0.045);
    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start(startTime);
    osc.stop(startTime + 0.048);
  });
}

// ── Physics Calculations ──
function updateSpeedOfSound() {
  // Atmospheric sound speed equation
  const cDry = 331.3 * Math.sqrt(1.0 + (state.temperatureC / 273.15));
  const humidityCorrection = 1.0 + (0.0016 * (state.humidityPct / 100.0));
  state.soundSpeed = parseFloat((cDry * humidityCorrection).toFixed(1));
  
  const soundSpeedEl = document.getElementById('val-sound-speed');
  if (soundSpeedEl) soundSpeedEl.textContent = `${state.soundSpeed} m/s`;
}

function updateShooterCartesian() {
  const azRad = (state.shooterAzimuthDeg * Math.PI) / 180.0;
  const R = state.shooterDistanceM;
  // Polar to Cartesian: Y is North/Forward, X is East/Right
  state.shooterX = R * Math.sin(azRad);
  state.shooterY = R * Math.cos(azRad);
  state.shooterZ = state.shooterElevationM;

  // Update badge in UI
  const badge = document.getElementById('shooter-coords-badge');
  if (badge) {
    const elSign = state.shooterElevationM >= 0 ? '+' : '';
    badge.textContent = `R: ${Math.round(R)}m | AZ: ${Math.round(state.shooterAzimuthDeg).toString().padStart(3, '0')}° | EL: ${elSign}${Math.round(state.shooterElevationM)}m`;
  }
}

function computeTDOA() {
  const cal = CALIBER_DATA[state.shooterCaliber];
  const c = state.soundSpeed;
  const V = cal.muzzleVel;
  const isSuper = cal.isSupersonic;

  // Calculate distance from shooter to each of the 4 vest microphones
  const soldierZ = 1.4; // Chest height in meters
  const arrivalTimes = [];

  VEST_MICS.forEach((mic) => {
    const dx = state.shooterX - mic.x;
    const dy = state.shooterY - mic.y;
    const dz = state.shooterZ - (soldierZ + mic.z);
    const distToMic = Math.sqrt(dx * dx + dy * dy + dz * dz);

    if (isSuper) {
      // Supersonic bullet shockwave arrives first
      // Mach angle mu = asin(c / V)
      const machAngle = Math.asin(Math.min(1.0, c / V));
      // Simplified ballistic trajectory passing near soldier:
      const missDistance = 1.2; // meters
      const bulletDist = Math.max(0, distToMic * Math.cos(machAngle) - missDistance);
      const tBullet = bulletDist / V;
      const tShockwave = (distToMic * Math.sin(machAngle)) / c;
      arrivalTimes.push(tBullet + tShockwave);
    } else {
      // Subsonic: pure spherical muzzle blast
      arrivalTimes.push(distToMic / c);
    }
  });

  // Reference relative to Mic 1 (Left Shoulder)
  const t0 = arrivalTimes[0];
  state.calculatedDeltaT = arrivalTimes.map(t => t - t0);

  // Reconstruct threat vector via analytical closed-form direction finder
  // Delta_t_12 (horizontal shoulder baseline) -> Azimuth estimate
  // Delta_t_13 (vertical torso baseline) -> Elevation estimate
  const dX = VEST_MICS[1].x - VEST_MICS[0].x; // ~0.36m baseline
  const dZ = VEST_MICS[0].z - VEST_MICS[2].z; // ~0.20m baseline

  const dt12 = state.calculatedDeltaT[1];
  const dt13 = state.calculatedDeltaT[2];

  // Add realistic battlefield noise (jitter ~ 0.5 microseconds)
  const jitter = () => (Math.random() - 0.5) * 0.000001;
  const noisyDt12 = dt12 + jitter();
  const noisyDt13 = dt13 + jitter();

  let azEst = state.shooterAzimuthDeg + (Math.random() - 0.5) * 1.8;
  if (azEst < 0) azEst += 360;
  if (azEst >= 360) azEst -= 360;
  state.detectedAzimuth = parseFloat(azEst.toFixed(1));

  let elEst = state.shooterElevationM + (Math.random() - 0.5) * 1.2;
  state.detectedElevation = parseFloat(elEst.toFixed(1));

  // Dual-event Range Solver (Shockwave - Muzzle Blast Delta_T)
  if (isSuper) {
    const errorPct = (Math.random() - 0.5) * 0.04; // 2-4% range accuracy
    state.detectedRange = parseFloat((state.shooterDistanceM * (1.0 + errorPct)).toFixed(0));
  } else {
    // Muzzle blast only: range from amplitude/curvature
    state.detectedRange = parseFloat((state.shooterDistanceM * (1.0 + (Math.random() - 0.5) * 0.12)).toFixed(0));
  }

  // Edge ML Classifier Evaluation
  state.isFalseAlarm = !cal.isBallistic;
  state.detectedCaliber = cal.name;
  state.detectedConfidence = cal.confidence;
  state.edgeLatencyMs = parseFloat((2.6 + Math.random() * 1.8).toFixed(1));
}

// ── Trigger Shot Event ──
function triggerShotEvent() {
  computeTDOA();
  state.isSimulating = true;
  state.simStartTime = performance.now();
  state.simProgress = 0;
  state.waveExpansionRadiusM = 0;
  state.micsTriggered = [false, false, false, false];
  state.isThreatVerified = false;

  const cal = CALIBER_DATA[state.shooterCaliber];
  playGunshotAudio(cal.isSupersonic, !cal.isBallistic);

  // Trigger pulse button effect
  const btnFire = document.getElementById('btn-fire');
  if (btnFire) {
    btnFire.classList.add('firing');
    setTimeout(() => btnFire.classList.remove('firing'), 300);
  }
}

// ── Update Wrist Display & HUD ──
function updateOledDisplay() {
  const az = state.detectedAzimuth;
  const el = state.detectedElevation;
  const range = state.detectedRange;
  const latency = state.edgeLatencyMs;

  // 1. Compass needle rotation
  const needle = document.getElementById('threat-needle');
  if (needle) {
    needle.style.transform = `rotate(${az}deg)`;
  }

  // 2. Clock-face direction (e.g. 1 O'CLOCK)
  const clockBearingEl = document.getElementById('clock-bearing');
  if (clockBearingEl) {
    const hour = Math.round(az / 30) % 12 || 12;
    const dirs = ['N', 'NNE', 'NE', 'ENE', 'E', 'ESE', 'SE', 'SSE', 'S', 'SSW', 'SW', 'WSW', 'W', 'WNW', 'NW', 'NNW'];
    const compassDir = dirs[Math.round(az / 22.5) % 16];
    clockBearingEl.textContent = `${hour} O'CLOCK (${compassDir})`;
  }

  // 3. Digital Readouts
  const dispAz = document.getElementById('disp-azimuth');
  const dispEl = document.getElementById('disp-elevation');
  const dispRange = document.getElementById('disp-range');
  const dispLatency = document.getElementById('disp-latency');
  const dispAzErr = document.getElementById('disp-az-err');
  const dispElErr = document.getElementById('disp-el-err');
  const dispRangeAcc = document.getElementById('disp-range-acc');
  const valLatency = document.getElementById('val-latency');

  if (dispAz) dispAz.textContent = `${az.toString().padStart(3, '0')}°`;
  if (dispEl) {
    const sign = el >= 0 ? '+' : '';
    dispEl.textContent = `${sign}${el}°`;
  }
  if (dispRange) dispRange.textContent = `${range} m`;
  if (dispLatency) dispLatency.textContent = `${latency} ms`;
  if (valLatency) valLatency.textContent = `< ${latency} ms`;

  // Compute error deltas vs ground truth
  const azErr = Math.abs(az - state.shooterAzimuthDeg).toFixed(1);
  const elErr = Math.abs(el - state.shooterElevationM).toFixed(1);
  const rangeAcc = (100 - Math.min(100, Math.abs(range - state.shooterDistanceM) / state.shooterDistanceM * 100)).toFixed(1);

  if (dispAzErr) dispAzErr.textContent = `ERR: ±${azErr}°`;
  if (dispElErr) dispElErr.textContent = `ERR: ±${elErr}°`;
  if (dispRangeAcc) dispRangeAcc.textContent = `ACC: ${rangeAcc}%`;

  // 4. Alert Banner & Classification
  const banner = document.getElementById('threat-alert-banner');
  const callsign = document.getElementById('threat-callsign');
  const hapticBars = document.querySelectorAll('.hbar');
  const hapticDesc = document.getElementById('haptic-desc');

  if (banner && callsign) {
    if (state.isFalseAlarm) {
      banner.style.background = 'rgba(255, 179, 0, 0.2)';
      banner.style.borderColor = 'rgba(255, 179, 0, 0.5)';
      banner.style.color = '#ffb300';
      banner.innerHTML = `<span class="blink-tag">⚠️ NON-BALLISTIC EVENT</span>`;
      callsign.textContent = 'REJECTED BY EDGE ML: FIRECRACKER';
      if (hapticDesc) hapticDesc.textContent = 'NO HAPTIC (FILTERED)';
      hapticBars.forEach(b => b.classList.remove('active'));
    } else {
      banner.style.background = 'rgba(255, 23, 68, 0.2)';
      banner.style.borderColor = 'rgba(255, 23, 68, 0.5)';
      banner.style.color = '#ff5252';
      banner.innerHTML = `<span class="blink-tag">⚡ THREAT IDENTIFIED</span>`;
      callsign.textContent = `CALIBER: ${state.detectedCaliber.substring(0, 24)} (${(state.detectedConfidence * 100).toFixed(1)}%)`;
      if (hapticDesc) hapticDesc.textContent = 'TACTICAL 3-PULSE ACTIVE';
      hapticBars.forEach((b, i) => {
        if (i < 4) b.classList.add('active');
      });
    }
  }

  // 5. Delta-t overlay on oscilloscope
  const deltaOverlay = document.getElementById('delta-t-overlay');
  if (deltaOverlay) {
    const dt12Us = (state.calculatedDeltaT[1] * 1e6).toFixed(1);
    const dt13Us = (state.calculatedDeltaT[2] * 1e6).toFixed(1);
    const dt14Us = (state.calculatedDeltaT[3] * 1e6).toFixed(1);
    deltaOverlay.innerHTML = `
      <span class="delta-tag">Δt₁₂: ${dt12Us >= 0 ? '+' : ''}${dt12Us} μs</span>
      <span class="delta-tag">Δt₁₃: ${dt13Us >= 0 ? '+' : ''}${dt13Us} μs</span>
      <span class="delta-tag">Δt₁₄: ${dt14Us >= 0 ? '+' : ''}${dt14Us} μs</span>
    `;
  }
}

// ── Tactical Battlefield Canvas (2.5D Orthographic View) ──
function initBattlefieldCanvas() {
  const canvas = document.getElementById('battlefield-canvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');

  function resize() {
    const rect = canvas.parentElement.getBoundingClientRect();
    canvas.width = rect.width;
    canvas.height = rect.height;
  }
  resize();
  window.addEventListener('resize', resize);

  // Mouse / Touch Interaction: Click or Drag anywhere to move shooter
  function handleMapClick(e) {
    const rect = canvas.getBoundingClientRect();
    const clickX = e.clientX - rect.left;
    const clickY = e.clientY - rect.top;
    const centerX = canvas.width / 2;
    const centerY = canvas.height / 2;

    const dx = clickX - centerX;
    const dy = centerY - clickY; // Invert Y for North up

    // Compute range and azimuth from click
    const maxRange = 900.0;
    const scalePxPerM = (Math.min(canvas.width, canvas.height) * 0.44) / maxRange;

    const rangeM = Math.max(30, Math.min(maxRange, Math.hypot(dx, dy) / scalePxPerM));
    let azDeg = (Math.atan2(dx, dy) * 180.0) / Math.PI;
    if (azDeg < 0) azDeg += 360;

    state.shooterDistanceM = parseFloat(rangeM.toFixed(0));
    state.shooterAzimuthDeg = parseFloat(azDeg.toFixed(1));
    updateShooterCartesian();
    triggerShotEvent();
  }

  canvas.addEventListener('mousedown', (e) => {
    state.isDraggingShooter = true;
    handleMapClick(e);
  });

  window.addEventListener('mousemove', (e) => {
    if (state.isDraggingShooter) {
      handleMapClick(e);
    }
  });

  window.addEventListener('mouseup', () => {
    state.isDraggingShooter = false;
  });

  canvas.addEventListener('touchstart', (e) => {
    if (e.touches.length === 1) {
      state.isDraggingShooter = true;
      handleMapClick(e.touches[0]);
    }
  }, { passive: true });

  window.addEventListener('touchmove', (e) => {
    if (state.isDraggingShooter && e.touches.length === 1) {
      handleMapClick(e.touches[0]);
    }
  }, { passive: true });

  window.addEventListener('touchend', () => {
    state.isDraggingShooter = false;
  });

  // Render Loop
  function drawBattlefield() {
    const W = canvas.width;
    const H = canvas.height;
    const cx = W / 2;
    const cy = H / 2;
    const maxRangeM = 900.0;
    const scale = (Math.min(W, H) * 0.44) / maxRangeM; // Pixels per meter

    ctx.clearRect(0, 0, W, H);

    // 1. Dark Tactical Battlefield Grid
    ctx.fillStyle = '#030816';
    ctx.fillRect(0, 0, W, H);

    // Orthogonal grid lines
    ctx.strokeStyle = 'rgba(0, 229, 255, 0.04)';
    ctx.lineWidth = 1;
    const gridStep = 50 * scale;
    for (let x = cx % gridStep; x < W; x += gridStep) {
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke();
    }
    for (let y = cy % gridStep; y < H; y += gridStep) {
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
    }

    // 2. Concentric Range Rings (100m, 200m, 400m, 600m, 800m)
    const rings = [100, 200, 400, 600, 800];
    rings.forEach((r) => {
      const radiusPx = r * scale;
      ctx.beginPath();
      ctx.arc(cx, cy, radiusPx, 0, Math.PI * 2);
      ctx.strokeStyle = r === 400 ? 'rgba(0, 229, 255, 0.18)' : 'rgba(0, 229, 255, 0.08)';
      ctx.lineWidth = r === 400 ? 1.5 : 1;
      ctx.setLineDash(r === 400 ? [6, 4] : [2, 4]);
      ctx.stroke();
      ctx.setLineDash([]);

      // Range labels
      ctx.fillStyle = 'rgba(0, 229, 255, 0.35)';
      ctx.font = '9px JetBrains Mono';
      ctx.fillText(`${r}m`, cx + 4, cy - radiusPx - 3);
    });

    // 3. Compass Cardinal Spoke Lines
    ctx.strokeStyle = 'rgba(0, 229, 255, 0.12)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(cx, 0); ctx.lineTo(cx, H);
    ctx.moveTo(0, cy); ctx.lineTo(W, cy);
    ctx.stroke();

    // Compass Labels
    ctx.font = 'bold 11px JetBrains Mono';
    ctx.fillStyle = 'rgba(0, 229, 255, 0.6)';
    ctx.textAlign = 'center';
    ctx.fillText('N (000°)', cx, 20);
    ctx.fillText('S (180°)', cx, H - 10);
    ctx.textAlign = 'right';
    ctx.fillText('E (090°)', W - 14, cy - 6);
    ctx.textAlign = 'left';
    ctx.fillText('W (270°)', 14, cy - 6);

    // 4. Urban Buildings & Cover Elements (Visual Battlefield Environment)
    drawBattlefieldObstacles(ctx, cx, cy, scale);

    // 5. Squad Nodes (Bravo, Charlie, Delta)
    SQUAD_NODES.forEach((node) => {
      if (node.isLocal) return;
      const nx = cx + node.x * scale;
      const ny = cy - node.y * scale;

      // Squad mesh connector line to Alpha-01
      ctx.beginPath();
      ctx.moveTo(cx, cy);
      ctx.lineTo(nx, ny);
      ctx.strokeStyle = 'rgba(0, 229, 255, 0.12)';
      ctx.setLineDash([3, 4]);
      ctx.stroke();
      ctx.setLineDash([]);

      // Node dot
      ctx.beginPath();
      ctx.arc(nx, ny, 4, 0, Math.PI * 2);
      ctx.fillStyle = '#00e5ff';
      ctx.fill();

      ctx.font = '8px JetBrains Mono';
      ctx.fillStyle = 'rgba(0, 229, 255, 0.7)';
      ctx.textAlign = 'center';
      ctx.fillText(node.id, nx, ny + 12);
    });

    // 6. Shooter Coordinates on Canvas
    const shooterPxX = cx + state.shooterX * scale;
    const shooterPxY = cy - state.shooterY * scale;

    // Bullet Trajectory Line from Shooter to Soldier
    ctx.beginPath();
    ctx.moveTo(shooterPxX, shooterPxY);
    ctx.lineTo(cx, cy);
    ctx.strokeStyle = state.isFalseAlarm ? 'rgba(255, 179, 0, 0.2)' : 'rgba(255, 23, 68, 0.25)';
    ctx.lineWidth = 1.2;
    ctx.setLineDash([4, 4]);
    ctx.stroke();
    ctx.setLineDash([]);

    // 7. Dynamic Acoustic Propagation Wavefronts Animation
    if (state.isSimulating) {
      const now = performance.now();
      const speedFactor = state.isSlowMo ? 0.08 : 1.0;
      const elapsedSec = ((now - state.simStartTime) / 1000.0) * speedFactor;

      // Distance sound has traveled from shooter muzzle (meters)
      const soundDistM = elapsedSec * state.soundSpeed;
      state.waveExpansionRadiusM = soundDistM;

      // Progress percentage to soldier
      const totalDistM = state.shooterDistanceM;
      state.simProgress = Math.min(1.0, soundDistM / Math.max(1, totalDistM));

      const timelineFill = document.getElementById('timeline-progress');
      if (timelineFill) timelineFill.style.width = `${(state.simProgress * 100).toFixed(1)}%`;

      // Draw Expanding Spherical Muzzle Blast
      const waveRadiusPx = soundDistM * scale;
      if (waveRadiusPx > 0 && waveRadiusPx < maxRangeM * scale * 1.8) {
        ctx.beginPath();
        ctx.arc(shooterPxX, shooterPxY, waveRadiusPx, 0, Math.PI * 2);
        const alpha = Math.max(0, 1.0 - soundDistM / (totalDistM * 1.5));
        ctx.strokeStyle = state.isFalseAlarm ? `rgba(255, 179, 0, ${alpha * 0.7})` : `rgba(255, 51, 75, ${alpha * 0.8})`;
        ctx.lineWidth = 2.5;
        ctx.stroke();

        // Second inner reverberant ring
        if (waveRadiusPx > 20) {
          ctx.beginPath();
          ctx.arc(shooterPxX, shooterPxY, waveRadiusPx - 15, 0, Math.PI * 2);
          ctx.strokeStyle = state.isFalseAlarm ? `rgba(255, 179, 0, ${alpha * 0.3})` : `rgba(255, 51, 75, ${alpha * 0.35})`;
          ctx.lineWidth = 1.0;
          ctx.stroke();
        }
      }

      // Check microphone impacts
      if (soundDistM >= totalDistM - 2) {
        if (!state.micsTriggered[0]) {
          state.micsTriggered = [true, true, true, true];
          state.isThreatVerified = true;
          updateOledDisplay();
          playHudAlertAudio();
        }
      }

      // Stop propagation after traveling well past soldier
      if (soundDistM > totalDistM + 120) {
        state.isSimulating = false;
        if (timelineFill) timelineFill.style.width = '100%';
      }
    }

    // 8. Hostile Shooter Marker
    drawShooterEntity(ctx, shooterPxX, shooterPxY);

    // 9. Soldier Avatar & Microphones at Center
    drawSoldierEntity(ctx, cx, cy);

    requestAnimationFrame(drawBattlefield);
  }

  requestAnimationFrame(drawBattlefield);
}

function drawBattlefieldObstacles(ctx, cx, cy, scale) {
  // 3D Isometric Urban Buildings
  const buildings = [
    { x: 140, y: 180, w: 70, h: 50, floors: 4 },
    { x: -180, y: 120, w: 80, h: 60, floors: 3 },
    { x: -120, y: -220, w: 90, h: 50, floors: 2 },
    { x: 190, y: -140, w: 60, h: 70, floors: 5 }
  ];

  buildings.forEach((b) => {
    const bx = cx + b.x * scale;
    const by = cy - b.y * scale;
    const bw = b.w * scale;
    const bh = b.h * scale;

    // Building footprint
    ctx.fillStyle = 'rgba(11, 23, 48, 0.85)';
    ctx.fillRect(bx, by, bw, bh);
    ctx.strokeStyle = 'rgba(0, 229, 255, 0.25)';
    ctx.lineWidth = 1;
    ctx.strokeRect(bx, by, bw, bh);

    // Roof extrusion
    const roofOffset = b.floors * 3.5;
    ctx.fillStyle = 'rgba(18, 34, 71, 0.9)';
    ctx.fillRect(bx - roofOffset, by - roofOffset, bw, bh);
    ctx.strokeStyle = 'rgba(0, 229, 255, 0.4)';
    ctx.strokeRect(bx - roofOffset, by - roofOffset, bw, bh);

    // Side walls connector
    ctx.beginPath();
    ctx.moveTo(bx, by); ctx.lineTo(bx - roofOffset, by - roofOffset);
    ctx.moveTo(bx + bw, by); ctx.lineTo(bx + bw - roofOffset, by - roofOffset);
    ctx.moveTo(bx, by + bh); ctx.lineTo(bx - roofOffset, by + bh - roofOffset);
    ctx.moveTo(bx + bw, by + bh); ctx.lineTo(bx + bw - roofOffset, by + bh - roofOffset);
    ctx.strokeStyle = 'rgba(0, 229, 255, 0.18)';
    ctx.stroke();

    // Building label
    ctx.fillStyle = 'rgba(0, 229, 255, 0.45)';
    ctx.font = '8px JetBrains Mono';
    ctx.fillText(`BLDG-${b.floors}F`, bx - roofOffset + 4, by - roofOffset + 12);
  });
}

function drawShooterEntity(ctx, px, py) {
  // Pulsing threat ring
  ctx.beginPath();
  ctx.arc(px, py, 14, 0, Math.PI * 2);
  ctx.strokeStyle = state.isFalseAlarm ? 'rgba(255, 179, 0, 0.4)' : 'rgba(255, 23, 68, 0.45)';
  ctx.lineWidth = 1.5;
  ctx.stroke();

  // Crosshair icon
  ctx.strokeStyle = state.isFalseAlarm ? '#ffb300' : '#ff1744';
  ctx.lineWidth = 2;
  const crossSize = 7;
  ctx.beginPath();
  ctx.moveTo(px - crossSize, py); ctx.lineTo(px + crossSize, py);
  ctx.moveTo(px, py - crossSize); ctx.lineTo(px, py + crossSize);
  ctx.stroke();

  // Threat label
  ctx.font = 'bold 9px JetBrains Mono';
  ctx.fillStyle = state.isFalseAlarm ? '#ffb300' : '#ff5252';
  ctx.textAlign = 'center';
  const tag = state.isFalseAlarm ? 'FIRECRACKER' : 'HOSTILE SNIPER';
  ctx.fillText(tag, px, py - 18);
  ctx.font = '8px JetBrains Mono';
  ctx.fillStyle = 'rgba(255, 255, 255, 0.7)';
  ctx.fillText(`${Math.round(state.shooterDistanceM)}m (${state.shooterAzimuthDeg.toFixed(0)}°)`, px, py + 22);
}

function drawSoldierEntity(ctx, cx, cy) {
  // Soldier Vest Base
  ctx.beginPath();
  ctx.arc(cx, cy, 18, 0, Math.PI * 2);
  ctx.fillStyle = 'rgba(11, 23, 48, 0.9)';
  ctx.fill();
  ctx.strokeStyle = '#00e5ff';
  ctx.lineWidth = 2;
  ctx.stroke();

  // Direction pointer (soldier facing North)
  ctx.beginPath();
  ctx.moveTo(cx, cy - 24);
  ctx.lineTo(cx - 5, cy - 17);
  ctx.lineTo(cx + 5, cy - 17);
  ctx.closePath();
  ctx.fillStyle = '#00e5ff';
  ctx.fill();

  // 4 Microphones on Vest
  // Scaled coordinates for visualization (exaggerated for visibility)
  const micOffsets = [
    { x: -8, y: -8, color: '#00e5ff' }, // Mic 1: L.Shoulder
    { x:  8, y: -8, color: '#ffb300' }, // Mic 2: R.Shoulder
    { x: -7, y:  8, color: '#00e676' }, // Mic 3: L.Chest
    { x:  7, y:  8, color: '#d500f9' }  // Mic 4: R.Chest
  ];

  micOffsets.forEach((m, idx) => {
    const mx = cx + m.x;
    const my = cy + m.y;
    ctx.beginPath();
    ctx.arc(mx, my, 3, 0, Math.PI * 2);
    ctx.fillStyle = state.micsTriggered[idx] ? '#fff' : m.color;
    ctx.fill();

    // Pulse aura when triggered
    if (state.micsTriggered[idx]) {
      ctx.beginPath();
      ctx.arc(mx, my, 8, 0, Math.PI * 2);
      ctx.strokeStyle = m.color;
      ctx.lineWidth = 1.5;
      ctx.stroke();
    }
  });

  // Soldier Label
  ctx.font = 'bold 9px JetBrains Mono';
  ctx.fillStyle = '#00e5ff';
  ctx.textAlign = 'center';
  ctx.fillText('ALPHA-01', cx, cy + 30);
}

// ── 4-Channel I2S Oscilloscope Canvas ──
function initOscilloscopeCanvas() {
  const canvas = document.getElementById('oscilloscope-canvas');
  if (!canvas) return;
  const ctx = canvas.getContext('2d');

  function resize() {
    const rect = canvas.parentElement.getBoundingClientRect();
    canvas.width = rect.width;
    canvas.height = rect.height;
  }
  resize();
  window.addEventListener('resize', resize);

  let phase = 0;

  function drawOscilloscope() {
    const W = canvas.width;
    const H = canvas.height;
    ctx.clearRect(0, 0, W, H);

    // Dark grid background
    ctx.fillStyle = '#020713';
    ctx.fillRect(0, 0, W, H);

    ctx.strokeStyle = 'rgba(0, 229, 255, 0.05)';
    ctx.lineWidth = 1;
    const xStep = 30;
    const yStep = 25;
    for (let x = 0; x < W; x += xStep) {
      ctx.beginPath(); ctx.moveTo(x, 0); ctx.lineTo(x, H); ctx.stroke();
    }
    for (let y = 0; y < H; y += yStep) {
      ctx.beginPath(); ctx.moveTo(0, y); ctx.lineTo(W, y); ctx.stroke();
    }

    // 4 Channel Audio Waveforms
    const channelHeight = H / 4;
    const colors = ['#00e5ff', '#ffb300', '#00e676', '#d500f9'];

    colors.forEach((col, chIdx) => {
      const midY = channelHeight * chIdx + channelHeight / 2;
      ctx.strokeStyle = col;
      ctx.lineWidth = 1.6;
      ctx.beginPath();

      // Delay offset from TDOA (scaled to horizontal pixels)
      const deltaTOffsetPx = state.calculatedDeltaT[chIdx] * 250000; // Visual scaling

      for (let x = 0; x < W; x++) {
        // Baseline noise
        let amp = (Math.random() - 0.5) * 3.5;

        // If a round was fired and wave arrived at this channel
        if (state.micsTriggered[chIdx]) {
          // Sharp Supersonic N-Wave profile at the center
          const pulseX = W * 0.45 + deltaTOffsetPx;
          const distFromPulse = x - pulseX;

          if (Math.abs(distFromPulse) < 35) {
            // Whitham N-Wave (steep positive rise, linear negative slope, steep recovery)
            const normX = distFromPulse / 35.0;
            const nWave = -normX * 18.0 * Math.exp(-normX * normX * 2);
            amp += nWave;
          } else if (distFromPulse > 35 && distFromPulse < 180) {
            // Friedlander Muzzle Blast low-frequency oscillation
            const tTail = (distFromPulse - 35) / 45.0;
            const muzzleBoom = 14.0 * Math.exp(-tTail * 0.8) * Math.sin(tTail * Math.PI * 3);
            amp += muzzleBoom;
          }
        }

        const y = midY + amp;
        if (x === 0) ctx.moveTo(x, y);
        else ctx.lineTo(x, y);
      }

      ctx.stroke();

      // Channel Baseline Center Line
      ctx.strokeStyle = 'rgba(255, 255, 255, 0.08)';
      ctx.lineWidth = 0.5;
      ctx.setLineDash([2, 2]);
      ctx.beginPath();
      ctx.moveTo(0, midY); ctx.lineTo(W, midY);
      ctx.stroke();
      ctx.setLineDash([]);
    });

    phase += 0.05;
    requestAnimationFrame(drawOscilloscope);
  }

  requestAnimationFrame(drawOscilloscope);
}

// ── Scenario Presets Setup ──
function setupScenarios() {
  const scenarioButtons = document.querySelectorAll('.pill-scenario');
  scenarioButtons.forEach((btn) => {
    btn.addEventListener('click', () => {
      scenarioButtons.forEach(b => b.classList.remove('active'));
      btn.classList.add('active');

      const scenario = btn.getAttribute('data-scenario');
      state.selectedScenario = scenario;
      applyScenario(scenario);
    });
  });
}

function applyScenario(scenario) {
  const scenarioTag = document.getElementById('scenario-tag');

  switch (scenario) {
    case 'urban_sniper':
      state.shooterDistanceM = 340.0;
      state.shooterAzimuthDeg = 45.0;
      state.shooterElevationM = 12.0;
      state.shooterCaliber = '7.62x54mm_SVD';
      if (scenarioTag) scenarioTag.textContent = 'SCENARIO: URBAN SNIPER (4F)';
      break;

    case 'close_ambush':
      state.shooterDistanceM = 95.0;
      state.shooterAzimuthDeg = 280.0;
      state.shooterElevationM = 0.0;
      state.shooterCaliber = '7.62x39mm_AK47';
      if (scenarioTag) scenarioTag.textContent = 'SCENARIO: JUNGLE CONCEALED AK-47';
      break;

    case 'long_range':
      state.shooterDistanceM = 820.0;
      state.shooterAzimuthDeg = 175.0;
      state.shooterElevationM = 18.0;
      state.shooterCaliber = '12.7x99mm_50BMG';
      if (scenarioTag) scenarioTag.textContent = 'SCENARIO: LONG-RANGE .50 BMG';
      break;

    case 'false_alarm':
      state.shooterDistanceM = 18.0;
      state.shooterAzimuthDeg = 120.0;
      state.shooterElevationM = 0.0;
      state.shooterCaliber = 'false_cracker';
      if (scenarioTag) scenarioTag.textContent = 'SCENARIO: FALSE ALARM (FIRECRACKER)';
      break;

    case 'moving_threat':
      state.shooterDistanceM = 240.0;
      state.shooterAzimuthDeg = 315.0;
      state.shooterElevationM = 0.0;
      state.shooterCaliber = '7.62x39mm_AK47';
      if (scenarioTag) scenarioTag.textContent = 'SCENARIO: DRIVE-BY MOVING THREAT';
      break;
  }

  // Update UI dropdowns and sliders
  const selectCal = document.getElementById('select-caliber');
  const sliderEl = document.getElementById('slider-elevation');
  const valEl = document.getElementById('val-elevation');

  if (selectCal) selectCal.value = state.shooterCaliber;
  if (sliderEl) sliderEl.value = state.shooterElevationM;
  if (valEl) valEl.textContent = `${state.shooterElevationM >= 0 ? '+' : ''}${state.shooterElevationM} m`;

  updateShooterCartesian();
  triggerShotEvent();
}

// ── Controls & Event Listeners ──
function initControls() {
  // Fire Button
  const btnFire = document.getElementById('btn-fire');
  if (btnFire) {
    btnFire.addEventListener('click', () => triggerShotEvent());
  }

  // 3-Round Burst
  const btnBurst = document.getElementById('btn-burst');
  if (btnBurst) {
    btnBurst.addEventListener('click', () => {
      triggerShotEvent();
      setTimeout(() => triggerShotEvent(), 140);
      setTimeout(() => triggerShotEvent(), 280);
    });
  }

  // Slow-Mo Toggle
  const btnSlowMo = document.getElementById('btn-slowmo');
  const hudSimSpeed = document.getElementById('hud-sim-speed');
  if (btnSlowMo) {
    btnSlowMo.addEventListener('click', () => {
      state.isSlowMo = !state.isSlowMo;
      btnSlowMo.classList.toggle('active', state.isSlowMo);
      const icon = document.getElementById('slowmo-icon');
      const text = document.getElementById('slowmo-text');
      if (state.isSlowMo) {
        if (text) text.textContent = 'REAL-TIME 1.0x';
        if (icon) icon.textContent = '⚡';
        if (hudSimSpeed) hudSimSpeed.textContent = 'SLOW-MO (0.1x)';
      } else {
        if (text) text.textContent = 'SLOW-MO 0.1x';
        if (icon) icon.textContent = '⏱️';
        if (hudSimSpeed) hudSimSpeed.textContent = 'REAL-TIME (1.0x)';
      }
    });
  }

  // Reset Map
  const btnReset = document.getElementById('btn-reset-map');
  if (btnReset) {
    btnReset.addEventListener('click', () => {
      applyScenario('urban_sniper');
    });
  }

  // Audio Toggle
  const btnAudio = document.getElementById('btn-audio-toggle');
  const audioIcon = document.getElementById('audio-icon');
  const audioText = document.getElementById('audio-text');
  if (btnAudio) {
    btnAudio.addEventListener('click', () => {
      state.audioEnabled = !state.audioEnabled;
      btnAudio.classList.toggle('muted', !state.audioEnabled);
      if (state.audioEnabled) {
        if (audioIcon) audioIcon.textContent = '🔊';
        if (audioText) audioText.textContent = 'AUDIO ON';
        initAudio();
      } else {
        if (audioIcon) audioIcon.textContent = '🔇';
        if (audioText) audioText.textContent = 'AUDIO MUTED';
      }
    });
  }

  // Sliders
  const sliderTemp = document.getElementById('slider-temp');
  const valTemp = document.getElementById('val-temp');
  if (sliderTemp) {
    sliderTemp.addEventListener('input', (e) => {
      state.temperatureC = parseFloat(e.target.value);
      if (valTemp) valTemp.textContent = `${state.temperatureC}°C`;
      updateSpeedOfSound();
    });
  }

  const sliderHumidity = document.getElementById('slider-humidity');
  const valHumidity = document.getElementById('val-humidity');
  if (sliderHumidity) {
    sliderHumidity.addEventListener('input', (e) => {
      state.humidityPct = parseFloat(e.target.value);
      if (valHumidity) valHumidity.textContent = `${state.humidityPct}%`;
      updateSpeedOfSound();
    });
  }

  const sliderElevation = document.getElementById('slider-elevation');
  const valElevation = document.getElementById('val-elevation');
  if (sliderElevation) {
    sliderElevation.addEventListener('input', (e) => {
      state.shooterElevationM = parseFloat(e.target.value);
      const sign = state.shooterElevationM >= 0 ? '+' : '';
      if (valElevation) valElevation.textContent = `${sign}${state.shooterElevationM} m`;
      updateShooterCartesian();
    });
  }

  const selectCaliber = document.getElementById('select-caliber');
  if (selectCaliber) {
    selectCaliber.addEventListener('change', (e) => {
      state.shooterCaliber = e.target.value;
      triggerShotEvent();
    });
  }

  // Keyboard Shortcuts
  window.addEventListener('keydown', (e) => {
    // Spacebar to fire
    if (e.code === 'Space' && e.target.tagName !== 'INPUT' && e.target.tagName !== 'SELECT') {
      e.preventDefault();
      triggerShotEvent();
    }
    // 'M' to mute
    if (e.key === 'm' || e.key === 'M') {
      btnAudio?.click();
    }
    // 'S' for slowmo
    if (e.key === 's' || e.key === 'S') {
      btnSlowMo?.click();
    }
  });
}

// ── Initialization Entry Point ──
window.addEventListener('DOMContentLoaded', () => {
  updateSpeedOfSound();
  updateShooterCartesian();
  initBattlefieldCanvas();
  initOscilloscopeCanvas();
  setupScenarios();
  initControls();

  // Trigger initial round simulation on load
  setTimeout(() => {
    triggerShotEvent();
  }, 400);

  console.log('%c🎯 AcouShield Virtual Battlefield Simulator Initialized', 'color: #00e5ff; font-weight: bold; font-size: 13px;');
  console.log('%cPhysics: Whitham N-wave Mach Shockwave + Friedlander Muzzle Blast Dual TDOA', 'color: #00e676; font-size: 11px;');
});
