"use strict";

(() => {
  const grid = document.querySelector("#drop-grid");
  const entries = [...grid.querySelectorAll("[data-product]")];
  const filter = document.querySelector("#category-select");
  const count = document.querySelector("#catalog-count");
  const categories = new Map([...filter.options].map(option => [option.value, []]));
  for (const card of entries) {
    for (const category of card.dataset.categories.split("|")) {
      categories.get(category).push(card);
    }
  }

  function renderCatalog() {
    const cards = categories.get(filter.value);
    const selectedId = document.querySelector("#expositor").product?.id;
    for (const card of cards) {
      card.hidden = false;
      if (card.dataset.product === selectedId) card.setAttribute("aria-current", "true");
      else card.removeAttribute("aria-current");
    }
    grid.replaceChildren(...cards);
    count.textContent = cards.length + (cards.length === 1 ? " modelo" : " modelos");
  }
  filter.addEventListener("change", renderCatalog);
  renderCatalog();

  const bios = new Map([
    ["raposa", "O gorro azul cai sobre as orelhas, e a ponta branca da cauda aparece ao lado da jaqueta. As contas laranja dão à raposa sua silhueta de fliperama."],
    ["panda", "O capuz mostarda deixa as orelhas pretas à mostra. Poucas contas escuras desenham o olhar do panda contra o rosto quase todo branco."],
    ["guaxinim", "O chapéu verde e o colete cáqui fazem o guaxinim parecer pronto para uma trilha. A cauda listrada se curva para fora do contorno da peça."],
    ["astronauta", "O visor azul ocupa quase todo o capacete. As contas lilás separam as placas brancas do traje e dão forma às luvas e às botas."],
    ["visitante", "Três olhos dividem o rosto verde-menta. Duas antenas e um macacão ameixa completam o visitante, mesmo nessa escala de bolso."],
    ["robo", "Dois olhos azuis acendem o visor escuro. Entre a antena e os pés, fileiras de contas alaranjadas desenham as juntas do robô."],
    ["dragao", "Os chifres claros destacam a cabeça verde de perfil. A barriga em tom mais suave e a curva da cauda deixam a silhueta do dragão fácil de reconhecer."],
    ["gato", "Uma estrela dourada marca a dobra do chapéu violeta. Por baixo da aba, os olhos claros aparecem primeiro no rosto escuro do gato."],
    ["guardiao", "O chapéu de cogumelo tem pintas claras e uma copa maior que o corpo. A capa de folhas verdes emoldura o rosto do pequeno guardião."],
    ["aventureiro", "O pompom vermelho arremata o gorro azul. O casaco cor de ferrugem e as botas escuras formam o uniforme de inverno do aventureiro."]
  ]);
  window.keychainBios = bios;

  const palettes = new Map([
    ["raposa", ["#f06c1f", "#1e63bf", "#f5eee3", "#1d2638"]],
    ["panda", ["#f3f2ed", "#d89c28", "#202126", "#7a5320"]],
    ["guaxinim", ["#439457", "#c6a56e", "#767b87", "#23252d"]],
    ["astronauta", ["#3db4f2", "#eef1f8", "#8d7ae6", "#23253b"]],
    ["visitante", ["#7ce8b4", "#703784", "#f5f6fb", "#251c38"]],
    ["robo", ["#f08422", "#35d4e0", "#b6bcc8", "#232229"]],
    ["dragao", ["#4eb85c", "#a7df7c", "#f3dfb1", "#203324"]],
    ["gato", ["#6c47c2", "#f6cb46", "#2d2a3d", "#e4e3f2"]],
    ["guardiao", ["#e24e3b", "#61a84f", "#f6ebd4", "#473226"]],
    ["aventureiro", ["#266fc4", "#d94a38", "#b95628", "#22242d"]]
  ]);

  // os 10 clássicos + os personagens gerados do catálogo (assets/selecao/catalogo.js); as imagens de cada um saem de
  // tools/render_palco_lado.py --catalogo. Objetos que não são personagem ficam de fora.
  const NAO_PERSONAGEM = new Set(["Taça da Copa", "Coroa pixel", "Game Boy Clássico", "Presente Retrô", "Morango Pixel",
    "Árvore Pixel", "Nuvem Fofa", "Arco-Íris Pixel", "Planeta Saturno", "Chapéu Estelar"]);
  const gerados = (window.SELECAO_CHAVEIROS || [])
    .filter(item => !NAO_PERSONAGEM.has(item.nome))
    .map(item => item.modelo.slice("assets/".length, -4).replaceAll("/", "-"))
    .filter(id => products.has(id));
  const ids = [...bios.keys(), ...gerados];
  const statPersonagens = document.querySelector(".intro-stats span");
  if (statPersonagens) statPersonagens.textContent = ids.length + " PERSONAGENS";
  const totalEl = document.querySelector("#roster-total");
  if (totalEl) totalEl.textContent = "/ " + String(ids.length).padStart(4, "0");

  // cores do personagem lidas da própria imagem do card (os gerados não têm paleta escrita à mão)
  function paletaDaImagem(img) {
    try {
      const cv = document.createElement("canvas");
      cv.width = 28; cv.height = 40;
      const c = cv.getContext("2d", {willReadFrequently: true});
      c.drawImage(img, 0, 0, cv.width, cv.height);
      const px = c.getImageData(0, 0, cv.width, cv.height).data;
      const conta = new Map();
      for (let i = 0; i < px.length; i += 4) {
        if (px[i + 3] < 200) continue;
        const r = px[i], g = px[i + 1], b = px[i + 2];
        if (Math.max(r, g, b) - Math.min(r, g, b) < 14 && r > 170) continue; // argola prateada
        const k = (r >> 5) << 6 | (g >> 5) << 3 | (b >> 5);
        const e = conta.get(k) || {n: 0, r: 0, g: 0, b: 0};
        e.n++; e.r += r; e.g += g; e.b += b;
        conta.set(k, e);
      }
      const cores = [];
      for (const e of [...conta.values()].sort((a, b) => b.n - a.n)) {
        const cor = [e.r / e.n, e.g / e.n, e.b / e.n].map(Math.round);
        if (cores.every(o => Math.hypot(o[0] - cor[0], o[1] - cor[1], o[2] - cor[2]) > 70)) cores.push(cor);
        if (cores.length === 4) break;
      }
      return cores.length ? cores.map(c => "rgb(" + c.join(" ") + ")") : null;
    } catch (err) {
      return null;
    }
  }
  const rail = document.querySelector(".roster-rail");
  const portraitImage = document.querySelector("#roster-image");
  const name = document.querySelector("#roster-name");
  const family = document.querySelector("#roster-family");
  const open = document.querySelector("#roster-open");
  const codeEl = document.querySelector("#roster-code");
  const indexEl = document.querySelector("#roster-index");
  const searchIdEl = document.querySelector("#roster-search-id");
  const stampMetaEl = document.querySelector("#roster-stamp-meta");
  const traitsEl = document.querySelector("#roster-traits");
  const swatchesEl = document.querySelector("#roster-swatches");
  const favBtn = document.querySelector("#roster-fav");
  const downloadLink = document.querySelector("#roster-download");
  const saveAllBtn = document.querySelector("#roster-save-all");
  const bagBtn = document.querySelector("#roster-bag-btn");
  const bagCountEl = document.querySelector("#roster-bag-count");
  const jump3dBtn = document.querySelector("#roster-jump-3d");
  const globalCount = document.querySelector("#count");
  const openFavoritesBtn = document.querySelector("#open-favorites");

  let current = 0;

  function serialOf(index) {
    return String(index + 1).padStart(4, "0");
  }

  function syncFavoriteUI() {
    if (typeof saved === "undefined") return;
    const id = ids[current];
    const isSaved = saved.has(id);
    if (favBtn) {
      favBtn.setAttribute("aria-pressed", String(isSaved));
      favBtn.textContent = isSaved ? "SALVO NOS FAVORITOS ✓" : "SALVAR NOS FAVORITOS";
    }
    if (bagCountEl) {
      bagCountEl.textContent = String(saved.size);
      bagCountEl.hidden = saved.size === 0;
    }
    if (saveAllBtn) {
      const allSaved = ids.every(item => saved.has(item));
      saveAllBtn.textContent = allSaved ? "✓ TODOS NOS FAVORITOS" : "+ SALVAR TODOS";
    }
  }

  const cards = ids.map((id, index) => {
    const product = products.get(id);
    const button = document.createElement("button");
    button.type = "button";
    button.className = "roster-card";
    button.title = product.name;
    button.setAttribute("aria-controls", "roster-image roster-name roster-code");
    button.setAttribute("aria-label", product.name);
    const img = new Image();
    img.alt = "";
    img.loading = "lazy"; // a seção fica longe do topo: carrega ao se aproximar
    img.src = "assets/palco/card/" + id + ".webp";
    const idTag = document.createElement("span");
    idTag.className = "roster-card-id";
    idTag.setAttribute("aria-hidden", "true");
    idTag.textContent = "#" + serialOf(index);
    button.append(img, idTag);
    button.addEventListener("click", () => choose(index));
    button.addEventListener("focus", () => choose(index));
    button.addEventListener("pointerenter", event => {
      if (event.pointerType === "mouse") choose(index);
    });
    rail.append(button);
    return button;
  });

  // a imagem grande sempre carrega ao escolher (o card pode estar fora da tela, ainda sem carregar)
  portraitImage.addEventListener("load", () => {
    const id = ids[current];
    if (palettes.has(id) || !portraitImage.currentSrc.includes("/" + id + ".webp")) return;
    const cores = paletaDaImagem(portraitImage);
    if (cores) { palettes.set(id, cores); pintaPaleta(id); }
  });

  function pintaPaleta(id) {
    if (!swatchesEl) return;
    const colors = palettes.get(id) || ["#ffffff", "#72ffe0", "#7c6bf8", "#161248"];
    swatchesEl.replaceChildren(...colors.map(color => {
      const swatch = document.createElement("span");
      swatch.style.background = color;
      return swatch;
    }));
  }

  function choose(index, reveal = false) {
    current = (index + ids.length) % ids.length;
    const id = ids[current];
    const product = products.get(id);
    const serial = serialOf(current);
    const familyLabel = product.family || "Pixel Club";

    portraitImage.src = "assets/palco/destaque/" + id + ".webp";
    portraitImage.alt = product.alt;
    name.textContent = product.name;
    family.textContent = familyLabel.toUpperCase();
    open.setAttribute("aria-label", "Ver " + product.name + " em 3D");
    open.href = "#" + id;

    if (codeEl) codeEl.textContent = "CG" + (current + 1);
    if (indexEl) indexEl.textContent = serial;
    if (searchIdEl) searchIdEl.textContent = "#" + serial;
    if (stampMetaEl) stampMetaEl.textContent = "#" + serial + " · COLEÇÃO ARCADE";

    if (traitsEl) {
      const traitItems = [
        familyLabel.toUpperCase(),
        (bios.has(id) ? id : product.name).toUpperCase(),
        "CONTAS 3D",
        "CAMADA ÚNICA",
        "ARGOLA INOX",
        "FEITO À MÃO"
      ];
      traitsEl.replaceChildren(...traitItems.map(text => {
        const li = document.createElement("li");
        li.textContent = text;
        return li;
      }));
    }

    pintaPaleta(id);

    if (downloadLink) {
      downloadLink.href = product.model;
      downloadLink.download = id + ".glb";
      downloadLink.setAttribute("aria-label", "Baixar modelo 3D de " + product.name);
    }

    cards.forEach((button, i) => button.setAttribute("aria-pressed", String(current === i)));
    syncFavoriteUI();

    if (reveal) {
      const selected = cards[current];
      const left = selected.offsetLeft - (rail.clientWidth - selected.offsetWidth) / 2;
      rail.scrollTo({left, behavior: "smooth"});
    }
  }

  for (const button of document.querySelectorAll("[data-roster-step]")) {
    button.addEventListener("click", () => choose(current + Number(button.dataset.rosterStep), true));
  }
  rail.addEventListener("keydown", event => {
    const steps = {ArrowLeft: current - 1, ArrowRight: current + 1, Home: 0, End: ids.length - 1};
    if (!(event.key in steps)) return;
    event.preventDefault();
    choose(steps[event.key], true);
    cards[current].focus({preventScroll: true});
  });

  open.addEventListener("click", event => {
    if (event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    selectProduct(ids[current]);
  });

  if (jump3dBtn) {
    jump3dBtn.addEventListener("click", () => selectProduct(ids[current]));
  }

  if (favBtn) {
    favBtn.addEventListener("click", () => {
      if (typeof setSaved !== "function" || typeof saved === "undefined") return;
      const id = ids[current];
      setSaved(id, !saved.has(id));
      syncFavoriteUI();
    });
  }

  if (saveAllBtn) {
    saveAllBtn.addEventListener("click", () => {
      if (typeof setSaved !== "function" || typeof saved === "undefined") return;
      const allSaved = ids.every(item => saved.has(item));
      for (const id of ids) setSaved(id, !allSaved);
      syncFavoriteUI();
    });
  }

  if (bagBtn && openFavoritesBtn) {
    bagBtn.addEventListener("click", () => openFavoritesBtn.click());
  }

  if (globalCount) {
    new MutationObserver(syncFavoriteUI).observe(globalCount, {childList: true, characterData: true, subtree: true});
  }

  choose(0);
})();
