"use strict";

// Ficha do expositor 3D (layout de apresentação de toy art): descrição em letra miúda,
// etiqueta vertical com a família e número da peça. Escuta o evento "produto" do expositor.js.
(() => {
  const board = document.querySelector("#expositor.is-ficha");
  if (!board) return;
  const desc = board.querySelector("#display-desc");
  const tag = board.querySelector("#ficha-vtag");
  const code = board.querySelector("#ficha-code");

  function show(product) {
    if (desc) {
      desc.textContent = window.keychainBios?.get(product.id)
        || (product.alt ? product.alt + ", em contas de fusão com argola metálica." : "");
    }
    if (tag) tag.textContent = product.family || (product.pixel ? "Pixel Club" : "Arcade");
    if (code) {
      const ids = [...document.querySelectorAll("[data-product]")].map(el => el.dataset.product);
      const pos = [...new Set(ids)].indexOf(product.id);
      code.textContent = "Nº " + String(pos < 0 ? 1 : pos + 1).padStart(2, "0");
    }
  }

  board.addEventListener("produto", event => show(event.detail));
  if (board.product) show(board.product);
})();
