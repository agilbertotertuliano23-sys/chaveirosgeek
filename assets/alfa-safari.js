/* Fundo transparente no Safari/iPhone. O Safari não mostra a transparência de WebM VP9; ali cada vídeo recortado
   usa um MP4 comum "-ios.mp4" (tools/gera_ios.py) com o quadro empilhado: em cima a cor, embaixo a transparência
   em cinza. Este script junta as duas metades e pinta o resultado num <canvas> 2D posto exatamente por cima do
   <video> (mesma caixa,
   object-fit/object-position, opacidade e visibilidade dele, conferidas a cada quadro); o <video> continua tocando
   no lugar, só apagado com filter: opacity(0) para não aparecer.
   UM contexto WebGL só, fora da página, para todos os vídeos: o iOS aguenta poucos contextos ao mesmo tempo (com
   um por vídeo, mais o terminal e o 3D, passava do limite: trava e o iOS descarta contextos). Cada quadro é
   desenhado nele e copiado para o canvas 2D do vídeo na mesma hora.
   API: AlfaSafari.precisa (true no Safari ou sem WebM), AlfaSafari.url(urlDoWebm), AlfaSafari.liga(video).
   Teste em outro navegador: ?alfa-ios na URL força o caminho do Safari. */
(() => {
  const ua = navigator.userAgent;
  const safari = /Safari\//.test(ua) && !/Chrome\/|Chromium\/|Edg\//.test(ua);
  const semWebm = !document.createElement("video").canPlayType('video/webm; codecs="vp9"');
  const forca = /[?&]alfa-ios\b/.test(location.search);
  const temGL = (() => {
    try { return !!document.createElement("canvas").getContext("webgl"); } catch (e) { return false; }
  })();

  const VS = "attribute vec2 p; varying vec2 uv;" +
    "void main(){ uv = vec2(p.x * .5 + .5, .5 - p.y * .5); gl_Position = vec4(p, 0., 1.); }";
  const FS = "precision mediump float; uniform sampler2D t; varying vec2 uv;" +
    "void main(){ vec3 c = texture2D(t, vec2(uv.x, uv.y * .5)).rgb;" +
    " float a = texture2D(t, vec2(uv.x, .5 + uv.y * .5)).r; gl_FragColor = vec4(c * a, a); }";

  const ligados = [];
  let rodando = false;

  let GL = null, glCv = null;
  function prepara() {
    if (GL || glCv) return GL;
    glCv = document.createElement("canvas");
    glCv.width = glCv.height = 1;
    const gl = glCv.getContext("webgl", { alpha: true, premultipliedAlpha: true, antialias: false });
    if (!gl) return null;
    const sh = (tipo, src) => { const s = gl.createShader(tipo); gl.shaderSource(s, src); gl.compileShader(s); return s; };
    const pr = gl.createProgram();
    gl.attachShader(pr, sh(gl.VERTEX_SHADER, VS));
    gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, FS));
    gl.linkProgram(pr);
    if (!gl.getProgramParameter(pr, gl.LINK_STATUS)) return null;
    gl.useProgram(pr);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer());
    gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 1, -1, -1, 1, 1, 1]), gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(pr, "p");
    gl.enableVertexAttribArray(loc);
    gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    gl.bindTexture(gl.TEXTURE_2D, gl.createTexture());
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.clearColor(0, 0, 0, 0);
    gl.enable(gl.SCISSOR_TEST);
    glCv.addEventListener("webglcontextlost", (ev) => ev.preventDefault());
    GL = gl;
    return gl;
  }

  // "60% 50%" ou "12px 0px" -> deslocamento dentro da sobra (0..1 em %, px direto)
  const posicao = (valor, sobra, dpr) =>
    /%$/.test(valor) ? sobra * parseFloat(valor) / 100 : (parseFloat(valor) || 0) * dpr;

  function caixa(e) {
    const { v, cv } = e;
    // celular: até 1,5x (a cena é de pixel/ASCII; 3x do iPhone só custaria GPU)
    const dpr = Math.min(innerWidth <= 760 ? 1.5 : 2, devicePixelRatio || 1);
    cv.style.left = v.offsetLeft + "px";
    cv.style.top = v.offsetTop + "px";
    cv.style.width = v.offsetWidth + "px";
    cv.style.height = v.offsetHeight + "px";
    const W = Math.max(1, Math.round(v.offsetWidth * dpr)), H = Math.max(1, Math.round(v.offsetHeight * dpr));
    if (cv.width !== W || cv.height !== H) { cv.width = W; cv.height = H; e.tempo = -1; }
    e.dpr = dpr;
  }

  function quadro(e) {
    const { v, cv, ctx } = e;
    const gl = GL;
    const st = getComputedStyle(v);
    // o canvas faz o papel do vídeo: mesma opacidade, visibilidade, transformação e camada
    cv.style.opacity = st.opacity;
    cv.style.visibility = st.visibility;
    cv.style.transform = st.transform === "none" ? "" : st.transform;
    cv.style.zIndex = st.zIndex === "auto" ? "" : st.zIndex;
    cv.style.display = v.offsetParent || st.position === "fixed" ? "" : "none";
    if (v.readyState < 2 || !v.videoWidth) return;
    if (v.currentTime === e.tempo) return; // nada de quadro novo
    e.tempo = v.currentTime;
    const vw = v.videoWidth, vh = v.videoHeight / 2;
    const bw = cv.width, bh = cv.height;
    const fit = st.objectFit;
    let sx, sy;
    if (fit === "fill") { sx = bw / vw; sy = bh / vh; }
    else {
      let s = fit === "cover" ? Math.max(bw / vw, bh / vh) : Math.min(bw / vw, bh / vh);
      if (fit === "none") s = e.dpr;
      if (fit === "scale-down") s = Math.min(s, e.dpr);
      sx = sy = s;
    }
    const dw = vw * sx, dh = vh * sy;
    const [px, py = "50%"] = st.objectPosition.split(" ");
    const x = posicao(px, bw - dw, e.dpr), y = posicao(py, bh - dh, e.dpr);
    if (gl.isContextLost()) return;
    // o canvas compartilhado cresce até o maior vídeo; cada um usa o canto de baixo (origem do WebGL)
    if (glCv.width < bw || glCv.height < bh) {
      glCv.width = Math.max(glCv.width, bw);
      glCv.height = Math.max(glCv.height, bh);
    }
    const GH = glCv.height;
    gl.scissor(0, 0, bw, bh);
    gl.viewport(0, 0, bw, bh);
    gl.clear(gl.COLOR_BUFFER_BIT);
    gl.viewport(Math.round(x), Math.round(bh - y - dh), Math.round(dw), Math.round(dh));
    try {
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, v);
    } catch (err) { return; }
    gl.drawArrays(gl.TRIANGLE_STRIP, 0, 4);
    ctx.clearRect(0, 0, bw, bh);
    ctx.drawImage(glCv, 0, GH - bh, bw, bh, 0, 0, bw, bh); // na mesma hora: o buffer do WebGL não é preservado
    if (!e.pronto) {
      e.pronto = true;
      // o vídeo some só depois do 1º quadro (até lá: pôster). filter, não clip-path nem opacity: com clip-path o
      // IntersectionObserver dá o vídeo como fora da tela (e quem o observa pausa); a opacity é copiada para o canvas
      v.style.setProperty("filter", "opacity(0)");
    }
  }

  function laco() {
    const vivos = ligados.filter((e) => e.visivel && e.cv.isConnected);
    if (!vivos.length) { rodando = false; return; }
    vivos.forEach((e) => {
      if (++e.n % 30 === 1) caixa(e);
      quadro(e);
    });
    requestAnimationFrame(laco);
  }
  const acorda = () => { if (!rodando) { rodando = true; requestAnimationFrame(laco); } };

  const io = "IntersectionObserver" in window ? new IntersectionObserver((entradas) => {
    entradas.forEach((en) => {
      const e = ligados.find((x) => x.cv === en.target);
      if (e) e.visivel = en.isIntersecting;
    });
    acorda();
  }, { rootMargin: "100px 0px" }) : null;
  const ro = "ResizeObserver" in window ? new ResizeObserver((rs) => {
    rs.forEach((r) => { const e = ligados.find((x) => x.v === r.target); if (e) caixa(e); });
  }) : null;

  function liga(v) {
    if (v._alfaSafari) return true;
    const cv = document.createElement("canvas");
    cv.className = "alfa-safari";
    cv.setAttribute("aria-hidden", "true");
    if (!prepara()) return false;
    const ctx = cv.getContext("2d");
    cv.style.cssText = "position:absolute;margin:0;padding:0;border:0;pointer-events:none;max-width:none;max-height:none";
    v.after(cv);
    const e = { v, cv, ctx, tempo: -1, n: 0, visivel: !io, pronto: false, dpr: 1 };
    v._alfaSafari = e;
    ligados.push(e);
    caixa(e);
    if (io) io.observe(cv);
    if (ro) ro.observe(v);
    // o MP4 empilhado tem o dobro da altura: sem isto, um <video> de altura automática dobraria de tamanho
    const proporcao = () => {
      if (v.videoWidth) v.style.aspectRatio = v.videoWidth + " / " + v.videoHeight / 2;
      else if (v.width && v.height) v.style.aspectRatio = v.width + " / " + v.height;
    };
    proporcao();
    v.addEventListener("loadedmetadata", () => { proporcao(); caixa(e); });
    ["loadeddata", "playing", "seeked"].forEach((ev) => v.addEventListener(ev, () => { e.tempo = -1; acorda(); }));
    acorda();
    return true;
  }

  addEventListener("resize", () => ligados.forEach(caixa));

  window.AlfaSafari = {
    precisa: (safari || semWebm || forca) && temGL,
    // assets/x/nome.webm?v=2 -> assets/x/nome-ios.mp4?v=2-ios (a versão do WebM vale para o MP4: cache de 30 dias)
    url: (u) => u.replace(/\.webm(\?[^#]*)?$/, (m, q) => "-ios.mp4" + (q ? q + "-ios" : "?v=ios1")),
    liga,
  };
})();
