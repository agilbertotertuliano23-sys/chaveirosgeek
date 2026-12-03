"use strict";

/* Motor de identidade pixelada com cores próprias por item + profundidade 3D real.
   - Extrai automaticamente a paleta real (cor dominante + secundária + sombra) de cada chaveiro.
   - Varredura de pixels 5x5 em dupla camada de profundidade (plano traseiro + plano frontal).
   - Partículas fluorescentes em espaço 3D (eixo Z com ordenação de profundidade, parallax e brilho).
   - Inclinação 3D interativa (tilt + translateZ + luz especular) nos cartões e no expositor.
   - Animações coreografadas de entrada das seções e textos. */
(() => {
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  if (reduceMotion.matches) return;

  document.documentElement.classList.add("js-anim");

  /* ---------- Glifos 5x5 exclusivos de Chaveiros Geek (contas de fusão + arcade) ---------- */
  const packGlyph = rows => {
    let bits = 0;
    for (let gy = 0; gy < 5; gy++) {
      for (let gx = 0; gx < 5; gx++) {
        if (rows[4 - gy][gx] === "#") bits |= 1 << ((4 - gx) + 5 * gy);
      }
    }
    return bits;
  };
  const GLIFOS_GEEK = [
    0,
    packGlyph([".....", "..#..", ".###.", "..#..", "....."]), // ponto central
    packGlyph([".....", ".###.", ".#.#.", ".###.", "....."]), // conta de fusão compacta
    packGlyph([".###.", "#...#", "#...#", "#...#", ".###."]), // conta de fusão aberta (aro)
    packGlyph(["..#..", "..#..", "#####", "..#..", "..#.."]), // brilho arcade 8-bit
    packGlyph([".#.#.", "#####", "#####", ".###.", "..#.."])  // coração pixel
  ];

  const fract = x => x - Math.floor(x);
  const h2 = (x, y) => fract(Math.sin(x * 127.1 + y * 311.7) * 43758.5453);
  const h3 = (x, y, z) => fract(Math.sin(x * 127.1 + y * 311.7 + z * 74.7) * 43758.5453);
  const ss = (a, b, t) => { const x = Math.min(1, Math.max(0, (t - a) / (b - a))); return x * x * (3 - 2 * x); };
  const c01 = v => Math.min(1, Math.max(0, v));
  const lum = c => c[0] * 0.299 + c[1] * 0.587 + c[2] * 0.114;

  function parseHex(h) {
    const s = h.slice(1);
    const full = s.length === 3 ? s.replace(/./g, "$&$&") : s;
    const n = parseInt(full, 16);
    return [(n >> 16 & 255) / 255, (n >> 8 & 255) / 255, (n & 255) / 255];
  }
  function rgbToHex(r, g, b) {
    return "#" + [r, g, b].map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, "0")).join("");
  }
  function rgbToHsv(r, g, b) {
    const max = Math.max(r, g, b), min = Math.min(r, g, b), d = max - min;
    let h = 0;
    if (d > 0) {
      if (max === r) h = ((g - b) / d + (g < b ? 6 : 0)) / 6;
      else if (max === g) h = ((b - r) / d + 2) / 6;
      else h = ((r - g) / d + 4) / 6;
    }
    return [h, max === 0 ? 0 : d / max, max];
  }
  function hsvToRgb(h, s, v) {
    const i = Math.floor(h * 6), f = h * 6 - i;
    const p = v * (1 - s), q = v * (1 - f * s), t = v * (1 - (1 - f) * s);
    let r, g, b;
    switch (i % 6) {
      case 0: r = v; g = t; b = p; break;
      case 1: r = q; g = v; b = p; break;
      case 2: r = p; g = v; b = t; break;
      case 3: r = p; g = q; b = v; break;
      case 4: r = t; g = p; b = v; break;
      default: r = v; g = p; b = q; break;
    }
    return [Math.round(r * 255), Math.round(g * 255), Math.round(b * 255)];
  }

  /* ---------- Paletas temáticas base (usadas em faixas e como fallback) ---------- */
  function buildPalette(fundoHex, tintaHex, quenteHex, bitColors) {
    const f = parseHex(fundoHex).map(v => Math.round(v * 255));
    const t = parseHex(tintaHex).map(v => Math.round(v * 255));
    const q = parseHex(quenteHex).map(v => Math.round(v * 255));
    const mid = t.map((v, k) => Math.round(f[k] * 0.45 + v * 0.55));
    return {
      fundo: fundoHex,
      tinta: tintaHex,
      quente: quenteHex,
      glow: `rgba(${t[0]}, ${t[1]}, ${t[2]}, 0.46)`,
      ramp: [[0, f], [0.34, mid], [0.64, t], [0.85, q], [1, [255, 255, 255]]],
      bits: bitColors || [tintaHex, quenteHex, "#ffffff"]
    };
  }

  const PALETAS = {
    arcade: buildPalette("#0d061c", "#9b6cff", "#c0ef51", ["#c0ef51", "#b5a7f0", "#8d5dff"]),
    expositor: buildPalette("#120906", "#e96a2f", "#ffcf70", ["#e96a2f", "#ffbe4d", "#ff9767"]),
    agua: buildPalette("#0b1726", "#42c3f6", "#c0ef51", ["#42c3f6", "#c0ef51", "#ffe2a7"])
  };

  /* ---------- Extração automática de paleta real por chaveiro ---------- */
  const paletteCache = new Map();
  const sampleCanvas = document.createElement("canvas");
  sampleCanvas.width = 28;
  sampleCanvas.height = 28;
  const sampleCtx = sampleCanvas.getContext("2d", { willReadFrequently: true });

  function extractFromImage(img, fallback = PALETAS.arcade) {
    if (!img || !img.complete || img.naturalWidth === 0) return null;
    const key = img.currentSrc || img.src;
    if (paletteCache.has(key)) return paletteCache.get(key);

    try {
      sampleCtx.clearRect(0, 0, 28, 28);
      sampleCtx.drawImage(img, 0, 0, 28, 28);
      const data = sampleCtx.getImageData(0, 0, 28, 28).data;

      const BINS = 24;
      const weights = new Float32Array(BINS);
      const sumH = new Float32Array(BINS);
      const sumS = new Float32Array(BINS);
      const sumV = new Float32Array(BINS);

      for (let i = 0; i < data.length; i += 4) {
        const a = data[i + 3];
        if (a < 100) continue;
        const r = data[i] / 255, g = data[i + 1] / 255, b = data[i + 2] / 255;
        const [h, s, v] = rgbToHsv(r, g, b);
        if (v < 0.14 || s < 0.18) continue;
        const bin = Math.floor(h * BINS) % BINS;
        const w = (s * s) * (0.35 + 0.65 * v) * (a / 255);
        weights[bin] += w;
        sumH[bin] += h * w;
        sumS[bin] += s * w;
        sumV[bin] += v * w;
      }

      // Encontra a cor dominante mais viva do chaveiro
      let bestBin = -1, bestW = 0;
      for (let b = 0; b < BINS; b++) {
        if (weights[b] > bestW) { bestW = weights[b]; bestBin = b; }
      }
      if (bestBin < 0 || bestW < 0.12) {
        paletteCache.set(key, fallback);
        return fallback;
      }

      const h1 = sumH[bestBin] / bestW;
      const s1 = Math.max(0.68, Math.min(0.96, sumS[bestBin] / bestW * 1.15));
      const v1 = Math.max(0.84, Math.min(1.0, sumV[bestBin] / bestW * 1.18));

      // Busca uma segunda cor marcante distante no círculo cromático (>= 3 bins)
      let secondBin = -1, secondW = 0;
      for (let b = 0; b < BINS; b++) {
        const dist = Math.min(Math.abs(b - bestBin), BINS - Math.abs(b - bestBin));
        if (dist >= 3 && weights[b] > secondW) {
          secondW = weights[b];
          secondBin = b;
        }
      }

      let h2v, s2, v2;
      if (secondBin >= 0 && secondW > bestW * 0.12) {
        h2v = sumH[secondBin] / secondW;
        s2 = Math.max(0.62, Math.min(0.95, sumS[secondBin] / secondW * 1.12));
        v2 = Math.max(0.9, Math.min(1.0, sumV[secondBin] / secondW * 1.2));
      } else {
        // Complemento luminoso harmonizado para peças monocromáticas
        h2v = (h1 + 0.11) % 1;
        s2 = Math.max(0.45, s1 * 0.72);
        v2 = 1.0;
      }

      const primary = hsvToRgb(h1, s1, v1);
      const secondary = hsvToRgb(h2v, s2, v2);
      const darkBase = hsvToRgb(h1, Math.min(0.8, s1), 0.11);

      const pal = buildPalette(
        rgbToHex(...darkBase),
        rgbToHex(...primary),
        rgbToHex(...secondary)
      );
      paletteCache.set(key, pal);
      return pal;
    } catch {
      return fallback;
    }
  }

  function resolvePaletteForImage(img, fallback, onReady) {
    if (!img) { onReady(fallback); return; }
    const tryExtract = () => {
      const pal = extractFromImage(img, fallback);
      if (pal) onReady(pal);
    };
    if (img.complete && img.naturalWidth > 0) tryExtract();
    else img.addEventListener("load", tryExtract, { once: true });
  }

  function applyPaletteVars(el, pal) {
    if (!el || !pal) return;
    el.style.setProperty("--item-accent", pal.tinta);
    el.style.setProperty("--item-accent2", pal.quente);
    el.style.setProperty("--item-glow", pal.glow);
  }

  function resolvePaletteObj(palOrKey) {
    if (!palOrKey) return PALETAS.arcade;
    if (typeof palOrKey === "string") return PALETAS[palOrKey] || PALETAS.arcade;
    return palOrKey;
  }

  function corCalor(ramp, h) {
    for (let i = 1; i < ramp.length; i++) {
      if (h <= ramp[i][0]) {
        const [k0, a] = ramp[i - 1], [k1, b] = ramp[i];
        const t = (h - k0) / (k1 - k0);
        return "rgb(" +
          Math.round(a[0] + (b[0] - a[0]) * t) + "," +
          Math.round(a[1] + (b[1] - a[1]) * t) + "," +
          Math.round(a[2] + (b[2] - a[2]) * t) + ")";
      }
    }
    return "rgb(255,255,255)";
  }

  /* ---------- Palco 3D global de contas/quadrados fluorescentes (com eixo Z real) ---------- */
  const sparkCanvas = document.createElement("canvas");
  sparkCanvas.className = "px-spark-stage";
  sparkCanvas.setAttribute("aria-hidden", "true");
  document.body.append(sparkCanvas);
  const sctx = sparkCanvas.getContext("2d");
  const particles = [];
  const MAX_PARTICLES = 180;
  let sw = 0, sh = 0, sdpr = 1, sparkDirty = false;

  function resizeSparks() {
    sdpr = Math.min(window.devicePixelRatio || 1, 1.5);
    sw = window.innerWidth;
    sh = window.innerHeight;
    sparkCanvas.width = Math.round(sw * sdpr);
    sparkCanvas.height = Math.round(sh * sdpr);
  }
  resizeSparks();
  window.addEventListener("resize", resizeSparks, { passive: true });

  function emitSparks(x, y, dir, count, palOrKey = "arcade", spreadY = 120) {
    if (document.hidden || reduceMotion.matches) return;
    const pal = resolvePaletteObj(palOrKey);
    const ramp = pal.ramp;
    for (let i = 0; i < count && particles.length < MAX_PARTICLES; i++) {
      const r = Math.random();
      // Distribuição em 3 planos de profundidade Z: fundo (0.38..0.75), meio (0.75..1.18), frente (1.18..1.72)
      const layerRoll = Math.random();
      const z = layerRoll < 0.30 ? 0.38 + Math.random() * 0.36
              : layerRoll < 0.74 ? 0.76 + Math.random() * 0.42
              : 1.20 + Math.random() * 0.52;
      const vz = (z > 1.0 ? 0.28 : -0.14) + (Math.random() - 0.35) * 0.42;
      particles.push({
        x, y, z, vz,
        px: x, py: y,
        vx: (dir * (30 + Math.random() * 165) + (dir === 0 ? (Math.random() - 0.5) * 165 : 0)) * (0.55 + z * 0.55),
        vy: ((Math.random() - 0.64) * spreadY) * (0.6 + z * 0.45),
        s: 4 + r * r * 14,
        rot: (Math.random() - 0.5) * 0.5,
        vrot: (Math.random() - 0.5) * 1.4,
        ph: Math.random() * 6.28,
        sp: 3.2 + Math.random() * 6.8,
        idade: 0,
        vida: (0.68 + Math.random() * 1.15) * (0.85 + 0.25 * (1 / Math.max(0.5, z))),
        bead: Math.random() < 0.42, // contas de fusão vazadas + pixels sólidos
        ramp
      });
    }
    wakeLoop();
  }

  function stepSparks(t, dt) {
    if (!particles.length) {
      if (sparkDirty) {
        sctx.setTransform(1, 0, 0, 1, 0, 0);
        sctx.clearRect(0, 0, sparkCanvas.width, sparkCanvas.height);
        sparkDirty = false;
      }
      return false;
    }
    sctx.setTransform(sdpr, 0, 0, sdpr, 0, 0);
    sctx.clearRect(0, 0, sw, sh);
    const freio = Math.pow(0.24, dt);

    // Atualiza física 3D e remove partículas mortas
    for (let i = particles.length - 1; i >= 0; i--) {
      const p = particles[i];
      p.idade += dt;
      if (p.idade >= p.vida || p.y < -60 || p.x < -60 || p.x > sw + 60 || p.y > sh + 60 || p.z < 0.2) {
        particles.splice(i, 1);
        continue;
      }
      p.px = p.x;
      p.py = p.y;
      p.vx *= freio;
      p.vy = p.vy * freio - (22 + 16 * p.z) * dt;
      p.vz *= Math.pow(0.45, dt);
      p.x += p.vx * dt;
      p.y += p.vy * dt;
      p.z = Math.max(0.24, Math.min(2.15, p.z + p.vz * dt));
      p.rot += p.vrot * dt * 0.5;
    }

    // Ordenação back-to-front por profundidade Z (os mais próximos passam na frente!)
    particles.sort((a, b) => a.z - b.z);

    for (let i = 0; i < particles.length; i++) {
      const p = particles[i];
      const resta = p.vida - p.idade;
      const novo = 1 - p.idade / p.vida;
      const base = Math.pow(0.5 + 0.5 * Math.sin(t * p.sp + p.ph), 1.2);
      const estalo = Math.sin(t * 5 + p.ph * 3) > 0.985 ? 0.5 : 0;
      // Profundidade modula o calor: partículas mais próximas brilham mais intensamente
      const depthHeat = c01((p.z - 0.35) / 1.35);
      const calor = Math.min(1, base * 0.62 + novo * novo * 0.44 + depthHeat * 0.24 + estalo);
      const vivo = Math.min(1, p.idade / 0.08, resta / 0.28);
      const s = p.s * p.z * vivo * (0.76 + calor * 0.4);
      const jit = p.s * 0.05 * p.z * (0.3 + calor);
      const cor = corCalor(p.ramp, Math.min(0.96, calor * (0.78 + 0.34 * depthHeat)));
      const alpha = c01((0.36 + 0.64 * depthHeat) * vivo);

      const drawX = p.x + Math.sin(t * 9 + p.ph) * jit;
      const drawY = p.y + Math.cos(t * 8 + p.ph * 2) * jit;

      // Rastro sutil de profundidade nas contas em primeiro plano (z > 1.15)
      if (p.z > 1.15 && vivo > 0.25) {
        sctx.save();
        sctx.globalAlpha = alpha * 0.26;
        sctx.translate(p.px, p.py);
        sctx.rotate(p.rot);
        sctx.fillStyle = cor;
        sctx.fillRect(-s * 0.42, -s * 0.42, s * 0.84, s * 0.84);
        sctx.restore();
      }

      sctx.save();
      sctx.globalAlpha = alpha;
      sctx.translate(drawX, drawY);
      sctx.rotate(p.rot);
      if (calor > 0.36) {
        sctx.shadowColor = cor;
        sctx.shadowBlur = s * (1.1 + 0.9 * depthHeat) * calor * sdpr;
      }
      if (p.bead && s >= 6) {
        sctx.strokeStyle = cor;
        sctx.lineWidth = Math.max(1.8, s * 0.27);
        sctx.strokeRect(-s / 2, -s / 2, s, s);
      } else {
        sctx.fillStyle = cor;
        sctx.fillRect(-s / 2, -s / 2, s, s);
      }
      sctx.restore();
    }
    sparkDirty = true;
    return true;
  }

  /* ---------- Motor de varredura de pixels 5x5 em dupla camada de profundidade ---------- */
  const SWEEP_DEFAULTS = {
    gp: 2,
    duration: 0.86,
    band: 0.34,
    softness: 0.5,
    turbulence: 0.62,
    trail: 0.68,
    flicker: 0.28,
    density: 0.88,
    contrast: 1.22,
    fade: 0.56,
    tint: 0.82,
    sparks: true,
    sparkRate: 0.56,
    depthEcho: true
  };
  const CEL = 5 + 2;

  const activeSweeps = new Set();

  function createSweep(host, options = {}) {
    const cfg = { ...SWEEP_DEFAULTS, ...options };
    let pal = resolvePaletteObj(cfg.palette);
    let bg = parseHex(pal.fundo), tinta = parseHex(pal.tinta), quenteCor = parseHex(pal.quente);
    let bgLum = lum(bg);
    let bgCss = "rgb(" + bg.map(v => Math.round(v * 255)).join(",") + ")";
    let echoCss = pal.tinta;

    if (getComputedStyle(host).position === "static") host.classList.add("px-sweep-host");
    let canvas = host.querySelector(":scope > .px-sweep-cv");
    if (!canvas) {
      canvas = document.createElement("canvas");
      canvas.className = "px-sweep-cv";
      canvas.setAttribute("aria-hidden", "true");
      host.append(canvas);
    }
    const ctx = canvas.getContext("2d");

    let cw = 0, ch = 0, cols = 0, rows = 0, medida = "";
    let seed = null, pres = null, amt = null, cor = null, corEcho = null;
    let t0 = -1, dir = 1, frente = -1;

    function applyPaletteInternal(newPalOrKey) {
      pal = resolvePaletteObj(newPalOrKey);
      bg = parseHex(pal.fundo);
      tinta = parseHex(pal.tinta);
      quenteCor = parseHex(pal.quente);
      bgLum = lum(bg);
      bgCss = "rgb(" + bg.map(v => Math.round(v * 255)).join(",") + ")";
      echoCss = pal.tinta;
    }

    function buildField(imgEl) {
      const n = cols * rows;
      seed = new Float32Array(n);
      pres = new Float32Array(n);
      amt = new Float32Array(n);
      cor = new Array(n);
      corEcho = new Array(n);

      let px = null;
      if (imgEl && imgEl.complete && imgEl.naturalWidth > 0) {
        try {
          const sample = document.createElement("canvas");
          sample.width = cols;
          sample.height = rows;
          const sc = sample.getContext("2d");
          sc.drawImage(imgEl, 0, 0, cols, rows);
          px = sc.getImageData(0, 0, cols, rows).data;
        } catch {
          px = null;
        }
      }

      for (let y = 0; y < rows; y++) {
        for (let x = 0; x < cols; x++) {
          const i = y * cols + x;
          seed[i] = (h2(Math.floor(y * 0.55), 19.7) - 0.5) * 0.85 + (h2(x * 0.37 + 3.1, y * 0.37 + 3.1) - 0.5) * 0.42;
          const keep = h2(x + 11.3, y + 11.3) < cfg.density ? 1 : 0;
          const nivel = 0.72 + 0.28 * h2(x * 0.91 + 7.7, y * 0.91 + 7.7);

          if (px) {
            const j = i * 4;
            const al = px[j + 3] / 255;
            const rgb = [0, 1, 2].map(k => bg[k] + (px[j + k] / 255 - bg[k]) * al);
            const ink = Math.abs(lum(rgb) - bgLum);
            pres[i] = (0.28 + 0.72 * ss(0.03, 0.14, ink)) * keep;
            const t = c01(ink / 0.36);
            const q = c01((t - 0.48) * cfg.contrast + 0.5);
            amt[i] = q;
            const quente = c01(q * q * nivel * 1.15);
            cor[i] = "rgb(" + [0, 1, 2].map(k => {
              const conteudo = c01(bg[k] + (rgb[k] - bg[k]) / Math.max(ink, 0.22));
              const g = (conteudo + (tinta[k] - conteudo) * cfg.tint) * nivel;
              return Math.round(c01(g + (quenteCor[k] - g) * quente) * 255);
            }).join(",") + ")";
            corEcho[i] = "rgb(" + [0, 1, 2].map(k => Math.round(c01(tinta[k] * 0.58 + bg[k] * 0.42) * 255)).join(",") + ")";
          } else {
            const wave = 0.5 + 0.5 * Math.sin(x * 0.42 + y * 0.75);
            const q = c01(0.28 + 0.72 * h2(x * 1.3 + 4.1, y * 1.7 + 2.3) * (0.65 + 0.35 * wave));
            pres[i] = (0.55 + 0.45 * wave) * keep;
            amt[i] = q;
            const quente = c01(q * q * nivel * 1.2);
            cor[i] = "rgb(" + [0, 1, 2].map(k => {
              const g = tinta[k] * nivel;
              return Math.round(c01(g + (quenteCor[k] - g) * quente) * 255);
            }).join(",") + ")";
            corEcho[i] = echoCss;
          }
        }
      }
    }

    function ensureSize(forceSample = false) {
      const rect = host.getBoundingClientRect();
      const W = Math.round(rect.width), H = Math.round(rect.height);
      if (W < 8 || H < 8) return false;
      const m = W + "x" + H;
      if (m !== medida || forceSample) {
        medida = m;
        cw = Math.max(12, Math.round(W / cfg.gp));
        ch = Math.max(10, Math.round(H / cfg.gp));
        cols = Math.ceil(cw / CEL);
        rows = Math.ceil(ch / CEL);
        canvas.width = cw;
        canvas.height = ch;
        const img = typeof cfg.getImage === "function" ? cfg.getImage() : host.querySelector("img");
        buildField(img);
      }
      return true;
    }

    const sweep = {
      get running() { return t0 >= 0; },
      setPalette(newPalOrKey) {
        applyPaletteInternal(newPalOrKey);
        medida = ""; // força reamostragem com as novas cores na próxima varredura
      },
      start(direction = 1, { force = false, resample = false, palette } = {}) {
        if (document.hidden || reduceMotion.matches) return false;
        if (palette) applyPaletteInternal(palette);
        if (!force && t0 >= 0) return false;
        if (!ensureSize(resample || Boolean(palette))) return false;
        dir = direction < 0 ? -1 : 1;
        t0 = performance.now();
        frente = -1;
        activeSweeps.add(sweep);
        wakeLoop();
        return true;
      },
      stop() {
        t0 = -1;
        frente = -1;
        activeSweeps.delete(sweep);
        ctx.clearRect(0, 0, cw, ch);
      },
      step(agora) {
        if (t0 < 0) return false;
        const p = (agora - t0) / 1000 / cfg.duration;
        if (p >= 1) {
          this.stop();
          return false;
        }
        const band = cfg.band, pena = cfg.softness * band, fim = band + cfg.trail * band;
        const cabeca = p * (1 + band * (1 + cfg.trail) + cfg.turbulence * band);
        const meio = cabeca - band * 0.3;
        frente = meio < 0 || meio > 1 ? -1 : (dir < 0 ? 1 - meio : meio);

        const tf = Math.floor(agora / 1000 * 18);
        const tc = Math.floor(agora / 1000 * 15) + 0.5;
        ctx.clearRect(0, 0, cw, ch);

        for (let y = 0; y < rows; y++) {
          for (let x = 0; x < cols; x++) {
            const i = y * cols + x;
            let eixo = (x + 0.5) * CEL / cw;
            if (dir < 0) eixo = 1 - eixo;
            const atras = cabeca - (eixo + seed[i] * cfg.turbulence * band);
            if (atras <= 0 || atras >= fim) continue;
            const env = ss(0, pena, atras) * (1 - ss(band, fim, atras));
            if (env < 0.006) continue;

            const x0 = x * CEL, y0 = y * CEL;
            if (cfg.fade > 0) {
              ctx.globalAlpha = cfg.fade * env;
              ctx.fillStyle = bgCss;
              ctx.fillRect(x0, y0, CEL, CEL);
            }
            let forca = env * pres[i];
            if (h3(x, y, tf) < 0.4) forca *= 1 - cfg.flicker;
            if (forca < 0.025) continue;

            const escolhido = c01(amt[i] + (h3(x, y, tc) - 0.5) * 0.28);
            const bits = GLIFOS_GEEK[Math.min(Math.floor(escolhido * GLIFOS_GEEK.length), GLIFOS_GEEK.length - 1)];
            if (!bits) continue;

            // Plano traseiro deslocado (profundidade 3D / extrusão sutil atrás do glifo principal)
            if (cfg.depthEcho && forca > 0.16) {
              const ox = dir > 0 ? -2 : 2;
              ctx.globalAlpha = forca * 0.34;
              ctx.fillStyle = corEcho[i];
              for (let gy = 0; gy < 5; gy++) {
                for (let gx = 0; gx < 5; gx++) {
                  if ((bits >> ((4 - gx) + 5 * gy)) & 1) {
                    ctx.fillRect(x0 + 1 + gx + ox, y0 + 1 + (4 - gy) + 2, 1, 1);
                  }
                }
              }
            }

            // Plano frontal luminoso na paleta do item
            ctx.globalAlpha = forca;
            ctx.fillStyle = cor[i];
            for (let gy = 0; gy < 5; gy++) {
              for (let gx = 0; gx < 5; gx++) {
                if ((bits >> ((4 - gx) + 5 * gy)) & 1) {
                  ctx.fillRect(x0 + 1 + gx, y0 + 1 + (4 - gy), 1, 1);
                }
              }
            }
          }
        }
        ctx.globalAlpha = 1;

        if (cfg.sparks && frente >= 0 && Math.random() < cfg.sparkRate) {
          const rect = host.getBoundingClientRect();
          if (rect.bottom > 0 && rect.top < sh) {
            const sx = rect.left + frente * rect.width;
            const sy = rect.top + (0.12 + Math.random() * 0.76) * rect.height;
            emitSparks(sx, sy, dir, 1, pal, Math.min(150, rect.height * 0.95));
          }
        }
        return true;
      }
    };
    return sweep;
  }

  /* ---------- Inclinação 3D interativa (tilt + luz especular + sombra oposta) ---------- */
  function attachTilt3D(el, maxDeg = 10) {
    if (!el || el.dataset.tiltBound) return;
    el.dataset.tiltBound = "1";
    el.addEventListener("pointermove", e => {
      if (e.pointerType !== "mouse") return;
      const r = el.getBoundingClientRect();
      if (!r.width || !r.height) return;
      const nx = (e.clientX - r.left) / r.width;
      const ny = (e.clientY - r.top) / r.height;
      const rx = (0.5 - ny) * (maxDeg * 2);
      const ry = (nx - 0.5) * (maxDeg * 2);
      el.classList.add("is-tilting");
      el.style.setProperty("--rx", rx.toFixed(2) + "deg");
      el.style.setProperty("--ry", ry.toFixed(2) + "deg");
      el.style.setProperty("--mx", (nx * 100).toFixed(1) + "%");
      el.style.setProperty("--my", (ny * 100).toFixed(1) + "%");
      el.style.setProperty("--sx", ((0.5 - nx) * 20).toFixed(1) + "px");
      el.style.setProperty("--sy", (10 + (0.5 - ny) * 14).toFixed(1) + "px");
    }, { passive: true });
    el.addEventListener("pointerleave", () => {
      el.classList.remove("is-tilting");
      el.style.setProperty("--rx", "0deg");
      el.style.setProperty("--ry", "0deg");
      el.style.setProperty("--sx", "0px");
      el.style.setProperty("--sy", "12px");
    });
  }

  /* ---------- Laço único de animação (0% CPU quando ocioso) ---------- */
  let rafId = 0, lastFrame = 0;
  function tick(agora) {
    const dt = Math.min(0.05, Math.max(0.001, (agora - lastFrame) / 1000));
    lastFrame = agora;
    let alive = false;
    for (const s of [...activeSweeps]) {
      if (s.step(agora)) alive = true;
    }
    if (stepSparks(agora / 1000, dt)) alive = true;
    rafId = alive && !document.hidden ? requestAnimationFrame(tick) : 0;
  }
  function wakeLoop() {
    if (!rafId && !document.hidden) {
      lastFrame = performance.now();
      rafId = requestAnimationFrame(tick);
    }
  }
  document.addEventListener("visibilitychange", () => {
    if (document.hidden && rafId) {
      cancelAnimationFrame(rafId);
      rafId = 0;
    } else if (!document.hidden && (activeSweeps.size || particles.length)) {
      wakeLoop();
    }
  });

  /* ---------- 1. Pontinhos de pixel piscando em 2 planos de profundidade ---------- */
  function addAmbientBits(container, paletteKey, count) {
    if (!container) return;
    const colors = PALETAS[paletteKey].bits;
    const layer = document.createElement("div");
    layer.className = "px-bits";
    layer.setAttribute("aria-hidden", "true");
    for (let i = 0; i < count; i++) {
      const bit = document.createElement("i");
      const far = i % 3 === 0;
      const size = far ? 3 + (i % 2) * 2 : 5 + (i % 3) * 3;
      const color = colors[i % colors.length];
      bit.style.cssText =
        "left:" + (4 + Math.random() * 92).toFixed(1) + "%;" +
        "top:" + (6 + Math.random() * 88).toFixed(1) + "%;" +
        "--z:" + size + "px;--c:" + color + ";" +
        "--op:" + (far ? ".36" : ".78") + ";--bl:" + (far ? "1px" : "0px") + ";" +
        "--d:" + (1.3 + Math.random() * 2.4).toFixed(2) + "s;" +
        "--dl:-" + (Math.random() * 3).toFixed(2) + "s;";
      layer.append(bit);
    }
    container.prepend(layer);
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(([entry]) => {
        container.classList.toggle("is-px-live", entry.isIntersecting);
      }, { rootMargin: "120px" }).observe(container);
    } else {
      container.classList.add("is-px-live");
    }
  }
  addAmbientBits(document.querySelector("#expositor .display-layout"), "expositor", 16);

  /* ---------- 2. Faixas animadas de pixels entre seções (piso 3D + varredura dupla) ---------- */
  const seamSpecs = [
    { after: "#elenco", palette: "arcade", duration: 1.55 },
    { after: "#prateleira", palette: "arcade", duration: 1.5 },
    { after: "#colecao", palette: "expositor", duration: 1.45 },
    { after: "#expositor", palette: "expositor", duration: 1.5 },
    { after: "#como-e-feito", palette: "arcade", duration: 1.55 },
    { after: "#turma", palette: "agua", duration: 1.5 }
  ];
  for (const spec of seamSpecs) {
    const anchor = document.querySelector(spec.after);
    if (!anchor) continue;
    const seam = document.createElement("div");
    seam.className = "px-seam";
    seam.dataset.palette = spec.palette;
    seam.setAttribute("aria-hidden", "true");
    anchor.after(seam);

    const sweep = createSweep(seam, {
      palette: spec.palette,
      gp: 2,
      duration: spec.duration,
      band: 0.22,
      softness: 0.48,
      turbulence: 0.85,
      trail: 0.9,
      density: 0.92,
      fade: 0.14,
      sparkRate: 0.42
    });
    let dir = 1, timer = 0, visible = false;
    const trigger = () => {
      if (!visible || document.hidden) return;
      sweep.start(dir, { force: true });
      dir *= -1;
    };
    if ("IntersectionObserver" in window) {
      new IntersectionObserver(([entry]) => {
        visible = entry.isIntersecting;
        if (visible) {
          trigger();
          if (!timer) timer = setInterval(trigger, 4300);
        } else {
          clearInterval(timer);
          timer = 0;
        }
      }, { threshold: 0.15 }).observe(seam);
    }
  }

  /* ---------- 3. Efeitos com paleta própria + profundidade 3D em cada item ---------- */

  // 3A. Cartão de personagem em destaque na capa (cores mudam para cada personagem!)
  const coverPiece = document.querySelector(".cover-stage .cover-piece");
  const rosterImg = document.querySelector("#roster-image");
  if (coverPiece && rosterImg) {
    attachTilt3D(coverPiece, 8);
    let coverPal = PALETAS.arcade;
    const coverSweep = createSweep(coverPiece, {
      palette: coverPal,
      duration: 0.72,
      band: 0.36,
      fade: 0.34,
      sparkRate: 0.62,
      getImage: () => rosterImg
    });
    const syncCoverPalette = (triggerSweep = false, dir = 1) => {
      resolvePaletteForImage(rosterImg, PALETAS.arcade, pal => {
        coverPal = pal;
        applyPaletteVars(coverPiece, pal);
        coverSweep.setPalette(pal);
        if (triggerSweep) coverSweep.start(dir, { force: true, resample: true, palette: pal });
      });
    };
    syncCoverPalette(false);
    let flipDir = 1;
    new MutationObserver(() => {
      syncCoverPalette(true, flipDir);
      flipDir *= -1;
    }).observe(rosterImg, { attributes: true, attributeFilter: ["src"] });
    coverPiece.addEventListener("pointerenter", e => {
      if (e.pointerType === "mouse") coverSweep.start(1, { palette: coverPal });
    });
  }

  // 3B. Cartões Fliperama de bolso / Controle retrô (.player-film)
  const playerPalettes = [
    buildPalette("#131d07", "#c0ef51", "#ffffff"),
    buildPalette("#100b1a", "#b5a7f0", "#c0ef51")
  ];
  document.querySelectorAll(".player-film").forEach((card, idx) => {
    attachTilt3D(card, 7);
    const pal = playerPalettes[idx % playerPalettes.length];
    const sweep = createSweep(card, {
      palette: pal,
      duration: 0.88,
      band: 0.32,
      fade: 0.3,
      sparkRate: 0.48
    });
    card.addEventListener("pointerenter", e => {
      if (e.pointerType === "mouse") sweep.start(idx % 2 ? -1 : 1);
    });
    if ("IntersectionObserver" in window) {
      const io = new IntersectionObserver(([entry]) => {
        if (entry.isIntersecting) {
          setTimeout(() => sweep.start(idx % 2 ? -1 : 1), idx * 180);
          io.disconnect();
        }
      }, { threshold: 0.35 });
      io.observe(card);
    }
  });

  // 3B-2. Prateleira (#prateleira): cada personagem tem sua cor + tilt 3D + varredura própria
  const shelf = document.querySelector("#prateleira");
  if (shelf) {
    const shelfItems = [...shelf.querySelectorAll(".shelf-item")];
    const shelfEntries = shelfItems.map((item, idx) => {
      attachTilt3D(item, 9);
      const img = item.querySelector("img");
      let itemPal = PALETAS.expositor;
      const sweep = createSweep(item, {
        palette: itemPal,
        gp: 2,
        duration: 0.7,
        band: 0.36,
        fade: 0.38,
        sparkRate: 0.5,
        getImage: () => img
      });
      resolvePaletteForImage(img, PALETAS.expositor, pal => {
        itemPal = pal;
        applyPaletteVars(item, pal);
        sweep.setPalette(pal);
      });
      item.addEventListener("pointerenter", e => {
        if (e.pointerType !== "mouse") return;
        const fresh = extractFromImage(img, itemPal);
        if (fresh) { itemPal = fresh; applyPaletteVars(item, fresh); }
        sweep.start(idx % 2 ? -1 : 1, { palette: itemPal });
      });
      item.addEventListener("click", () => {
        const r = item.getBoundingClientRect();
        emitSparks(r.left + r.width / 2, r.top + r.height / 2, 0, 12, itemPal, 140);
      });
      return { sweep, getPal: () => itemPal };
    });
    if ("IntersectionObserver" in window) {
      const io = new IntersectionObserver(([entry]) => {
        if (!entry.isIntersecting) return;
        shelfEntries.forEach(({ sweep, getPal }, i) => {
          setTimeout(() => sweep.start(i % 2 ? -1 : 1, { palette: getPal() }), i * 80);
        });
        io.disconnect();
      }, { threshold: 0.22 });
      io.observe(shelf);
    }
  }

  // 3C. Mostruário (#colecao): cada um dos 66 chaveiros extrai suas próprias cores + tilt 3D!
  const dropGrid = document.querySelector("#drop-grid");
  const specimenSweeps = new WeakMap();
  const specimenPalettes = new WeakMap();

  function prepareSpecimen(card) {
    if (!card) return PALETAS.arcade;
    attachTilt3D(card, 11);
    const img = card.querySelector("img");
    let pal = specimenPalettes.get(card);
    if (!pal) {
      pal = extractFromImage(img, PALETAS.arcade) || PALETAS.arcade;
      specimenPalettes.set(card, pal);
      applyPaletteVars(card, pal);
      if (img && (!img.complete || img.naturalWidth === 0)) {
        resolvePaletteForImage(img, PALETAS.arcade, loadedPal => {
          specimenPalettes.set(card, loadedPal);
          applyPaletteVars(card, loadedPal);
          const swp = specimenSweeps.get(card);
          if (swp) swp.setPalette(loadedPal);
        });
      }
    }
    return pal;
  }

  function getSpecimenSweep(card) {
    const pal = prepareSpecimen(card);
    let s = specimenSweeps.get(card);
    if (!s) {
      s = createSweep(card, {
        palette: pal,
        gp: 2,
        duration: 0.64,
        band: 0.4,
        fade: 0.4,
        sparkRate: 0.52
      });
      specimenSweeps.set(card, s);
    }
    return { sweep: s, pal };
  }

  if (dropGrid) {
    // Pré-prepara os visíveis iniciais para já responderem com cor própria desde o primeiro toque
    dropGrid.querySelectorAll(".specimen").forEach(card => prepareSpecimen(card));

    dropGrid.addEventListener("pointerenter", e => {
      if (e.pointerType !== "mouse") return;
      const card = e.target.closest(".specimen");
      if (!card) return;
      const { sweep, pal } = getSpecimenSweep(card);
      sweep.start(1, { palette: pal });
    }, true);

    dropGrid.addEventListener("click", e => {
      const card = e.target.closest(".specimen");
      if (!card) return;
      const pal = prepareSpecimen(card);
      const r = card.getBoundingClientRect();
      emitSparks(r.left + r.width / 2, r.top + r.height / 2, 0, 14, pal, 160);
    });

    function animateCatalogWave() {
      const visibleCards = [...dropGrid.querySelectorAll(".specimen:not([hidden])")];
      visibleCards.forEach((card, i) => {
        prepareSpecimen(card);
        card.classList.remove("is-wave-in");
        card.style.setProperty("--cd", Math.min(i * 26, 360) + "ms");
        void card.offsetWidth;
        card.classList.add("is-wave-in");
      });
    }
    const categorySelect = document.querySelector("#category-select");
    if (categorySelect) {
      categorySelect.addEventListener("change", () => {
        animateCatalogWave();
        const orbit = document.querySelector(".orbit");
        if (orbit) {
          const r = orbit.getBoundingClientRect();
          if (r.bottom > 0 && r.top < sh) {
            for (let k = 0; k < 10; k++) {
              emitSparks(r.left + (0.18 + Math.random() * 0.64) * r.width, r.top + r.height * 0.5, k % 2 ? 1 : -1, 1, "arcade", 100);
            }
          }
        }
      });
    }
    if ("IntersectionObserver" in window) {
      const io = new IntersectionObserver(([entry]) => {
        if (entry.isIntersecting) {
          animateCatalogWave();
          io.disconnect();
        }
      }, { threshold: 0.08 });
      io.observe(dropGrid);
    }
  }

  // 3D. Expositor View Display (#expositor): assume as cores do chaveiro selecionado + profundidade 3D!
  const expositor = document.querySelector("#expositor");
  const displayLayout = expositor?.querySelector(".display-layout");
  const displayTitle = expositor?.querySelector("#display-title");
  const displayCards = [...(expositor?.querySelectorAll(".display-film") || [])];
  let expositorPal = PALETAS.expositor;

  const displaySweeps = displayCards.map((card, i) => {
    attachTilt3D(card, 9);
    card.style.setProperty("--fd", (i * 75) + "ms");
    const sweep = createSweep(card, {
      palette: expositorPal,
      gp: 2,
      duration: 0.72,
      band: 0.36,
      fade: 0.42,
      sparkRate: 0.54
    });
    card.addEventListener("pointerenter", e => {
      if (e.pointerType === "mouse") sweep.start(i % 2 ? -1 : 1, { palette: expositorPal });
    });
    card.addEventListener("click", () => {
      sweep.start(i % 2 ? -1 : 1, { force: true, palette: expositorPal });
      const r = card.getBoundingClientRect();
      emitSparks(r.left + r.width / 2, r.top + r.height / 2, i % 2 ? -1 : 1, 9, expositorPal, 130);
    });
    return sweep;
  });

  function cascadeExpositor(pal = expositorPal) {
    if (!displayLayout) return;
    const rect = displayLayout.getBoundingClientRect();
    if (rect.bottom < -120 || rect.top > sh + 120) return;
    displaySweeps.forEach((sweep, i) => {
      setTimeout(() => sweep.start(i % 2 ? -1 : 1, { force: true, palette: pal }), i * 65);
    });
  }

  function syncExpositorPalette(product, shouldCascade) {
    if (!expositor || !product) return;
    const card = dropGrid?.querySelector(`[data-product="${product.id}"]`);
    const img = card?.querySelector("img") || document.querySelector("#display-poster");
    resolvePaletteForImage(img, PALETAS.expositor, pal => {
      expositorPal = pal;
      applyPaletteVars(expositor, pal);
      displaySweeps.forEach(s => s.setPalette(pal));
      if (shouldCascade) cascadeExpositor(pal);
    });
  }

  if (expositor) {
    let firstProduto = true;
    expositor.addEventListener("produto", event => {
      if (displayTitle) {
        displayTitle.classList.remove("is-tag-pop");
        void displayTitle.offsetWidth;
        displayTitle.classList.add("is-tag-pop");
      }
      const isInitial = firstProduto;
      firstProduto = false;
      syncExpositorPalette(event.detail, !isInitial);
    });
    if (expositor.product) syncExpositorPalette(expositor.product, false);
  }

  // 3E. Mundos de bolso (#mundos): varredura na paleta de cada cenário ao trocar
  const worldRadios = document.querySelectorAll('#mundos input[name="cenario"]');
  const worldPalettes = {
    "quadro-ilha": buildPalette("#0c1c2e", "#42c3f6", "#ffe28a"),
    "quadro-bosque": buildPalette("#0b1a12", "#47d97a", "#f9d89e")
  };
  const worldSweeps = new Map();
  document.querySelectorAll(".world-print").forEach(fig => {
    worldSweeps.set(fig.id, createSweep(fig, {
      palette: worldPalettes[fig.id] || PALETAS.agua,
      duration: 0.85,
      band: 0.3,
      fade: 0.25,
      sparkRate: 0.48
    }));
  });
  worldRadios.forEach(radio => {
    radio.addEventListener("change", () => {
      if (!radio.checked) return;
      const targetId = radio.getAttribute("aria-controls");
      const fig = document.getElementById(targetId);
      const sweep = worldSweeps.get(targetId);
      if (fig) {
        fig.querySelectorAll("h3, [data-anim]").forEach(el => {
          el.classList.remove("is-in");
          void el.offsetWidth;
          el.classList.add("is-in");
        });
      }
      if (sweep) requestAnimationFrame(() => sweep.start(1, { force: true, resample: true }));
    });
  });

  // 3E-2. Nova seção dinâmica Ateliê + Ilha (.atelier-world): tilt 3D nos 4 cartões + vídeos silenciosos
  const atelierCards = [...document.querySelectorAll(".atelier-card")];
  atelierCards.forEach((card, idx) => {
    attachTilt3D(card, 10);
    const sweep = createSweep(card, {
      palette: idx % 2 === 0 ? PALETAS.arcade : buildPalette("#110a20", "#c0ef51", "#b5a7f0"),
      gp: 2,
      duration: 0.66,
      band: 0.36,
      fade: 0.22,
      sparkRate: 0.48
    });
    card.addEventListener("pointerenter", e => {
      if (e.pointerType === "mouse") sweep.start(idx % 2 ? -1 : 1);
    });
  });

  const atelierReels = [...document.querySelectorAll(".atelier-reel video[data-src]")];
  const reelPalettes = [
    buildPalette("#101a08", "#c0ef51", "#ffffff"),
    buildPalette("#110a20", "#7b3cff", "#c0ef51"),
    buildPalette("#1d0c06", "#ff9767", "#ffe08a")
  ];
  document.querySelectorAll(".atelier-reel").forEach((card, idx) => {
    attachTilt3D(card, 7);
    const sweep = createSweep(card, {
      palette: reelPalettes[idx % reelPalettes.length],
      gp: 2,
      duration: 0.72,
      band: 0.34,
      fade: 0.16,
      sparkRate: 0.48
    });
    card.addEventListener("pointerenter", e => {
      if (e.pointerType === "mouse") sweep.start(idx % 2 ? -1 : 1);
    });
  });
  if (atelierReels.length && "IntersectionObserver" in window) {
    const reelIo = new IntersectionObserver(entries => {
      for (const entry of entries) {
        const video = entry.target;
        if (entry.isIntersecting && !reduceMotion.matches) {
          if (!video.getAttribute("src")) video.src = video.dataset.src;
          video.play().catch(() => {});
        } else {
          video.pause();
        }
      }
    }, { rootMargin: "120px 0px" });
    atelierReels.forEach(v => reelIo.observe(v));
  }

  // 3F. Lookbook (.lookbook): varredura na cor roxa/lima do Ghost Byte
  const lookbook = document.querySelector(".lookbook");
  if (lookbook) {
    const lookSweep = createSweep(lookbook, {
      palette: buildPalette("#0b0714", "#b5a7f0", "#c0ef51"),
      duration: 0.95,
      band: 0.28,
      fade: 0.34,
      sparkRate: 0.48
    });
    lookbook.addEventListener("pointerenter", e => {
      if (e.pointerType === "mouse") lookSweep.start(1);
    });
    if ("IntersectionObserver" in window) {
      const io = new IntersectionObserver(([entry]) => {
        if (entry.isIntersecting) { lookSweep.start(1); io.disconnect(); }
      }, { threshold: 0.32 });
      io.observe(lookbook);
    }
  }

  // 3G. Preços: estalo 3D de contas fluorescentes ao escolher tamanho
  const pricePalettes = [
    buildPalette("#101a08", "#c0ef51", "#ffffff"),
    buildPalette("#12091c", "#b5a7f0", "#c0ef51"),
    buildPalette("#1b0c06", "#ff9767", "#ffdf85")
  ];
  document.querySelectorAll(".price-row").forEach((row, idx) => {
    row.addEventListener("click", () => {
      const r = row.getBoundingClientRect();
      const pal = pricePalettes[idx % pricePalettes.length];
      for (let i = 0; i < 11; i++) {
        emitSparks(r.left + (0.08 + Math.random() * 0.84) * r.width, r.top + r.height * 0.5, i % 2 ? 1 : -1, 1, pal, 110);
      }
    });
  });

  /* ---------- 4. Animações de textos e seções (split mascarado + decode + scroll reveal) ---------- */
  function splitDisplayWords(heading) {
    if (!heading || heading.dataset.splitDone) return;
    heading.dataset.splitDone = "1";
    let wordIndex = 0;

    function walk(node) {
      const children = [...node.childNodes];
      for (const child of children) {
        if (child.nodeType === Node.TEXT_NODE) {
          const parts = child.textContent.split(/(\s+)/);
          const frag = document.createDocumentFragment();
          for (const part of parts) {
            if (!part) continue;
            if (/^\s+$/.test(part)) {
              frag.append(document.createTextNode(part));
            } else {
              const mask = document.createElement("span");
              mask.className = "anim-word-mask";
              const inner = document.createElement("span");
              inner.className = "anim-word";
              inner.style.setProperty("--wd", (wordIndex++ * 68) + "ms");
              inner.textContent = part;
              mask.append(inner);
              frag.append(mask);
            }
          }
          child.replaceWith(frag);
        } else if (child.nodeType === Node.ELEMENT_NODE && child.tagName !== "BR") {
          walk(child);
        }
      }
    }
    walk(heading);
  }

  const DECODE_CHARS = "#%+×·:01"; // sem ▪ ▫: no celular viram quadradinhos de emoji
  function decodeLabel(el) {
    if (!el || el.dataset.decoded) return;
    const textNodes = [...el.childNodes].filter(n => n.nodeType === Node.TEXT_NODE && n.textContent.trim().length > 1);
    if (!textNodes.length) return;
    el.dataset.decoded = "1";
    const originals = textNodes.map(n => n.textContent);
    const start = performance.now();
    const duration = 420;
    function step(now) {
      const p = Math.min(1, (now - start) / duration);
      textNodes.forEach((node, idx) => {
        const orig = originals[idx];
        const revealCount = Math.floor(p * orig.length);
        let out = "";
        for (let i = 0; i < orig.length; i++) {
          const ch = orig[i];
          if (i < revealCount || /\s/.test(ch)) out += ch;
          else out += DECODE_CHARS[(i * 7 + Math.floor(now / 36)) % DECODE_CHARS.length];
        }
        node.textContent = out;
      });
      if (p < 1) requestAnimationFrame(step);
      else textNodes.forEach((node, idx) => { node.textContent = originals[idx]; });
    }
    requestAnimationFrame(step);
  }

  const headings = [
    "#hero-title",
    "#prateleira .shelf-word b",
    "#drop-title",
    "#worlds-title",
    "#craft-title",
    "#lookbook-title",
    "#group-title",
    "#price-title",
    "#guide-title",
    "#quadro-ilha h3",
    "#quadro-bosque h3"
  ].map(sel => document.querySelector(sel)).filter(Boolean);
  headings.forEach(splitDisplayWords);

  const revealSelectors = [
    [".cover-copy p", "up", 160],
    [".cover-copy .cta", "up", 240],
    [".cover-stage", "scale", 120],
    [".casting", "up", 280],
    [".player-poster", "scale", 40],
    [".player-film", "up", 80],
    [".shelf-item", "up", 55],
    [".shelf-word img", "scale", 140],
    [".shelf-mark", "right", 180],
    [".shelf-foot", "up", 220],
    [".catalog-head label", "up", 120],
    [".world-print figcaption", "up", 120],
    [".world-print img", "scale", 60],
    [".workshop .info-head > p", "up", 120],
    [".craft-films", "left", 80],
    [".craft-steps li", "right", 70],
    [".atelier-island-col", "scale", 60],
    [".atelier-welcome", "right", 100],
    [".atelier-panel", "scale", 100],
    [".atelier-bridge-copy", "left", 80],
    [".atelier-kit-stage", "scale", 120],
    [".lookbook > div", "up", 100],
    [".group-copy p", "up", 140],
    [".group-copy .group-order", "up", 220],
    [".group-art", "scale", 100],
    [".group-cast a", "up", 60],
    [".price-section .info-head > p", "up", 120],
    [".price-board", "left", 80],
    [".order", "right", 120],
    [".price-row", "up", 60],
    [".order li", "up", 60],
    [".questions details", "up", 55]
  ];

  const staggerGroups = new Set([".player-film", ".shelf-item", ".atelier-card", ".craft-steps li", ".group-cast a", ".price-row", ".order li", ".questions details"]);
  for (const [selector, type, baseDelay] of revealSelectors) {
    document.querySelectorAll(selector).forEach((el, idx) => {
      el.dataset.anim = type;
      const delay = staggerGroups.has(selector) ? idx * baseDelay : baseDelay;
      el.style.setProperty("--ad", delay + "ms");
    });
  }

  const atelierCardsWrap = document.querySelector(".atelier-cards");
  const atelierReelsWrap = document.querySelector(".atelier-reels");
  const revealTargets = [
    ...headings,
    ...document.querySelectorAll("[data-anim]"),
    ...(displayLayout ? [displayLayout] : []),
    ...(atelierCardsWrap ? [atelierCardsWrap] : []),
    ...(atelierReelsWrap ? [atelierReelsWrap] : []),
    ...document.querySelectorAll(".kicker, .eyebrow")
  ];

  if ("IntersectionObserver" in window) {
    const revealObserver = new IntersectionObserver(entries => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        const el = entry.target;
        el.classList.add("is-in");
        if (el.classList.contains("kicker") || el.classList.contains("eyebrow")) {
          decodeLabel(el);
        }
        if (el === displayLayout) {
          setTimeout(() => cascadeExpositor(expositorPal), 220);
        }
        revealObserver.unobserve(el);
      }
    }, { threshold: 0.12, rootMargin: "0px 0px -5% 0px" });

    revealTargets.forEach(el => revealObserver.observe(el));
  } else {
    revealTargets.forEach(el => el.classList.add("is-in"));
  }

  requestAnimationFrame(() => {
    document.querySelectorAll("#fichas [data-anim], #hero-title, #fichas .kicker").forEach(el => {
      el.classList.add("is-in");
      if (el.classList.contains("kicker")) decodeLabel(el);
    });
  });
})();
