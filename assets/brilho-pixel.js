"use strict";

// Mesmo movimento de mola, luz nos pixels e reação ao ponteiro da vitrine do kit.
window.animarCapasPixel = (track, buttons, items) => {
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  const sprites = buttons.map((button, i) => {
    const canvas = button.querySelector("canvas");
    if (!canvas || !items[i]?.sprite) return null;
    const ctx = canvas.getContext("2d");
    const {map, pal} = items[i].sprite;
    const w = map[0].length, h = map.length, cell = 84 / Math.max(w, h);
    const left = (112 - w * cell) / 2, top = (112 - h * cell) / 2;
    const pixels = [];
    const filled = (x, y) => map[y]?.[x] && map[y][x] !== ".";
    map.forEach((row, y) => [...row].forEach((c, x) => {
      if (!filled(x, y)) return;
      const edge = !filled(x+1, y) || !filled(x, y+1) ? -.32 :
        !filled(x-1, y) || !filled(x, y-1) ? .24 : .08;
      const channels = pal[c].slice(1).match(/../g).map(hex => {
        const v = parseInt(hex, 16);
        return Math.round(edge < 0 ? v * (1 + edge) : v + (255 - v) * edge);
      });
      pixels.push({x, y, color: "rgb(" + channels.join(",") + ")", dx: 0, dy: 0, vx: 0, vy: 0, light: 0});
    }));
    let pointer = null, pulse = 0;
    button.addEventListener("pointerenter", () => { pulse = 1; });
    button.addEventListener("pointermove", e => {
      if (e.pointerType !== "mouse") return;
      const r = canvas.getBoundingClientRect();
      pointer = {x: ((e.clientX-r.left)*112/r.width-left)/cell, y: ((e.clientY-r.top)*112/r.height-top)/cell};
    });
    button.addEventListener("pointerleave", () => { pointer = null; });
    const resolution = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = canvas.height = Math.round(112 * resolution);
    ctx.setTransform(canvas.width/112, 0, 0, canvas.height/112, 0, 0);
    return time => {
      ctx.clearRect(0, 0, 112, 112);
      for (const p of pixels) {
        if (!reduced.matches) {
          const rx = p.x + .5 - w/2, ry = p.y + .5 - h/2;
          const push = 3 * pulse / (Math.hypot(rx, ry) || 1);
          let tx = rx * push, ty = ry * push + Math.sin(time * 3 + p.x * .55 + p.y * .3) * .16;
          if (pointer) {
            const x = p.x + p.dx + .5 - pointer.x, y = p.y + p.dy + .5 - pointer.y;
            const d = Math.hypot(x, y) || 1;
            if (d < 5) { tx += x/d * (5-d); ty += y/d * (5-d); }
          }
          p.vx = (p.vx + (tx - p.dx) * .18) * .77;
          p.vy = (p.vy + (ty - p.dy) * .18) * .77;
          p.dx += p.vx; p.dy += p.vy;
          p.light = Math.random() < .002 ? .85 : p.light * .87;
        }
        const x = left + (p.x + (reduced.matches ? 0 : p.dx)) * cell;
        const y = top + (p.y + (reduced.matches ? 0 : p.dy)) * cell;
        ctx.fillStyle = p.color;
        ctx.fillRect(x, y, cell + .18, cell + .18);
        if (p.light > .04 && !reduced.matches) {
          ctx.fillStyle = "rgba(255,255,255," + p.light + ")";
          ctx.fillRect(x, y, cell, cell);
        }
      }
      pulse *= .85;
    };
  });
  const activeSprites = sprites.filter(Boolean);
  if (!activeSprites.length) return;
  let visible = true, frame = 0, last = 0;
  function draw(now) {
    if (now - last >= 32 || reduced.matches) {
      activeSprites.forEach(paint => paint(now / 1000));
      last = now;
    }
    frame = visible && !document.hidden && !reduced.matches ? requestAnimationFrame(draw) : 0;
  }
  function sync() {
    cancelAnimationFrame(frame);
    frame = 0; last = -100;
    if (visible && !document.hidden) draw(performance.now());
  }
  if ("IntersectionObserver" in window) new IntersectionObserver(([entry]) => {
    visible = entry.isIntersecting; sync();
  }).observe(track);
  document.addEventListener("visibilitychange", sync);
  reduced.addEventListener("change", sync);
  sync();
};
