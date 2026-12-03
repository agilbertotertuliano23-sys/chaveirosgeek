/* Rodapé (campo do Finn e Jake em ASCII): o campo reage ao toque.
   - passar o mouse / arrastar o dedo: as letras em volta embaralham e acendem, como vento no gramado, e voltam;
   - tocar / clicar: sai uma onda de letras que corre pelo campo.
   Desenha num <canvas> por cima do vídeo, na MESMA grade de células 5x9 do vídeo (2900x432 = 580x48 células);
   a cor de cada célula vem do quadro atual do vídeo (lido em 580x48). Só anima enquanto há efeito na tela.
   Com movimento reduzido não faz nada. Desfazer = tirar o <script>. */
(() => {
  const rodape = document.querySelector(".rodape-fase");
  const cena = rodape && rodape.querySelector(".rodape-cena");
  const video = cena && cena.querySelector("video");
  if (!video || matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  const CW = 5, CH = 9, COLS = 580, ROWS = 48;
  const LETRAS = ".:-=+*xoe#%&@";
  const dpr = Math.min(window.devicePixelRatio || 1, innerWidth <= 760 ? 1.5 : 2); // celular: menos pixels por quadro

  const tela = document.createElement("canvas");
  tela.className = "rodape-toque";
  tela.width = COLS * CW * dpr;
  tela.height = ROWS * CH * dpr;
  tela.setAttribute("aria-hidden", "true");
  cena.appendChild(tela);
  const ctx = tela.getContext("2d");
  ctx.scale(dpr, dpr);
  ctx.font = `${CH}px Consolas, "Courier New", monospace`;
  ctx.textBaseline = "top";

  // cor de cada célula = quadro atual do vídeo reduzido para 1 px por célula
  const amostra = document.createElement("canvas");
  amostra.width = COLS;
  amostra.height = ROWS;
  const actx = amostra.getContext("2d", { willReadFrequently: true });
  let cores = null;
  const lerCores = () => {
    if (video.readyState < 2) return;
    try {
      actx.drawImage(video, 0, 0, COLS, ROWS);
      cores = actx.getImageData(0, 0, COLS, ROWS).data;
    } catch { cores = null; }
  };

  const energia = new Float32Array(COLS * ROWS); // 0..1 por célula
  const ondas = []; // { c, r, t0 }
  let rodando = false, ultimo = null;

  const celula = (e) => {
    const box = tela.getBoundingClientRect();
    return { c: (e.clientX - box.left) / CW, r: (e.clientY - box.top) / CH };
  };

  const sopra = (c, r, raio, forca) => {
    const c0 = Math.max(0, Math.floor(c - raio)), c1 = Math.min(COLS - 1, Math.ceil(c + raio));
    const ry = raio * CW / CH; // círculo na tela, não na grade
    const r0 = Math.max(0, Math.floor(r - ry)), r1 = Math.min(ROWS - 1, Math.ceil(r + ry));
    for (let y = r0; y <= r1; y++) {
      for (let x = c0; x <= c1; x++) {
        const d = Math.hypot(x + 0.5 - c, (y + 0.5 - r) * CH / CW) / raio;
        if (d < 1) {
          const i = y * COLS + x;
          energia[i] = Math.min(1, energia[i] + forca * (1 - d * d));
        }
      }
    }
  };

  const quadro = (agora) => {
    lerCores();
    // ondas: anel que cresce ~ 260 px/s e some em 1,6 s
    for (let k = ondas.length - 1; k >= 0; k--) {
      const o = ondas[k], t = (agora - o.t0) / 1000;
      if (t > 1.6) { ondas.splice(k, 1); continue; }
      const raio = 3 + t * 52, forca = 0.55 * (1 - t / 1.6);
      for (let a = 0; a < Math.PI * 2; a += 1.2 / raio) {
        const c = o.c + Math.cos(a) * raio, r = o.r + Math.sin(a) * raio * CW / CH;
        if (c >= 0 && c < COLS && r >= 0 && r < ROWS) {
          const i = (r | 0) * COLS + (c | 0);
          energia[i] = Math.min(1, energia[i] + forca);
        }
      }
    }

    ctx.clearRect(0, 0, COLS * CW, ROWS * CH);
    let viva = ondas.length > 0;
    for (let i = 0; i < energia.length; i++) {
      const e = energia[i];
      if (e < 0.04) { energia[i] = 0; continue; }
      viva = true;
      energia[i] = e * 0.92;
      const x = (i % COLS) * CW, y = ((i / COLS) | 0) * CH;
      let R = 150, G = 200, B = 90;
      if (cores) { R = cores[i * 4]; G = cores[i * 4 + 1]; B = cores[i * 4 + 2]; }
      // cobre a letra do vídeo com o fundo da célula e desenha outra, mais acesa, deslocada pelo "vento"
      ctx.fillStyle = `rgba(${R * 0.22 | 0},${G * 0.22 | 0},${B * 0.22 | 0},${Math.min(1, e * 1.6)})`;
      ctx.fillRect(x, y, CW, CH);
      const k = 1 + e * 1.4, branco = e * 0.45;
      const cr = Math.min(255, R * k + (255 - R) * branco) | 0;
      const cg = Math.min(255, G * k + (255 - G) * branco) | 0;
      const cb = Math.min(255, B * k + (255 - B) * branco) | 0;
      ctx.fillStyle = `rgba(${cr},${cg},${cb},${Math.min(1, e * 1.8)})`;
      const letra = LETRAS[Math.min(LETRAS.length - 1, (Math.random() * 0.5 + e * 0.75) * LETRAS.length | 0)];
      ctx.fillText(letra, x + (Math.random() - 0.5) * e * 3, y - e * 2);
    }
    if (viva) requestAnimationFrame(quadro);
    else { rodando = false; ctx.clearRect(0, 0, COLS * CW, ROWS * CH); }
  };

  const liga = () => {
    if (!rodando) { rodando = true; requestAnimationFrame(quadro); }
  };

  rodape.addEventListener("pointermove", (e) => {
    const p = celula(e);
    if (p.r < 0 || p.r > ROWS) return;
    // rastro contínuo entre o último ponto e o atual (movimento rápido não deixa buracos)
    const de = ultimo || p, passos = Math.max(1, Math.ceil(Math.hypot(p.c - de.c, p.r - de.r) / 2));
    for (let s = 1; s <= passos; s++) sopra(de.c + (p.c - de.c) * s / passos, de.r + (p.r - de.r) * s / passos, 7, 0.35);
    ultimo = p;
    liga();
  }, { passive: true });
  rodape.addEventListener("pointerleave", () => { ultimo = null; });
  rodape.addEventListener("pointerdown", (e) => {
    const p = celula(e);
    if (p.r < 0 || p.r > ROWS) return;
    sopra(p.c, p.r, 9, 1);
    ondas.push({ c: p.c, r: p.r, t0: performance.now() });
    ultimo = p;
    liga();
  }, { passive: true });
})();
