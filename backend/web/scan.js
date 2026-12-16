'use strict';
/* Interactive "scan the building" effect for the login page.
   The building illustration (facade.svg) is drawn on a canvas; a lens follows the pointer,
   or visits each defect in turn when idle, and reveals crack, spalling and corrosion masks
   with detection frames. Decorative only: nothing here comes from the model. */
(function () {
  const TAU = Math.PI * 2;
  const VIEW = [40, 190, 600, 400];   // facade.svg viewBox
  // Defects drawn in facade.svg, in its own coordinates.
  const DEFECTS = [
    {type: 'crack', lines: [
      [[315, 288], [307, 297], [309, 303], [296, 313], [298, 319], [291, 325], [294, 332], [278, 349], [274, 363]],
      [[297, 318], [287, 321], [275, 315], [263, 318]],
      [[292, 332], [297, 340], [296, 348]]]},
    {type: 'spalling', pts: [[84, 418], [98, 409], [117, 412], [129, 406], [146, 414], [150, 429], [142, 441],
      [145, 454], [129, 462], [109, 458], [95, 464], [83, 454], [85, 440], [79, 428]]},
    {type: 'corrosion', ellipse: [472, 384, 20, 36]}
  ];
  for (const d of DEFECTS) {
    const pts = d.lines ? d.lines.flat() : d.pts ||
      [[d.ellipse[0] - d.ellipse[2], d.ellipse[1] - d.ellipse[3]], [d.ellipse[0] + d.ellipse[2], d.ellipse[1] + d.ellipse[3]]];
    const xs = pts.map(p => p[0]), ys = pts.map(p => p[1]);
    d.box = [Math.min(...xs), Math.min(...ys), Math.max(...xs), Math.max(...ys)];
    d.centre = [(d.box[0] + d.box[2]) / 2, (d.box[1] + d.box[3]) / 2];
  }

  function poly(g, pts, map, close) {
    g.beginPath();
    pts.forEach((p, i) => { const [x, y] = map(p); i ? g.lineTo(x, y) : g.moveTo(x, y); });
    if (close) g.closePath();
  }

  function frame(g, b, alpha, text) {
    const p = 8, x0 = b[0] - p, y0 = b[1] - p, x1 = b[2] + p, y1 = b[3] + p;
    const a = Math.min(18, (x1 - x0) / 4, (y1 - y0) / 4);
    g.globalAlpha = alpha; g.strokeStyle = '#eb8e18'; g.lineWidth = 3; g.lineCap = 'butt';
    for (const [sx, sy, dx, dy] of [[x0, y0, 1, 1], [x1, y0, -1, 1], [x0, y1, 1, -1], [x1, y1, -1, -1]]) {
      g.beginPath(); g.moveTo(sx, sy + dy * a); g.lineTo(sx, sy); g.lineTo(sx + dx * a, sy); g.stroke();
    }
    g.font = '600 12px ui-monospace,Menlo,Consolas,monospace';
    const tw = g.measureText(text).width + 16, ty = y0 - 26 < 4 ? y1 + 6 : y0 - 26;
    g.fillStyle = '#152c46';
    g.beginPath(); g.roundRect ? g.roundRect(x0, ty, tw, 21, 5) : g.rect(x0, ty, tw, 21); g.fill();
    g.fillStyle = '#fff'; g.fillText(text, x0 + 8, ty + 14.5);
    g.globalAlpha = 1;
  }

  window.mountScan = function (canvas, labels, src) {
    const g = canvas.getContext('2d');
    const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
    const img = new Image();
    let w = 0, h = 0, dpr = 1, s = 1, m = 14, art = null, seen = DEFECTS.map(() => 0);
    let target = null, lens = null, tilt = {x: 0, y: 0}, start = performance.now(), frameId = 0;

    function resize() {
      const rect = canvas.getBoundingClientRect();
      if (!rect.width || !img.complete || !img.naturalWidth) return;
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = rect.width; h = rect.height; m = Math.max(10, w * 0.02);
      canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
      s = Math.max((w + 2 * m) / VIEW[2], (h + 2 * m) / VIEW[3]);
      art = document.createElement('canvas');
      art.width = Math.round(VIEW[2] * s * dpr); art.height = Math.round(VIEW[3] * s * dpr);
      art.getContext('2d').drawImage(img, 0, 0, art.width, art.height);
      if (!lens) lens = {x: w * 0.5, y: h * 0.45};
      if (still || !frameId) { cancelAnimationFrame(frameId); frameId = requestAnimationFrame(draw); }
    }

    function draw(now) {
      frameId = 0;
      if (!canvas.isConnected) { observer.disconnect(); return; }
      if (!art) return;
      const t = (now - start) / 1000;
      const baseX = (w - VIEW[2] * s) / 2, baseY = (h - VIEW[3] * s) / 2;
      const map = ([x, y]) => [baseX + tilt.x + (x - VIEW[0]) * s, baseY + tilt.y + (y - VIEW[1]) * s];
      let goal = target;
      if (!goal) {
        // Idle: visit each defect in turn with a gentle drift.
        const d = DEFECTS[Math.floor(t / 2.6) % DEFECTS.length];
        const [cx, cy] = map(d.centre);
        goal = still ? {x: cx, y: cy} : {x: cx + Math.sin(t * 1.3) * 10, y: cy + Math.cos(t * 1.1) * 8};
      }
      const ease = still ? 1 : target ? 0.18 : 0.045;
      lens.x += (goal.x - lens.x) * ease; lens.y += (goal.y - lens.y) * ease;
      const tx = (lens.x / w - 0.5) * -m, ty = (lens.y / h - 0.5) * -m;
      tilt.x += (tx - tilt.x) * (still ? 1 : 0.08); tilt.y += (ty - tilt.y) * (still ? 1 : 0.08);
      const R = Math.max(58, Math.min(w, h) * 0.2);

      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.clearRect(0, 0, w, h);
      g.drawImage(art, baseX + tilt.x, baseY + tilt.y, VIEW[2] * s, VIEW[3] * s);

      // Inside the lens: tint, fine grid, defect masks and a sweep.
      g.save();
      g.beginPath(); g.arc(lens.x, lens.y, R, 0, TAU); g.clip();
      g.fillStyle = 'rgba(8,103,93,.12)'; g.fillRect(0, 0, w, h);
      g.strokeStyle = 'rgba(8,103,93,.2)'; g.lineWidth = 1;
      const step = 14, gx = ((baseX + tilt.x) % step), gy = ((baseY + tilt.y) % step);
      for (let x = gx; x < w; x += step) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, h); g.stroke(); }
      for (let y = gy; y < h; y += step) { g.beginPath(); g.moveTo(0, y); g.lineTo(w, y); g.stroke(); }
      for (const d of DEFECTS) {
        if (d.type === 'crack') {
          g.strokeStyle = 'rgba(19,196,163,.95)'; g.lineWidth = Math.max(3, 4 * s); g.lineCap = 'round'; g.lineJoin = 'round';
          for (const l of d.lines) { poly(g, l, map); g.stroke(); }
        } else if (d.type === 'spalling') {
          g.fillStyle = 'rgba(244,166,52,.62)'; poly(g, d.pts, map, true); g.fill();
        } else {
          const [cx, cy] = map(d.ellipse);
          g.fillStyle = 'rgba(139,60,196,.55)';
          g.beginPath(); g.ellipse(cx, cy, d.ellipse[2] * s, d.ellipse[3] * s, -0.5, 0, TAU); g.fill();
        }
      }
      if (!still && g.createConicGradient) {
        const sweep = g.createConicGradient((t * 1.6) % TAU, lens.x, lens.y);
        sweep.addColorStop(0, 'rgba(19,196,163,.26)'); sweep.addColorStop(0.12, 'rgba(19,196,163,0)'); sweep.addColorStop(1, 'rgba(19,196,163,0)');
        g.fillStyle = sweep; g.fillRect(lens.x - R, lens.y - R, R * 2, R * 2);
      }
      g.restore();

      // Lens ring, ticks and crosshair.
      g.strokeStyle = '#08675d'; g.lineWidth = 2;
      g.beginPath(); g.arc(lens.x, lens.y, R, 0, TAU); g.stroke();
      g.strokeStyle = 'rgba(8,103,93,.6)';
      for (let i = 0; i < 4; i++) {
        const a = i * Math.PI / 2;
        g.beginPath(); g.moveTo(lens.x + Math.cos(a) * (R - 8), lens.y + Math.sin(a) * (R - 8));
        g.lineTo(lens.x + Math.cos(a) * (R + 8), lens.y + Math.sin(a) * (R + 8)); g.stroke();
      }
      g.beginPath(); g.moveTo(lens.x - 6, lens.y); g.lineTo(lens.x + 6, lens.y);
      g.moveTo(lens.x, lens.y - 6); g.lineTo(lens.x, lens.y + 6); g.stroke();

      // Frames for defects the lens is over.
      DEFECTS.forEach((d, i) => {
        const [x0, y0] = map([d.box[0], d.box[1]]), [x1, y1] = map([d.box[2], d.box[3]]);
        const nx = Math.max(x0, Math.min(lens.x, x1)), ny = Math.max(y0, Math.min(lens.y, y1));
        const inside = Math.hypot(nx - lens.x, ny - lens.y) < R * 0.85;
        seen[i] += ((inside ? 1 : 0) - seen[i]) * (still ? 1 : 0.18);
        if (seen[i] > 0.2) frame(g, [x0, y0, x1, y1], seen[i], labels[d.type]);
      });

      if (!still) frameId = requestAnimationFrame(draw);
    }

    const point = e => {
      const rect = canvas.getBoundingClientRect();
      target = {x: e.clientX - rect.left, y: e.clientY - rect.top};
      if (still && !frameId) frameId = requestAnimationFrame(draw);
    };
    canvas.addEventListener('pointermove', point);
    canvas.addEventListener('pointerdown', point);
    canvas.addEventListener('pointerleave', () => {
      target = null;
      if (still && !frameId) frameId = requestAnimationFrame(draw);
    });
    const observer = new ResizeObserver(resize);
    observer.observe(canvas);
    img.onload = resize;
    img.src = src;
  };
})();

/* Interactive page background for the login page: a soft teal glow that
   follows the mouse. */
(function () {
  window.mountBackdrop = function (canvas) {
    const g = canvas.getContext('2d');
    let w = 0, h = 0, dpr = 1, pointer = null, glow = {x: 0, y: 0, a: 0}, frameId = 0;

    function resize() {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      w = innerWidth; h = innerHeight;
      canvas.width = Math.round(w * dpr); canvas.height = Math.round(h * dpr);
      if (!frameId) frameId = requestAnimationFrame(draw);
    }
    function draw(now) {
      frameId = 0;
      if (!canvas.isConnected) { removeEventListener('pointermove', move); removeEventListener('resize', resize); return; }
      if (pointer) { glow.x += (pointer.x - glow.x) * 0.15; glow.y += (pointer.y - glow.y) * 0.15; }
      glow.a += ((pointer ? 1 : 0) - glow.a) * 0.06;
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.clearRect(0, 0, w, h);
      if (glow.a > 0.01) {
        const rg = g.createRadialGradient(glow.x, glow.y, 0, glow.x, glow.y, 320);
        rg.addColorStop(0, `rgba(19,196,163,${0.24 * glow.a})`); rg.addColorStop(1, 'rgba(19,196,163,0)');
        g.fillStyle = rg; g.fillRect(glow.x - 320, glow.y - 320, 640, 640);
      }
      if (pointer || glow.a > 0.01) frameId = requestAnimationFrame(draw);
    }
    const move = e => {
      pointer = e.pointerType === 'mouse' ? {x: e.clientX, y: e.clientY} : null;
      if (pointer && glow.a < 0.01) { glow.x = pointer.x; glow.y = pointer.y; }
      if (!frameId) frameId = requestAnimationFrame(draw);
    };
    addEventListener('pointermove', move, {passive: true});
    document.addEventListener('mouseleave', () => { pointer = null; });
    addEventListener('resize', resize);
    resize();
  };
})();
