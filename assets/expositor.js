"use strict";

const productDisplay = (() => {
  const board = document.querySelector("#expositor");
  const title = board.querySelector("#display-title");
  const family = board.querySelector("#display-family");
  const films = [...board.querySelectorAll("video[data-shot]")];
  const cards = [...board.querySelectorAll(".display-film[data-view]")];
  const emblem = board.querySelector(".display-emblem");
  const detailTrigger = board.querySelector("#open-detail");
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
  let inView = !("IntersectionObserver" in window);
  let current;

  function activateCard(card) {
    const view = card.dataset.view;
    if (!view) return;
    const [azimuth, polar] = view.split(" ");
    for (const item of cards) item.classList.toggle("is-active", item === card);
    if (typeof keychainViewer.setAngle === "function") keychainViewer.setAngle(azimuth, polar);
  }
  for (const card of cards) {
    card.addEventListener("click", () => activateCard(card));
    card.addEventListener("keydown", event => {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        activateCard(card);
      }
    });
  }
  if (emblem && detailTrigger) {
    emblem.addEventListener("click", () => detailTrigger.click());
  }

  function syncMotion() {
    const play = inView && !document.hidden && !reducedMotion.matches;
    keychainViewer.animate(play);
    for (const film of films) {
      const shot = current?.shots[film.dataset.shot];
      if (!shot || !inView || document.hidden) {
        film.pause();
        continue;
      }
      if (film.getAttribute("src") !== shot.video) film.src = shot.video;
      if (play) film.play().catch(() => { /* O giro também pode ser iniciado pelos controles. */ });
      else film.pause();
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
      if (current !== product) {
        current = product;
        title.textContent = product.name;
        family.textContent = product.family || (product.pixel ? "Pixel Club" : "Coleção Arcade");
        for (const item of cards) item.classList.remove("is-active");
        for (const film of films) {
          const shot = product.shots[film.dataset.shot];
          film.pause();
          film.removeAttribute("src");
          film.parentElement.hidden = !shot;
          if (shot) film.poster = shot.poster;
          else film.removeAttribute("poster");
          film.load();
          film.controls = !!shot && reducedMotion.matches;
          film.tabIndex = film.controls ? 0 : -1;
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
