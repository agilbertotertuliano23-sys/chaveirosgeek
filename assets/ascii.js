/* Vídeos ASCII (#universos-jogo .arena-ascii): MP4 comum, toca em qualquer navegador.
   Carrega e toca só quando a janela aparece; pausa ao sair. Com movimento reduzido fica o pôster. */
(() => {
  const videos = [...document.querySelectorAll("video[data-ascii]")];
  if (!videos.length || matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  const io = new IntersectionObserver((entradas) => {
    entradas.forEach(({ target: v, isIntersecting }) => {
      if (isIntersecting) {
        if (!v.getAttribute("src")) v.src = v.dataset.ascii;
        v.play().catch(() => {});
      } else {
        v.pause();
      }
    });
  }, { rootMargin: "200px 0px" });

  videos.forEach((v) => io.observe(v));
})();
