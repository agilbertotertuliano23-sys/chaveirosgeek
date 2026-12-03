"use strict";

// Tamanho e preço na ficha do modelo selecionado na prancha.
(() => {
  // Tamanho que já vem marcado para cada modelo. Quem não está aqui abre em "Médio".
  // Ex.: coracao: "Pequeno", guitarra: "Grande"
  const DEFAULT_SIZE = {};

  const board = document.querySelector("#expositor");
  const chips = [...document.querySelectorAll(".size-chip")];
  const sizeLabel = document.querySelector("#display-size");
  const priceLabel = document.querySelector("#display-price");
  const order = document.querySelector("#display-order");
  if (!board || !chips.length) return;

  let current = null;

  function choose(chip) {
    for (const item of chips) item.setAttribute("aria-checked", String(item === chip));
    sizeLabel.textContent = chip.dataset.size;
    priceLabel.textContent = chip.dataset.price;

    const phone = typeof WHATSAPP !== "undefined" ? WHATSAPP : "";
    if (phone && current) {
      const message = "Olá! Quero encomendar o chaveiro " + current.name + ", tamanho " + chip.dataset.size + " (" + chip.dataset.price + ").";
      order.href = "https://wa.me/" + phone + "?text=" + encodeURIComponent(message);
      order.target = "_blank";
      order.rel = "noopener";
    }
  }

  function show(product) {
    current = product;
    order.setAttribute("aria-label", "Encomendar " + product.name);
    const size = DEFAULT_SIZE[product.id] || "Médio";
    choose(chips.find(chip => chip.dataset.size === size) || chips[1]);
  }

  chips.forEach((chip, index) => {
    chip.addEventListener("click", () => choose(chip));
    chip.addEventListener("keydown", event => {
      const step = {ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1}[event.key];
      if (!step) return;
      event.preventDefault();
      const next = chips[(index + step + chips.length) % chips.length];
      next.focus();
      choose(next);
    });
  });

  order.addEventListener("click", () => {
    if (order.getAttribute("href") === "#precos") order.closest("dialog").close();
  });
  board.addEventListener("produto", event => show(event.detail));
  if (board.product) show(board.product);
})();
