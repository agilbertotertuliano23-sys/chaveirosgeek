"use strict";

(() => {
  const select = document.querySelector("#category-select");
  if (!select) return;

  const META = {
    "originais": {
      icone: "assets/categorias/icones/originais.webp",
      logo: "assets/categorias/logos/originais.webp",
      tag: "Coleção autoral",
      legenda: "Personagens, monstrinhos RPG, animais e ícones exclusivos do ateliê em contas de fusão.",
      cor: "#c0ef51"
    },
    "paisagem": {
      icone: "assets/categorias/icones/paisagem.webp",
      logo: "assets/categorias/logos/paisagem.webp",
      tag: "Tópico · Natureza",
      legenda: "Folhas, flores, árvores, nuvens, cogumelos e estrelas em miniaturas vibrantes de bolso.",
      cor: "#47d97a"
    },
    "itens": {
      icone: "assets/categorias/icones/itens.webp",
      logo: "assets/categorias/logos/itens.webp",
      tag: "Tópico · Colecionáveis",
      legenda: "Controles retrô, Game Boy, fliperamas, poções, doces e relíquias clássicas do arcade.",
      cor: "#b5a7f0"
    },
    "diversidade": {
      icone: "assets/categorias/icones/diversidade.webp",
      logo: "assets/categorias/logos/diversidade.webp",
      tag: "Tópico · Personagens",
      legenda: "Animais fofos, capivaras, salsichas, robôs, monstrinhos e criaturas cheias de personalidade.",
      cor: "#ff9767"
    },
    "Pokémon": {
      icone: "assets/categorias/icones/pokemon.webp",
      logo: "assets/categorias/logos/pokemon.webp",
      tag: "Universo · Pixel",
      legenda: "Clássicos de Kanto e favoritos dos fãs montados conta por conta.",
      cor: "#ffd633"
    },
    "South Park": {
      icone: "assets/categorias/icones/south-park.webp",
      logo: "assets/categorias/logos/south-park.webp",
      tag: "Universo · Pixel",
      legenda: "A turma clássica de South Park em chaveiros de contas coloridas.",
      cor: "#e09f6d"
    },
    "Sonic": {
      icone: "assets/categorias/icones/sonic.webp",
      logo: "assets/categorias/logos/sonic.webp",
      tag: "Universo · Pixel e Acrílico",
      legenda: "Velocidade retrô de Green Hill em pixel art e edição acrílica colecionável.",
      cor: "#3b9eff"
    },
    "Sanrio": {
      icone: "assets/categorias/icones/sanrio.webp",
      logo: "assets/categorias/logos/sanrio.webp",
      tag: "Universo · Sanrio",
      legenda: "Hello Kitty, Kuromi e My Melody com acabamento caprichado conta por conta.",
      cor: "#ff78b8"
    },
    "Dragon Ball": {
      icone: "assets/categorias/icones/dragon-ball.webp",
      logo: "assets/categorias/logos/dragon-ball.webp",
      tag: "Universo · 12 modelos 3D",
      legenda: "Goku, Vegeta, Gohan, Piccolo e transformações lendárias em pixel art de contas.",
      cor: "#ff9e2c"
    },
    "Ben 10": {
      icone: "assets/categorias/icones/ben-10.webp",
      logo: "assets/categorias/logos/ben-10.webp",
      tag: "Universo · 22 modelos 3D",
      legenda: "Ben Clássico, Força Alienígena e todos os aliens icônicos do Omnitrix em 3D.",
      cor: "#46e068"
    },
    "Tartarugas Ninja": {
      icone: "assets/categorias/icones/tartarugas-ninja.webp",
      logo: "assets/categorias/logos/tartarugas-ninja.webp",
      tag: "Universo · 5 modelos 3D",
      legenda: "Leonardo, Michelangelo, Donatello, Raphael e Mestre Splinter prontos para a ação.",
      cor: "#7ee04a"
    },
    "Scooby-Doo": {
      icone: "assets/categorias/icones/scooby-doo.webp",
      logo: "assets/categorias/logos/scooby-doo.webp",
      tag: "Universo · 5 modelos 3D",
      legenda: "Scooby, Salsicha, Velma, Fred e Daphne em chaveiros retrô da Máquina do Mistério.",
      cor: "#46d4be"
    },
    "Terror": {
      icone: "assets/categorias/icones/terror.webp",
      logo: "assets/categorias/logos/terror.webp",
      tag: "Universo · 20 modelos 3D",
      legenda: "Clássicos do cinema de terror em versão colecionável pixel art de contas.",
      cor: "#ff4c5b"
    },
    "Animes & Games": {
      icone: "assets/categorias/icones/animes-games.webp",
      logo: "assets/categorias/logos/animes-games.webp",
      tag: "Universo · Crossovers 3D",
      legenda: "Hollow Knight, Miles Morales, Monstros S.A., Jujutsu, One Piece, God of War, Cuphead e mais.",
      cor: "#66c7ff"
    }
  };

  const covers = [...select.options].map(option => {
    const info = META[option.value] || {};
    return {
      valor: option.value,
      nome: option.textContent,
      sprite: window.CAPAS_PIXEL[option.value],
      icone: info.icone || "",
      logo: info.logo || "",
      tag: info.tag || "Categoria",
      legenda: info.legenda || "",
      cor: info.cor || "#c0ef51"
    };
  });

  // Faixa individual da categoria ativa: ícone + logo tipográfico PNG + legenda dedicada
  const banner = document.createElement("div");
  banner.className = "cat-banner";
  banner.setAttribute("aria-live", "polite");
  const logoWrap = document.createElement("div");
  logoWrap.className = "cat-banner-visual";
  const bannerIcon = document.createElement("img");
  bannerIcon.className = "cat-banner-emblem";
  bannerIcon.alt = "";
  bannerIcon.decoding = "async";
  const bannerLogo = document.createElement("img");
  bannerLogo.className = "cat-banner-logo";
  bannerLogo.decoding = "async";
  logoWrap.append(bannerIcon, bannerLogo);

  const bannerCopy = document.createElement("div");
  bannerCopy.className = "cat-banner-copy";
  const bannerTag = document.createElement("span");
  bannerTag.className = "cat-banner-tag";
  const bannerLegend = document.createElement("p");
  bannerLegend.className = "cat-banner-legend";
  bannerCopy.append(bannerTag, bannerLegend);
  banner.append(logoWrap, bannerCopy);

  function updateBanner(index) {
    const item = covers[index] || covers[0];
    if (!item) return;
    banner.style.setProperty("--cat-accent", item.cor);
    if (item.icone) {
      bannerIcon.src = item.icone;
      bannerIcon.hidden = false;
    } else {
      bannerIcon.hidden = true;
    }
    if (item.logo) {
      bannerLogo.src = item.logo;
      bannerLogo.alt = item.nome;
      bannerLogo.hidden = false;
    } else {
      bannerLogo.hidden = true;
    }
    bannerTag.textContent = item.tag;
    bannerLegend.textContent = item.legenda;
    banner.classList.remove("is-cat-swap");
    void banner.offsetWidth;
    banner.classList.add("is-cat-swap");
  }

  let fromCarousel = false;
  const carousel = window.criarCarrossel({
    itens: covers,
    inicial: select.selectedIndex,
    aoEscolher(index) {
      updateBanner(index);
      if (index === select.selectedIndex) return;
      select.selectedIndex = index;
      fromCarousel = true;
      select.dispatchEvent(new Event("change", {bubbles: true}));
      fromCarousel = false;
    }
  });
  // o quadro de descrição da categoria (banner) saiu da página a pedido do usuário (03/12): só o carrossel entra
  document.querySelector("#mostruario").after(carousel.el);
  updateBanner(select.selectedIndex);

  select.addEventListener("change", () => {
    updateBanner(select.selectedIndex);
    if (!fromCarousel) carousel.ir(select.selectedIndex);
  });
})();
