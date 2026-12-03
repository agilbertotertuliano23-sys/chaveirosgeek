"use strict";

const descriptions = {
  "pocket-player": "Um portátil em miniatura, com carcaça verde translúcida, botões roxos e um coração de pixel aceso na tela.",
  "ghost-byte": "Um fantasminha de acrílico roxo. Os olhos claros e o contorno em degraus lembram os labirintos das máquinas de arcade.",
  "cherry-combo": "Duas cerejas de pixel penduradas pela haste verde. Um pequeno bônus de fase para levar no bolso."
};
const products = new Map();
for (const link of document.querySelectorAll("[data-product]")) {
  const img = link.querySelector("img");
  const model = link.dataset.model;
  const filmDir = "assets/3d/filmes/" + link.dataset.product + "/";
  const shots = Object.fromEntries(["frente", "direita", "esquerda", "verso", "topo", "base"].map(shot =>
        [shot, { video: filmDir + shot + ".mp4", poster: filmDir + shot + ".webp" }]));
  products.set(link.dataset.product, {
    id: link.dataset.product,
    name: link.dataset.name,
    image: link.dataset.image,
    alt: img.alt,
    model: model || "assets/3d/" + link.dataset.product + ".glb",
    layered: Boolean(model),
    frame: link.dataset.frame ? JSON.parse(link.dataset.frame) : null,
    shots,
    family: link.dataset.family,
    pixel: link.dataset.family === "Pixel Club"
  });
}

const storageKey = "chaveirosgeek.arcade.favoritos";
function readFavorites() {
  try {
    const ids = JSON.parse(localStorage.getItem(storageKey));
    if (Array.isArray(ids)) return new Set(ids.filter(id => products.has(id)));
  } catch { /* A seleção também funciona em memória. */ }
  return new Set();
}
let saved = readFavorites();
const detail = document.querySelector("#detail-dialog");
const favorites = document.querySelector("#favorites-dialog");
const toggle = document.querySelector("#toggle-favorite");
const list = document.querySelector("#fav-list");
let selected = null;

function refresh() {
  document.querySelector("#count").textContent = saved.size;
  document.querySelector("#open-favorites").setAttribute("aria-label", "Favoritos, " + saved.size + " modelos salvos");
  toggle.querySelector("span").textContent = saved.has(selected) ? "Remover dos favoritos" : "Salvar nos favoritos";
  toggle.setAttribute("aria-pressed", String(saved.has(selected)));
  list.replaceChildren();
  if (!saved.size) {
    const message = document.createElement("p");
    message.textContent = "Sua lista está vazia. Abra um modelo da coleção e toque em “Salvar nos favoritos”.";
    const explore = document.createElement("a");
    explore.href = "#colecao";
    explore.className = "cta";
    explore.textContent = "Explorar coleção";
    explore.addEventListener("click", () => favorites.close());
    list.append(message, explore);
  }
  for (const id of saved) {
    const item = products.get(id);
    const row = document.createElement("div");
    row.className = "fav-row";
    const image = new Image();
    image.src = item.image;
    image.alt = "";
    const label = document.createElement("a");
    label.href = "#" + id;
    label.textContent = item.name;
    label.addEventListener("click", event => {
      if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      favorites.close();
      selectProduct(id);
    });
    const remove = document.createElement("button");
    remove.textContent = "Remover";
    remove.setAttribute("aria-label", "Remover " + item.name + " dos favoritos");
    remove.addEventListener("click", () => {
      setSaved(id, false);
      (list.querySelector("button, a") || favorites.querySelector(".dismiss")).focus();
    });
    row.append(image, label, remove);
    list.append(row);
  }
}

function setSaved(id, enabled) {
  if (enabled) saved.add(id);
  else saved.delete(id);
  try { localStorage.setItem(storageKey, JSON.stringify([...saved])); } catch { /* Armazenamento indisponível. */ }
  refresh();
}

function selectProduct(id, navigate = true) {
  const product = products.get(id);
  if (!product) return;
  selected = id;
  for (const link of document.querySelectorAll("[data-product]")) {
    const active = link.dataset.product === id;
    if (link.classList.contains("pixel-model")) link.setAttribute("aria-pressed", String(active));
    else if (active) link.setAttribute("aria-current", "true");
    else link.removeAttribute("aria-current");
  }
  productDisplay.render(product, navigate);
}

function showProduct(id) {
  const product = products.get(id);
  if (!product) return;
  selected = id;
  const image = document.querySelector("#detail-img");
  image.src = product.image;
  image.alt = product.alt;
  detail.toggleAttribute("data-pixel", product.pixel);
  document.querySelector("#detail-collection").textContent = product.family || (product.pixel ? "Pixel Club" : "Coleção Arcade");
  const download = document.querySelector("#download-png");
  download.hidden = !product.image.endsWith(".png");
  if (!download.hidden) {
    download.href = product.image;
    download.download = id + ".png";
  } else {
    download.removeAttribute("href");
  }
  document.querySelector("#detail-name").textContent = product.name;
  const baixarModelo = document.querySelector("#download-model"); // o botão de baixar o .glb saiu da página
  if (baixarModelo) baixarModelo.href = product.model;
  document.querySelector("#detail-desc").textContent = descriptions[id] || window.keychainBios?.get(id) || (product.family ? product.alt : product.alt + ", em contas de fusão com argola metálica.");
  refresh();
  detail.showModal();
}

for (const link of document.querySelectorAll("[data-product], a.scene-product")) {
  link.addEventListener("click", event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    selectProduct(link.dataset.product || link.hash.slice(1));
  });
}
toggle.addEventListener("click", () => setSaved(selected, !saved.has(selected)));
document.querySelector("#open-detail")?.addEventListener("click", () => showProduct(selected));
document.querySelector("#look-ghost")?.addEventListener("click", () => selectProduct("ghost-byte"));
const favoriteDetails = document.querySelector("#favorite-details");
favoriteDetails.addEventListener("click", () => {
  favorites.close();
  showProduct(selected);
});
for (const button of document.querySelectorAll("#open-favorites, #review-favorites")) {
  button.addEventListener("click", () => {
    favoriteDetails.textContent = "Detalhes de " + products.get(selected).name;
    favorites.showModal();
  });
}
for (const dialog of [detail, favorites]) {
  dialog.querySelector(".dismiss").addEventListener("click", () => dialog.close());
  dialog.addEventListener("click", event => {
    if (event.target !== dialog) return;
    const box = dialog.getBoundingClientRect();
    if (event.clientX < box.left || event.clientX > box.right || event.clientY < box.top || event.clientY > box.bottom) dialog.close();
  });
}
window.addEventListener("storage", event => {
  if (event.key === storageKey || event.key === null) {
    saved = readFavorites();
    refresh();
  }
});
const initialProduct = location.hash.slice(1);
if (products.has(initialProduct)) selectProduct(initialProduct);
else selectProduct("raposa", false);
window.addEventListener("hashchange", () => {
  const id = location.hash.slice(1);
  if (products.has(id)) selectProduct(id);
});
refresh();
