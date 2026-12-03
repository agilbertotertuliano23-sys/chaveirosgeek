// Número do WhatsApp da loja, só dígitos com DDI e DDD (ex.: "5581999999999").
// Vazio: o botão de encomenda leva às dúvidas.
const WHATSAPP = "";

// Tabela de preços: escolher o tamanho atualiza o pedido.
const priceRows = document.querySelectorAll(".price-row");
const chosenSize = document.querySelector("#chosen-size");
const orderLink = document.querySelector("#order-link");

function updateOrder(row) {
  priceRows.forEach((item) => item.setAttribute("aria-pressed", String(item === row)));
  const size = row.dataset.size;
  const price = row.dataset.price;
  chosenSize.textContent = size + " · " + price;

  if (WHATSAPP) {
    const message = "Olá! Quero encomendar um chaveiro tamanho " + size + " (" + price + ").";
    orderLink.href = "https://wa.me/" + WHATSAPP + "?text=" + encodeURIComponent(message);
    orderLink.target = "_blank";
    orderLink.rel = "noopener";
  }
}

priceRows.forEach((row) => row.addEventListener("click", () => updateOrder(row)));
if (priceRows.length) updateOrder(priceRows[1]);
