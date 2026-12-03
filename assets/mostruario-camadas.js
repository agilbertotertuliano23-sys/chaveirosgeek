"use strict";

(() => {
  const grid = document.querySelector("#drop-grid");
  const paisagem = new Set(["folha", "girassol", "cacto", "cogumelo", "estrela"]);
  const personagens = new Set(["raposa", "robo", "visitante", "panda", "dragao", "astronauta",
    "fantasma", "aventureiro", "ghost-byte", "guaxinim", "gato", "guardiao"]);
  for (const link of grid.querySelectorAll("[data-product]")) {
    const id = link.dataset.product;
    const topic = paisagem.has(id) ? "paisagem" : personagens.has(id) ? "diversidade" : "itens";
    link.dataset.categories = "originais|" + topic;
  }
  const tiles = document.createDocumentFragment();
  for (const item of window.SELECAO_CHAVEIROS) {
    const preview = item.modelo.replace(/\.glb$/, ".preview.webp");

    const id = item.modelo.slice("assets/".length, -4).replaceAll("/", "-");
    const name = item.nome.charAt(0).toLocaleUpperCase("pt-BR") + item.nome.slice(1);
    const link = document.createElement("a");
    link.className = "specimen";
    link.href = "#" + id;
    link.dataset.product = id;
    link.dataset.name = name;
    link.dataset.family = item.serie;
    link.dataset.categories = item.categorias || item.serie;
    link.dataset.image = preview;
    link.dataset.model = item.modelo;
    if (item.quadro) link.dataset.frame = JSON.stringify(item.quadro);
    link.hidden = true;
    const image = new Image(220, 220);
    image.alt = name + ", chaveiro da coleção " + item.serie + " em contas de fusão.";
    image.loading = "lazy";
    image.decoding = "async";
    image.src = preview;
    const label = document.createElement("span");
    label.textContent = name;
    link.append(image, label);
    tiles.append(link);
  }
  grid.append(tiles);
})();
