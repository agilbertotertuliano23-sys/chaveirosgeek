"use strict";

// Botões e menu em estilo pixel: estouro de pixels no clique e menu que acompanha a seção.
(() => {
  const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)");
  const buttons = ".cta, .dark-button, .look-link, .drop-toggle, .favorites, .size-chip, .roster-open";
  const colors = ["#beff49", "#bf9bff", "#ffffff", "#ff9259"];

  function burst(x, y) {
    const layer = document.createElement("span");
    layer.className = "px-burst";
    layer.style.left = x + "px";
    layer.style.top = y + "px";
    for (let i = 0; i < 10; i++) {
      const bit = document.createElement("i");
      const angle = (Math.PI * 2 * i) / 10 + Math.random() * .4;
      const distance = 22 + Math.random() * 26;
      bit.style.setProperty("--x", Math.round(Math.cos(angle) * distance / 4) * 4 + "px");
      bit.style.setProperty("--y", Math.round(Math.sin(angle) * distance / 4) * 4 + "px");
      bit.style.background = colors[i % colors.length];
      layer.append(bit);
    }
    document.body.append(layer);
    setTimeout(() => layer.remove(), 520);
  }

  document.addEventListener("click", event => {
    if (reduceMotion.matches) return;
    const target = event.target.closest(buttons);
    if (!target) return;
    const box = target.getBoundingClientRect();
    const x = event.clientX || box.left + box.width / 2;
    const y = event.clientY || box.top + box.height / 2;
    burst(x + scrollX, y + scrollY);
  });

  // Menu: marca o link da seção que está na tela.
  const links = [...document.querySelectorAll(".top nav a[href^='#']")];
  const sections = links.map(link => document.querySelector(link.getAttribute("href"))).filter(Boolean);
  if (!("IntersectionObserver" in window) || !sections.length) return;

  const visible = new Map();
  const observer = new IntersectionObserver(entries => {
    for (const entry of entries) visible.set(entry.target, entry.isIntersecting ? entry.intersectionRatio : 0);
    let best = null;
    let ratio = 0;
    for (const [section, value] of visible) if (value > ratio) { best = section; ratio = value; }
    for (const link of links) {
      if (best && link.getAttribute("href") === "#" + best.id) link.setAttribute("aria-current", "true");
      else link.removeAttribute("aria-current");
    }
  }, {threshold: [0, .15, .35, .6]});
  sections.forEach(section => observer.observe(section));
})();
