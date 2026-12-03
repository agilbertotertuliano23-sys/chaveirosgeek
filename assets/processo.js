/* Processo "feito à mão" (#processo): a rolagem conduz os 3 vídeos, um por vez, e depois os três juntos.
   A seção é alta (460svh) e o palco fica preso na tela; a posição da rolagem dentro dela escolhe a fase:
     -1 chegando (nada na tela ainda)  0 raposa  1 do meio  2 coração  3 os três juntos (botão em destaque).
   Atualiza também o contador 01/03 e a trilha de progresso (.processo-trilha).
   A fase sai da posição, não da direção: descendo ou subindo, cada vídeo entra e sai com o mesmo efeito.
   Só toca o vídeo da fase (todos na fase 3), do começo, e pausa tudo fora da tela.
   Com movimento reduzido não liga: fica a grade estática do CSS. Estilos em assets/processo.css. */
(() => {
  const secao = document.getElementById("processo");
  if (!secao || matchMedia("(prefers-reduced-motion: reduce)").matches) return;
  const figs = [...secao.querySelectorAll(".processo-video")];
  const videos = figs.map((f) => f.querySelector("video"));
  const trilha = [...secao.querySelectorAll(".processo-trilha li")];
  const contador = secao.querySelector(".processo-contador b");
  if (figs.length !== 3) return;

  secao.classList.add("is-rolagem");
  let fase = null, perto = false, pedido = 0;

  // celular: versão de 480 px (~0,1 MB em vez de ~1 MB cada)
  const celular = matchMedia("(max-width: 760px)").matches;
  const carrega = (v) => {
    if (v.getAttribute("src")) return;
    v.src = celular ? v.dataset.src.replace(/\.mp4(\?|$)/, "-celular.mp4$1") : v.dataset.src;
    v.load();
  };

  const toca = () => {
    videos.forEach((v, i) => {
      if (perto && (fase === 3 || fase === i)) {
        carrega(v);
        if (v.paused) v.play().catch(() => {});
      } else if (!v.paused) {
        v.pause();
      }
    });
  };

  const muda = (n) => {
    if (n === fase) return;
    fase = n;
    secao.dataset.fase = n;
    figs.forEach((f, i) => {
      f.dataset.estado = n === 3 ? "juntos" : i < n ? "antes" : i === n ? "ativo" : "depois";
    });
    // trilha: segmentos já vistos ficam cheios, o atual em destaque
    trilha.forEach((li, i) => {
      li.classList.toggle("is-on", i === n);
      li.classList.toggle("is-feito", i < n);
    });
    // contador 01 / 03 (na fase dos três juntos fica em 03)
    if (contador) {
      const txt = String(Math.min(3, Math.max(1, n + 1))).padStart(2, "0");
      if (contador.textContent !== txt) {
        contador.textContent = txt;
        contador.classList.remove("is-troca");
        void contador.offsetWidth; // reinicia a animação da troca
        contador.classList.add("is-troca");
      }
    }
    // vídeo que entra sozinho começa do início: mostra o processo inteiro
    if (n >= 0 && n < 3 && videos[n].getAttribute("src")) videos[n].currentTime = 0;
    toca();
  };

  const medir = () => {
    pedido = 0;
    const r = secao.getBoundingClientRect();
    const alto = innerHeight;
    const curso = r.height - alto;
    // o primeiro vídeo só aparece quando o palco já ocupa a maior parte da tela (e some ao voltar para cima)
    if (r.top > alto * 0.35 || curso <= 0) { muda(-1); return; }
    const p = Math.min(0.9999, Math.max(0, -r.top / curso));
    muda(Math.floor(p * 4));
  };
  const agenda = () => { if (!pedido) pedido = requestAnimationFrame(medir); };

  addEventListener("scroll", agenda, { passive: true });
  addEventListener("resize", agenda);

  // perto da tela: já carrega os vídeos e deixa tocar; longe: pausa tudo
  new IntersectionObserver((entradas) => {
    perto = entradas.some((e) => e.isIntersecting);
    if (perto) videos.forEach(carrega);
    toca();
  }, { rootMargin: "600px 0px" }).observe(secao);

  medir();
})();
