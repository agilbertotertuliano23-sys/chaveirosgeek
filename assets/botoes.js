/* Botões de texto do site no modelo dos botões do portfólio (bloco lima com seta à esquerda; no hover o bloco
   corre até a ponta direita e o texto troca de lado e rola), com a marca dos chaveiros: a seta é feita de 9 contas
   de fusão (com furo) que derretem e se fundem no hover. Estilos em assets/botoes.css.
   Remonta só o miolo do botão (os scripts do site mexem no href destes botões, não no texto).
   Fica de fora o #toggle-favorite: app.js reescreve o texto dele a cada clique. */
(() => {
  const ALVOS = [".atelier-more", ".processo-ir", ".arena-btn", "#order-link", "#display-order", "#open-detail"];
  const COMPACTOS = ["#display-order", "#open-detail"];
  // seta em pixel numa grade 5x5: [coluna, linha]
  const SETA = [[2, 0], [3, 1], [0, 2], [1, 2], [2, 2], [3, 2], [4, 2], [3, 3], [2, 4]];
  const contas = SETA.map(([c, r]) =>
    `<rect class="bt-conta" x="${(0.4 + c * 4).toFixed(1)}" y="${(0.4 + r * 4).toFixed(1)}" width="3.2" height="3.2" style="--c:${c}"/>`
  ).join("");
  const seta = `<svg viewBox="0 0 20 20" aria-hidden="true" focusable="false">${contas}</svg>`;

  document.querySelectorAll(ALVOS.join(",")).forEach((el) => {
    if (el.classList.contains("bt")) return;
    const copia = el.cloneNode(true);
    copia.querySelectorAll("svg, [aria-hidden='true']").forEach((n) => n.remove());
    const rotulo = copia.textContent.replace(/[→↗›>]+\s*$/, "").replace(/\s+/g, " ").trim();
    if (!rotulo) return;
    el.classList.add("bt");
    if (el.classList.contains("is-ghost")) el.classList.add("bt--ghost");
    if (COMPACTOS.some((s) => el.matches(s))) el.classList.add("bt--compacto");
    el.innerHTML = `<span class="bt-ico" aria-hidden="true">${seta}</span>` +
      `<span class="bt-txt"><span class="bt-roll"><span></span><span aria-hidden="true"></span></span></span>`;
    el.querySelectorAll(".bt-roll > span").forEach((s) => { s.textContent = rotulo; });
  });
})();
