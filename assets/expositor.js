"use strict";

const productDisplay = (() => {
  const board = document.querySelector("#expositor");
  const title = board.querySelector("#display-title");
  const family = board.querySelector("#display-family");
  const films = [...board.querySelectorAll("video[data-shot]")];
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  let inView = !("IntersectionObserver" in window);
  let selectedId;

  function syncMotion() {
    const play = inView && !document.hidden && !reducedMotion.matches;
    keychainViewer.animate(play);
    for (const film of films) {
      if (!play || !selectedId) {
        film.pause();
        continue;
      }
      const src = "assets/3d/filmes/" + selectedId + "/" + film.dataset.shot + ".mp4";
      if (film.getAttribute("src") !== src) film.src = src;
      film.play().catch(() => { /* O primeiro quadro permanece disponível. */ });
    }
  }

  if ("IntersectionObserver" in window) {
    new IntersectionObserver(([entry]) => {
      inView = entry.isIntersecting;
      syncMotion();
    }).observe(board);
  }
  document.addEventListener("visibilitychange", syncMotion);
  reducedMotion.addEventListener("change", syncMotion);

  return {
    render(product, navigate) {
      if (selectedId !== product.id) {
        selectedId = product.id;
        title.textContent = product.name;
        family.textContent = product.family || (product.pixel ? "Pixel Club" : "Coleção Arcade");
        for (const film of films) {
          film.pause();
          film.removeAttribute("src");
          film.poster = "assets/3d/filmes/" + selectedId + "/" + film.dataset.shot + ".webp";
          film.load();
          film.setAttribute("aria-label", product.name + " — " + film.parentElement.querySelector("figcaption").textContent);
        }
        keychainViewer.select(product);
        syncMotion();
        board.product = product;
        board.dispatchEvent(new CustomEvent("produto", {detail: product}));
      }
      if (navigate) {
        board.focus({preventScroll: true});
        board.scrollIntoView({block: "start"});
      }
    }
  };
})();
