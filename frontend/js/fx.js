// ==================== 复古动效（零依赖） ====================

/** 星空粒子背景（缓慢漂移的复古星光） */
function initStarfield() {
  const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const canvas = document.createElement('canvas');
  canvas.id = 'fxStars';
  canvas.style.cssText = 'position:fixed;top:0;left:0;width:100%;height:100%;z-index:0;pointer-events:none';
  document.body.insertBefore(canvas, document.body.firstChild);
  const ctx = canvas.getContext('2d');
  const DPR = window.devicePixelRatio || 1;

  let stars = [];
  const MAX_STARS = 60;
  const resize = () => {
    canvas.width = innerWidth * DPR;
    canvas.height = innerHeight * DPR;
    ctx.setTransform(DPR, 0, 0, DPR, 0, 0);
    stars = [];
    for (let i = 0; i < MAX_STARS; i++) {
      stars.push({
        x: Math.random() * innerWidth,
        y: Math.random() * innerHeight,
        r: Math.random() * 1.6 + 0.4,
        speed: Math.random() * 0.25 + 0.05,
        alpha: Math.random() * 0.6 + 0.2,
        twinkle: Math.random() * Math.PI * 2,
      });
    }
  };
  resize();
  addEventListener('resize', resize);

  if (reduced) {
    // 系统关闭动效：画静态星空
    stars.forEach(s => {
      ctx.beginPath();
      ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(255,255,255,${s.alpha})`;
      ctx.fill();
    });
    return;
  }

  let last = performance.now();
  const tick = (now) => {
    const dt = Math.min(50, now - last);
    last = now;
    ctx.clearRect(0, 0, innerWidth, innerHeight);
    for (const s of stars) {
      s.y += s.speed * dt * 0.02;
      if (s.y > innerHeight + 4) { s.y = -4; s.x = Math.random() * innerWidth; }
      s.twinkle += 0.03;
      const a = s.alpha * (0.6 + 0.4 * Math.sin(s.twinkle));
      ctx.beginPath();
      ctx.arc(s.x, s.y, s.r, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(255,255,255,${Math.max(0.05, a)})`;
      ctx.fill();
    }
    requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}

/** 鼠标彩色拖尾（Y2K 复古） */
function initCursorTrail() {
  const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reduced) return;
  const dots = [];
  const N = 8;
  const COLORS = ['#ff6b6b', '#ffd93d', '#6bcB77', '#4d96ff', '#a29bfe'];
  for (let i = 0; i < N; i++) {
    const d = document.createElement('div');
    d.style.cssText = `position:fixed;width:7px;height:7px;border-radius:50%;background:${COLORS[i % COLORS.length]};
      pointer-events:none;z-index:9999;opacity:0;transition:opacity .3s`;
    document.body.appendChild(d);
    dots.push({el: d, x: -20, y: -20});
  }
  let idx = 0;
  addEventListener('mousemove', (e) => {
    const d = dots[idx];
    d.x = e.clientX;
    d.y = e.clientY;
    d.el.style.opacity = '0.75';
    idx = (idx + 1) % N;
  });
  // 拖尾：每个点跟随前一个点
  (function follow() {
    let px = -20, py = -20;
    dots.forEach((d, i) => {
      const nx = d.x, ny = d.y;
      if (i === 0) { d.x = px; d.y = py; }
      px = nx; py = ny;
    });
    dots.forEach(d => {
      d.el.style.left = (d.x - 3) + 'px';
      d.el.style.top = (d.y - 3) + 'px';
    });
    requestAnimationFrame(follow);
  })();
}

/** 金色粒子撒花（判断正确时） */
function confettiBurst(x, y) {
  const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reduced) return;
  const count = 14;
  for (let i = 0; i < count; i++) {
    const p = document.createElement('div');
    const size = 4 + Math.random() * 5;
    const angle = Math.random() * Math.PI * 2;
    const dist = 50 + Math.random() * 90;
    p.style.cssText = `position:fixed;left:${x}px;top:${y}px;width:${size}px;height:${size}px;
      background:${['#ffd700', '#ffa500', '#ffe66d'][i % 3]};border-radius:2px;pointer-events:none;z-index:9998;
      transition:transform .8s ease-out,opacity .8s ease-out`;
    document.body.appendChild(p);
    requestAnimationFrame(() => {
      p.style.transform = `translate(${Math.cos(angle) * dist}px,${Math.sin(angle) * dist}px) rotate(${Math.random() * 360}deg)`;
      p.style.opacity = '0';
    });
    setTimeout(() => p.remove(), 850);
  }
}

/** 数字滚动动画 */
function countUp(el, target, duration = 600) {
  const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reduced || !el) { if (el) el.textContent = target; return; }
  const start = performance.now();
  const from = 0;
  const step = (now) => {
    const t = Math.min(1, (now - start) / duration);
    const eased = 1 - Math.pow(1 - t, 3);
    el.textContent = Math.round(from + (target - from) * eased);
    if (t < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}
