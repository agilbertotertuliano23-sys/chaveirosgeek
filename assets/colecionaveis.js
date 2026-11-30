"use strict";

(() => {
  const grid = document.querySelector("#drop-grid");
  const editorial = grid.querySelector(".drop-editorial");
  const expand = document.querySelector("#drop-toggle");
  const featured = [
    "panda", "robo", "visitante", "astronauta", "raposa", "fantasma", "controle", "dragao",
    "gato", "cogumelo", "aventureiro", "fones", "guaxinim", "pocao", "guardiao", "estrela", "guitarra", "gema"
  ];
  const lineup = [...new Set([...featured, ...products.keys()])];
  const extra = [];

  function portrait(id) {
    return "assets/retratos/" + id + ".webp";
  }

  for (const [index, id] of lineup.entries()) {
    const product = products.get(id);
    const link = document.createElement("a");
    link.className = "drop-cell";
    link.href = "#" + id;
    link.dataset.exhibit = id;
    link.setAttribute("aria-label", "Ver " + product.name + " em 3D");
    const img = new Image();
    img.src = portrait(id);
    img.alt = "";
    img.loading = "lazy";
    img.decoding = "async";
    const label = document.createElement("span");
    label.textContent = product.name;
    link.append(img, label);
    if (index < 10) grid.insertBefore(link, editorial);
    else grid.append(link);
    if (index >= featured.length) {
      link.hidden = true;
      extra.push(link);
    }
  }
  document.querySelector("#drop-total").textContent = products.size;
  expand.addEventListener("click", () => {
    const open = expand.getAttribute("aria-expanded") !== "true";
    extra.forEach(link => { link.hidden = !open; });
    expand.setAttribute("aria-expanded", String(open));
    expand.textContent = open ? "Recolher mostruário" : "Ver os " + products.size + " modelos";
    if (open) extra[0]?.focus({preventScroll: true});
  });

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
  const ids = [...bios.keys()];
  const rail = document.querySelector(".roster-rail");
  const portraitImage = document.querySelector("#roster-image");
  const name = document.querySelector("#roster-name");
  const family = document.querySelector("#roster-family");
  const description = document.querySelector("#roster-description");
  const open = document.querySelector("#roster-open");
  let current = 0;
  const cards = ids.map((id, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "roster-card";
    button.setAttribute("aria-controls", "roster-image roster-name roster-description");
    const img = new Image();
    img.alt = "";
    img.loading = "lazy";
    img.src = portrait(id);
    const label = document.createElement("span");
    label.textContent = products.get(id).name;
    button.append(img, label);
    button.addEventListener("click", () => choose(index));
    button.addEventListener("focus", () => choose(index));
    button.addEventListener("pointerenter", event => {
      if (event.pointerType === "mouse") choose(index);
    });
    rail.append(button);
    return button;
  });

  function choose(index, reveal = false) {
    current = (index + ids.length) % ids.length;
    const id = ids[current];
    const product = products.get(id);
    portraitImage.src = portrait(id);
    portraitImage.alt = product.alt;
    name.textContent = product.name;
    family.textContent = product.family || "Pixel Club";
    description.textContent = bios.get(id);
    open.dataset.exhibit = id;
    open.href = "#" + id;
    cards.forEach((button, i) => button.setAttribute("aria-pressed", String(current === i)));
    if (reveal) {
      const selected = cards[current];
      const left = selected.offsetLeft - (rail.clientWidth - selected.offsetWidth) / 2;
      rail.scrollTo({left, behavior: "instant"});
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
  choose(0);

  for (const section of [grid, document.querySelector("#fichas")]) {
    section.addEventListener("click", event => {
      const link = event.target.closest("a[data-exhibit]");
      if (!link || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
      event.preventDefault();
      selectProduct(link.dataset.exhibit);
    });
  }
})();
