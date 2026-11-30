// Número do WhatsApp da loja, só dígitos com DDI e DDD (ex.: "5581999999999").
// Vazio: o botão de encomenda leva às dúvidas.
const WHATSAPP = "";

// Vídeos com transparência (WebM): o Safari não mostra o alfa, então lá entra a imagem parada.
const isSafari = /^((?!chrome|chromium|android|crios|fxios|edg).)*safari/i.test(navigator.userAgent);
if (isSafari) {
  document.querySelectorAll(".fun-video").forEach((video) => {
    const still = new Image();
    still.src = video.getAttribute("poster");
    still.alt = "";
    still.className = video.className;
    still.setAttribute("aria-hidden", "true");
    video.replaceWith(still);
  });
}

// Vídeos: tocam só quando aparecem na tela.
const interludes = document.querySelectorAll(".interlude video, video.fun-video");
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;

if (!reduceMotion && "IntersectionObserver" in window) {
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((entry) => {
      const video = entry.target;
      if (entry.isIntersecting) {
        if (video.preload === "none") video.preload = "auto";
        video.play().catch(() => {});
      } else {
        video.pause();
      }
    });
  }, { threshold: 0.25 });
  interludes.forEach((video) => observer.observe(video));
}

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
