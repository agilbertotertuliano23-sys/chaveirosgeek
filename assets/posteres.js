/* Pôsteres sob demanda: <video data-poster="..."> só ganha o pôster quando chega perto da tela (1200 px antes).
   O atributo poster baixa a imagem na abertura, mesmo com preload="none"; os vídeos do meio e do fim da página
   (processo, Mario, "Escolha seu player", rodapé) somavam ~790 KB antes de a pessoa rolar.
   Quem troca o pôster depois (mostruario-terminal.js no Mario) troca o data-poster; o que valer na hora entra. */
(() => {
  const poe = (v) => { if (v.dataset.poster && !v.getAttribute("poster")) v.poster = v.dataset.poster; };
  const videos = [...document.querySelectorAll("video[data-poster]")];
  if (!videos.length) return;
  if (!("IntersectionObserver" in window)) { videos.forEach(poe); return; }
  const io = new IntersectionObserver((entradas) => {
    entradas.forEach((e) => { if (e.isIntersecting) { poe(e.target); io.unobserve(e.target); } });
  }, { rootMargin: "1200px 0px" });
  videos.forEach((v) => io.observe(v));
})();
