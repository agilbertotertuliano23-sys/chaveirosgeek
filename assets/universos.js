"use strict";

/* Seção "Seu universo": carrossel de bolinhas (assets/carrossel.js) com os universos de
   assets/universos-dados.js. O universo do meio mostra os personagens e o botão de encomenda. */
(() => {
  const secao = document.querySelector("#universos");
  const anteriores = window.UNIVERSOS;
  const animes = window.ANIMES_CHAVEIROS.map(peca => {
    const anterior = anteriores.find(u => u.id === peca.id);
    const outros = (anterior?.itens || []).filter(it =>
      it.nome.localeCompare(peca.nome, "pt-BR", { sensitivity: "base" }) !== 0);
    return { id: peca.id, nome: peca.serie, capa: peca.src, capaPixel: true,
      cor: anterior?.cor || "#c6fc48", itens: [{ ...peca, pixel: true }, ...outros] };
  });
  const lista = [...animes, ...anteriores.filter(u => !animes.some(a => a.id === u.id))];
  if (!secao || !lista?.length || !window.criarCarrossel) return;
  const lugar = secao.querySelector(".universes-orbit");
  const painel = secao.querySelector(".universe-panel");

  const mostrar = u => {
    painel.classList.remove("is-in");
    painel.replaceChildren();
    const titulo = document.createElement("h3");
    titulo.innerHTML = `${u.nome} <em>sob encomenda.</em>`;
    const texto = document.createElement("p");
    texto.textContent = "Escolha um personagem para explorar o chaveiro em 3D ou assistir ao giro.";
    const grade = document.createElement("ul");
    grade.className = "universe-cast";
    u.itens.forEach((it, i) => {
      const li = document.createElement("li");
      li.style.setProperty("--i", i);
      li.style.setProperty("--c", u.cor);
      const img = document.createElement("img");
      img.src = it.src; img.width = it.w; img.height = it.h; img.alt = it.nome; img.loading = "lazy"; img.decoding = "async";
      if (it.pixel) img.classList.add("is-pixel");
      const link = document.createElement("a");
      link.href = it.src.replace(/\.webp$/, ".glb");
      link.dataset.iconModel = it.nome;
      link.setAttribute("aria-label", "Ver " + it.nome + " em 3D");
      link.title = link.getAttribute("aria-label");
      link.append(img);
      li.append(link);
      grade.append(li);
    });
    const pedir = document.createElement("a");
    pedir.className = "universe-order";
    pedir.href = "#precos";
    pedir.textContent = `Encomendar ${u.nome}`; // sem seta de texto: no celular ela vira emoji
    painel.append(titulo, texto, grade, pedir);
    painel.style.setProperty("--c", u.cor);
    requestAnimationFrame(() => painel.classList.add("is-in"));
  };

  const carrossel = window.criarCarrossel({
    itens: lista.map(u => ({ nome: u.nome, img: u.capa, cor: u.cor, pixel: u.capaPixel })),
    rotulo: "Universos",
    tamanho: 132,
    aoEscolher: i => mostrar(lista[i])
  });
  lugar.append(carrossel.el);
})();
