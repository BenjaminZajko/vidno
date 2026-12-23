'use strict';
{
  /* The film: scrolling turns the camera, flies into its lens and ends in the picture it makes.
     Everything is drawn from one number, S = scrolled screens, so it can be stopped or reversed anywhere. */
  const $ = (s) => document.querySelector(s);
  const root = new URL('.', document.currentScript.src).href;      // pictures are shared by both languages
  const T = document.documentElement.lang === 'en'
    ? { ticks: ['Kick-off', 'Half-time', 'Full time'], shown: 'goal in the demo' }
    : { ticks: ['Výkop', 'Polčas', 'Koniec'], shown: 'gól z ukážky' };
  const film = $('.film'), top = $('.top'), says = [...document.querySelectorAll('.say')];
  const camC = $('#cam'), pitchC = $('#pitch'), cam = camC.getContext('2d'), pitch = pitchC.getContext('2d', { alpha: false });
  const video = $('#play'), calm = matchMedia('(prefers-reduced-motion: reduce)');
  const small = matchMedia('(max-width: 760px)').matches;

  const M = window.VIDNO || {
    turn: 190, n: 216, far: 5.6, near: 2.55, pow: 1.25,          // the same camera move as in blender/camera.py
    box: [0.16, 0.2, 0.68, 0.8],                                  // part of the square render kept in the turn frames
    crop: null, fps: 25,
  };
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const ease = (t) => t * t * (3 - 2 * t);
  const mix = (a, b, t) => a + (b - a) * t;
  /* smooth path through [scroll, value] stops */
  const along = (stops, s) => {
    if (s <= stops[0][0]) return stops[0][1];
    for (let i = 1; i < stops.length; i++) {
      const [x1, v1] = stops[i], [x0, v0] = stops[i - 1];
      if (s <= x1) return mix(v0, v1, stops[i][2] ? (s - x0) / (x1 - x0) : ease((s - x0) / (x1 - x0)));
    }
    return stops[stops.length - 1][1];
  };

  const FRAME = [[0, 0], [1.05, 114], [1.65, 124, 1], [2.55, 186], [3.05, 189, 1], [3.75, 215]];
  const SIDE = [[0, .715], [.35, .715], [1.05, .30], [1.65, .30], [2.5, .70], [3.05, .70], [3.7, .5]];
  const DIVE = [3.75, 4.35], ZOOM = [5.2, 6.0], RIM = [4.35, 4.75];

  const paper = getComputedStyle(document.documentElement).getPropertyValue('--paper').trim();
  let vw = 0, vh = 0, dpr = 1, tall = false, S = 0, want = 0, last = 0, dirty = true, playing = false;

  function size() {
    vw = film.clientWidth; vh = $('.stage').clientHeight;
    dpr = Math.min(devicePixelRatio || 1, 2);
    tall = vw / vh < 1;
    for (const c of [camC, pitchC]) { c.width = Math.round(vw * dpr); c.height = Math.round(vh * dpr); }
    read(); S = want; dirty = true;
  }
  function read() { want = clamp(-film.getBoundingClientRect().top / vh, 0, film.offsetHeight / vh - 1); }

  /* ---- frames of the camera: a coarse set first, then the gaps ---- */
  const dir = root + (small ? 'cam/s/' : 'cam/l/'), imgs = new Array(M.n);
  const order = [0];
  for (const st of [16, 8, 4, 2, 1]) for (let i = 0; i < M.n; i += st) if (!order.includes(i)) order.push(i);
  let next = 0;
  function pull() {
    if (next >= order.length) return;
    const i = order[next++], im = new Image();
    im.decoding = 'async';
    im.onload = () => { imgs[i] = im; dirty = true; pull(); };
    im.onerror = pull;
    im.src = dir + String(i).padStart(3, '0') + '.webp';
  }
  function frame(i) {
    for (let d = 0; d < M.n; d++) { if (imgs[i - d]) return i - d; if (imgs[i + d]) return i + d; }
    return -1;
  }

  /* size of the lens in the square render, as a share of its side */
  const dist = (i) => i < M.turn ? M.far : M.far * Math.pow(M.near / M.far, Math.pow((i - M.turn + 1) / (M.n - M.turn), M.pow));
  const lens = (i) => 0.222 * (85 / 36) / (dist(i) - 0.395);

  function drawCam() {
    const g = cam;
    g.setTransform(1, 0, 0, 1, 0, 0);
    g.clearRect(0, 0, camC.width, camC.height);
    const dive = clamp((S - DIVE[0]) / (DIVE[1] - DIVE[0]));
    if (dive >= 1) return 0;
    const i = frame(Math.round(along(FRAME, S)));
    if (i < 0) return 0;
    const side = tall ? Math.min(vh * 0.80, vw * 1.62) : Math.min(vh * 1.26, vw * 0.98);
    const k = Math.exp(dive * dive * Math.log(Math.hypot(vw, vh) * 1.06 / 2 / (lens(M.n - 1) * side)));
    const sc = side * (dive > 0 ? k : 1);
    const go = ease(clamp((S - 3.05) / 0.65));
    const cx = vw * (tall ? 0.5 : along(SIDE, S));
    const cy = mix(tall ? vh - side * 0.36 : vh * 0.53, vh * 0.5, go);
    const b = i < M.turn ? M.box : [0, 0, 1, 1];
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.imageSmoothingQuality = 'high';
    g.globalAlpha = 1;
    if (S > 3.3) { g.fillStyle = paper; g.fillRect(0, 0, vw, vh); }     // hides the pitch around the camera
    g.drawImage(imgs[i], cx - sc / 2 + b[0] * sc, cy - sc / 2 + b[1] * sc, b[2] * sc, b[3] * sc);
    if (cy + sc / 2 < vh) {                       // the pole always reaches the bottom of the screen
      const im = imgs[i], h = im.naturalHeight;
      g.drawImage(im, 0, h - 2, im.naturalWidth, 1, cx - sc / 2 + b[0] * sc, cy + sc / 2 - 1, b[2] * sc, vh - cy - sc / 2 + 2);
    }
    /* the lens opens: cut a hole, the pitch is behind it */
    const open = clamp((S - 3.42) / 0.3);
    const r = lens(i) * sc * 0.985;
    if (open > 0) {
      g.globalCompositeOperation = 'destination-out';
      g.globalAlpha = ease(open);
      const s = g.createRadialGradient(cx, cy, r * 0.93, cx, cy, r);
      s.addColorStop(0, '#000'); s.addColorStop(1, 'rgba(0,0,0,0)');
      g.fillStyle = s;
      g.beginPath(); g.arc(cx, cy, r, 0, 7); g.fill();
      g.globalCompositeOperation = 'source-over';
      g.globalAlpha = 1;
    }
    return open > 0 ? { cx, cy, r } : 0;
  }

  /* ---- the pitch: one video holds the whole view (top half) and the picture of the virtual camera (bottom half) ---- */
  const poster = new Image();
  function drawPitch(hole) {
    const g = pitch, src = video.readyState >= 2 && !video.error ? video : poster;
    const w = src.videoWidth || src.naturalWidth, h2 = (src.videoHeight || src.naturalHeight) / 2;
    g.setTransform(1, 0, 0, 1, 0, 0);
    if (!w || !M.crop) { g.fillStyle = '#1d5a26'; g.fillRect(0, 0, pitchC.width, pitchC.height); return; }
    const t = src === video ? video.currentTime : 0;
    const f = clamp(t * M.fps, 0, M.crop.length - 1.001), a = M.crop[f | 0], b = M.crop[(f | 0) + 1];
    const c = src === video ? a.map((v, i) => mix(v, b[i], f % 1)) : a;        // centre x, y and width, shares of the image width
    const A = 9 / 16, z = ease(clamp((S - ZOOM[0]) / (ZOOM[1] - ZOOM[0])));
    const H = tall ? vh * 0.68 : vh, asp = vw / H;
    const w0 = Math.min(1, A * asp), w1 = tall ? c[2] * 1.02 : Math.min(c[2], c[2] * A * asp);
    const V = w0 * Math.pow(w1 / w0, z), vhh = V / asp;
    const x0 = tall ? c[0] : 0.5, y0 = A / 2;
    const u = (w0 - V) / Math.max(w0 - w1, 1e-6);                 // the centre moves together with the size
    const px = clamp(mix(x0, c[0], u), V / 2, 1 - V / 2), py = clamp(mix(y0, c[1], u), vhh / 2, Math.max(vhh / 2, A - vhh / 2));
    /* on a phone the picture sits higher; while it is inside the lens, keep the play in the middle of the lens */
    const off = tall ? (vh * .5 - H * .43) * (1 - ease(clamp((S - 3.85) / .45))) : 0;
    const k = vw / V, X = (x) => (x - px) * k + vw / 2, Y = (y) => (y - py) * k + H / 2 + off;
    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (off) { g.fillStyle = '#bccfea'; g.fillRect(0, 0, vw, off + 1); }
    g.imageSmoothingQuality = 'high';
    g.drawImage(src, 0, 0, w, h2, X(0), Y(0), k, k * A);
    const rim = ease(clamp((S - RIM[0]) / (RIM[1] - RIM[0])));
    const fx = X(c[0] - c[2] / 2), fy = Y(c[1] - c[2] * A / 2), fw = c[2] * k, fh = fw * A;
    if (rim > 0) {
      g.fillStyle = `rgba(6,26,12,${(tall ? mix(.24, .5, z) : .24) * rim})`;
      g.fillRect(0, 0, vw, H);
      g.globalAlpha = tall ? 1 : rim;
      g.drawImage(src, 0, h2, w, h2, fx, fy, fw, fh);
      g.globalAlpha = rim * (tall ? 1 : 1 - clamp((z - .8) / .2));
      g.strokeStyle = '#ff6a26'; g.lineWidth = mix(2.5, 4, z);
      g.strokeRect(fx, fy, fw, fh);
      g.globalAlpha = 1;
    }
    /* quiet ground for the text */
    const s = g.createLinearGradient(0, tall ? off + H * .86 : vh * .55, 0, tall ? off + H : vh);
    s.addColorStop(0, 'rgba(14,54,22,0)'); s.addColorStop(1, tall ? 'rgb(20,72,30)' : `rgba(10,42,18,${.72 * rim})`);
    g.fillStyle = s; g.fillRect(0, vh * .5, vw, vh);
    if (tall) { g.fillStyle = 'rgb(20,72,30)'; g.fillRect(0, off + H - 1, vw, vh); }
  }

  function say() {
    for (const e of says) {
      const a = +e.dataset.in, b = +e.dataset.out, o = Math.min(clamp((S - a) / .22), 1 - clamp((S - b) / .22));
      e.style.opacity = o;
      e.style.visibility = o > .01 ? 'visible' : 'hidden';
      e.style.transform = calm.matches ? '' : `translateY(${(S < a + .22 ? 1 - o : o - 1) * 26}px)`;
    }
  }

  function bar() {
    const past = film.getBoundingClientRect().bottom < 60;
    top.classList.toggle('light', !past && S > 4.2);
    top.classList.toggle('solid', past);
    top.classList.toggle('away', !past && S > 3.78 && S < 4.3);         // the black lens passes behind the menu
  }

  function play(on) {
    if (on === playing || calm.matches) return;
    playing = on;
    if (on) { if (S < 4.6) video.currentTime = 0; video.play().catch(() => { playing = false; }); } else video.pause();
  }

  let vt = -1, warm = false;
  function tick(now) {
    requestAnimationFrame(tick);
    const dt = Math.min((now - last) / 1000, .25); last = now;
    const to = want;
    if (Math.abs(to - S) > .0004) { S = calm.matches ? to : S + (to - S) * (1 - Math.exp(-dt / .085)); dirty = true; } else if (S !== to) { S = to; dirty = true; }
    const near = film.getBoundingClientRect().bottom > 0;
    const seen = near && S > 3.4;
    play(near && S > 2.5 && !document.hidden);        // starts before it is seen, so the flight stays smooth
    if (S > 3.2 && !warm) { warm = true; drawPitch(0); }
    if (seen && video.currentTime !== vt) { vt = video.currentTime; dirty = true; }
    bar();
    if (!dirty) return;
    dirty = false;
    if (near) {
      pitchC.style.visibility = seen ? 'visible' : 'hidden';
      const hole = drawCam();
      if (seen) drawPitch(hole);
      say();
    }
  }

  /* goals of the match, minute by minute as the program found them */
  const GOALS = [[29, 0, T.shown, -7], [32, 0, '', 7], [44, 0, '', -5], [52, 1], [63, 0, '', -5], [67, 0, '', 5]];
  $('.line').innerHTML = [0, 45, 90].map((m, i) => [m, T.ticks[i]]).map(([m, t]) => `<li class="tick" style="--m:${m}"><span>${t}</span></li>`).join('')
    + GOALS.map(([m, away, note, dx = 0]) => `<li class="goal${away ? ' away' : ''}" style="--m:${m};--dx:${dx}px"><i></i><b>${m}'</b>${note ? `<span>${note}</span>` : ''}</li>`).join('');

  const start = () => {
    addEventListener('scroll', read, { passive: true });
    addEventListener('resize', size);
    poster.onload = () => { dirty = true; };
    poster.src = root + 'img/gol.jpg';
    video.src = root + (small ? 'gol-s.mp4' : 'gol.mp4');
    size();
    for (let i = 0; i < 6; i++) pull();
    /* the video waits until the first frames are here */
    setTimeout(() => { video.preload = 'auto'; video.load(); }, 900);
    requestAnimationFrame(tick);
  };
  fetch(root + 'gol.json').then((r) => r.json()).then((c) => { M.crop = c; dirty = true; }).catch(() => {});
  start();
}
