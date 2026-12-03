"use strict";

// Ficha do expositor 3D (layout de apresentação de toy art): descrição embaixo das seis vistas ("Sobre o modelo"),
// etiqueta vertical com a família e número da peça. Escuta o evento "produto" do expositor.js.
(() => {
  const board = document.querySelector("#expositor.is-ficha");
  if (!board) return;
  const desc = board.querySelector("#display-desc");
  const tag = board.querySelector("#ficha-vtag");
  const code = board.querySelector("#ficha-code");
  const nome = board.querySelector("#ficha-sobre-nome");
  const meta = board.querySelector("#ficha-sobre-meta");

  function show(product) {
    if (desc) {
      desc.textContent = window.keychainBios?.get(product.id)
        || (product.alt ? product.alt + ", em contas de fusão com argola metálica." : "");
    }
    const familia = product.family || (product.pixel ? "Pixel Club" : "Arcade");
    if (tag) tag.textContent = familia;
    const ids = [...document.querySelectorAll("[data-product]")].map(el => el.dataset.product);
    const pos = [...new Set(ids)].indexOf(product.id);
    const numero = "Nº " + String(pos < 0 ? 1 : pos + 1).padStart(2, "0");
    if (code) code.textContent = numero;
    // assinatura embaixo das vistas: nome do modelo + número · família
    if (nome && product.name) nome.textContent = product.name;
    if (meta) meta.textContent = numero + " · " + familia + " · Contas de fusão";
  }

  board.addEventListener("produto", event => show(event.detail));
  if (board.product) show(board.product);
})();
