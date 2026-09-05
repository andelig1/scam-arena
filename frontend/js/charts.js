// ==================== Canvas 图表（零依赖） ====================

/** 折线图（成绩曲线） */
function drawLineChart(canvas, points, labels) {
  const ctx = canvas.getContext('2d');
  const dpr = window.devicePixelRatio || 1;
  const W = canvas.clientWidth, H = canvas.clientHeight;
  canvas.width = W * dpr; canvas.height = H * dpr;
  ctx.scale(dpr, dpr);
  ctx.clearRect(0, 0, W, H);

  const pad = {l: 34, r: 14, t: 14, b: 24};
  const iw = W - pad.l - pad.r, ih = H - pad.t - pad.b;
  if (!points.length) {
    ctx.fillStyle = '#9a9a9a'; ctx.font = '12px sans-serif'; ctx.textAlign = 'center';
    ctx.fillText('暂无数据', W / 2, H / 2);
    return;
  }
  const maxV = Math.max(100, ...points.map(p => p.score));
  const minV = Math.min(0, ...points.map(p => p.score));

  // 网格与 Y 轴
  ctx.strokeStyle = '#e5e5e5'; ctx.fillStyle = '#888'; ctx.font = '10px sans-serif'; ctx.textAlign = 'right';
  for (let i = 0; i <= 4; i++) {
    const y = pad.t + ih - (ih * i / 4);
    ctx.beginPath(); ctx.moveTo(pad.l, y); ctx.lineTo(W - pad.r, y); ctx.stroke();
    ctx.fillText(Math.round(maxV - (maxV - minV) * i / 4), pad.l - 6, y + 3);
  }

  // 折线
  const n = points.length;
  const x = i => pad.l + (n === 1 ? iw / 2 : iw * i / (n - 1));
  const y = v => pad.t + ih - ((v - minV) / (maxV - minV || 1)) * ih;

  ctx.strokeStyle = '#2e7cc4'; ctx.lineWidth = 2; ctx.lineJoin = 'round';
  ctx.beginPath();
  points.forEach((p, i) => { i ? ctx.lineTo(x(i), y(p.score)) : ctx.moveTo(x(0), y(p.score)); });
  ctx.stroke();

  // 数据点 + 分数
  ctx.fillStyle = '#d35400'; ctx.font = '10px sans-serif'; ctx.textAlign = 'center';
  points.forEach((p, i) => {
    ctx.beginPath(); ctx.arc(x(i), y(p.score), 3, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#555';
    ctx.fillText(String(p.score), x(i), y(p.score) - 8);
    ctx.fillStyle = '#d35400';
  });

  // X 轴标签（场景名截断）
  ctx.fillStyle = '#888'; ctx.font = '9px sans-serif';
  points.forEach((p, i) => {
    const label = (labels && labels[i]) ? labels[i] : ('#' + (i + 1));
    ctx.fillText(label.length > 6 ? label.slice(0, 6) + '…' : label, x(i), H - 8);
  });
}

/** 五边形雷达图（五维能力；数值不常驻防止与标签重叠，hover 顶点显示分数） */
function drawRadarChart(canvas, values, labels) {
  const ctx = canvas.getContext('2d');
  const dpr = window.devicePixelRatio || 1;
  const W = canvas.clientWidth, H = canvas.clientHeight;
  canvas.width = W * dpr; canvas.height = H * dpr;
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  ctx.clearRect(0, 0, W, H);

  const cx = W / 2, cy = H / 2 + 4, R = Math.min(W, H) / 2 - 34;
  const N = labels.length;
  const angle = i => -Math.PI / 2 + i * 2 * Math.PI / N;
  const pt = (i, r) => [cx + r * Math.cos(angle(i)), cy + r * Math.sin(angle(i))];

  // 数值顶点（供 hover）
  const poly = [];
  for (let i = 0; i < N; i++) poly.push(pt(i, R * Math.max(0.08, (values[i] || 0) / 100)));
  canvas.__radarPoints = poly;
  canvas.__radarLabels = labels;
  canvas.__radarValues = values;

  // 网格（5 层细线，外圈加深）
  ctx.lineWidth = 1;
  for (let ring = 1; ring <= 5; ring++) {
    const r = R * ring / 5;
    ctx.strokeStyle = ring === 5 ? '#c8d4e0' : '#e6ecf2';
    ctx.beginPath();
    for (let i = 0; i < N; i++) {
      const [px, py] = pt(i, r);
      i ? ctx.lineTo(px, py) : ctx.moveTo(px, py);
    }
    ctx.closePath();
    ctx.stroke();
  }
  // 轴线（虚线）
  ctx.setLineDash([3, 4]);
  ctx.strokeStyle = '#d5dde6';
  for (let i = 0; i < N; i++) {
    const [px, py] = pt(i, R);
    ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(px, py); ctx.stroke();
  }
  ctx.setLineDash([]);

  // 维度标签（轴末端外侧，跟随轴方向微调避免与图重叠）
  ctx.font = '12px "Microsoft YaHei",sans-serif';
  ctx.textBaseline = 'middle';
  for (let i = 0; i < N; i++) {
    const a = angle(i);
    const lx = cx + (R + 24) * Math.cos(a);
    const ly = cy + (R + 24) * Math.sin(a);
    ctx.fillStyle = '#4a5568';
    ctx.textAlign = 'center';
    ctx.fillText(labels[i], lx, ly);
  }

  // 数值多边形（渐变填充）
  const grad = ctx.createLinearGradient(cx, cy - R, cx, cy + R);
  grad.addColorStop(0, 'rgba(46,124,196,.38)');
  grad.addColorStop(1, 'rgba(46,124,196,.12)');
  ctx.beginPath();
  poly.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
  ctx.closePath();
  ctx.fillStyle = grad;
  ctx.fill();
  ctx.strokeStyle = '#2e7cc4';
  ctx.lineWidth = 2;
  ctx.stroke();

  // 顶点圆点（白底蓝边，hover 提示用）
  for (let i = 0; i < N; i++) {
    const [x, y] = poly[i];
    ctx.beginPath();
    ctx.arc(x, y, 3.5, 0, Math.PI * 2);
    ctx.fillStyle = '#fff';
    ctx.fill();
    ctx.strokeStyle = '#2e7cc4';
    ctx.lineWidth = 1.6;
    ctx.stroke();
  }
}

/** 雷达图 hover：鼠标靠近顶点显示 tooltip（维度名 + 分数） */
function bindRadarTooltip(canvas, values, labels) {
  let tip = document.querySelector('.chart-tip');
  if (!tip) {
    tip = document.createElement('div');
    tip.className = 'chart-tip';
    document.body.appendChild(tip);
  }
  const findVertex = (x, y) => {
    const pts = canvas.__radarPoints;
    if (!pts) return -1;
    for (let i = 0; i < pts.length; i++) {
      const dx = pts[i][0] - x, dy = pts[i][1] - y;
      if (dx * dx + dy * dy <= 121) return i; // 11px 半径内
    }
    return -1;
  };
  canvas.addEventListener('mousemove', (e) => {
    const rect = canvas.getBoundingClientRect();
    const idx = findVertex(e.clientX - rect.left, e.clientY - rect.top);
    if (idx >= 0) {
      tip.textContent = labels[idx] + '：' + Math.round(values[idx] || 0) + ' 分';
      tip.style.display = 'block';
      tip.style.left = Math.min(window.innerWidth - 140, e.clientX + 16) + 'px';
      tip.style.top = (e.clientY + 16) + 'px';
      canvas.style.cursor = 'pointer';
    } else {
      tip.style.display = 'none';
      canvas.style.cursor = 'default';
    }
  });
  canvas.addEventListener('mouseleave', () => {
    tip.style.display = 'none';
    canvas.style.cursor = 'default';
  });
}
