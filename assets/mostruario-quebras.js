/* Quebras do Mostruário (#drop-grid), como o bloco de texto no meio da grade de um pôster de coleção: numa linha,
   dois espaços de card viram um bloco com uma animação em ASCII de traço fino e fundo recortado; os outros cards
   da linha continuam ao lado. Vídeos gerados por tools/ascii_recorte.py.
   - sorteio: a cada categoria escolhida as animações saem em ordem sorteada;
   - computador (4 colunas): 1 bloco de 2 espaços a cada ~3 linhas de cards (máx. 5), espalhados por igual, lado
     alternado: esquerda (2 primeiros espaços), direita (2 últimos), ...;
   - celular (2 colunas, pedido do usuário): a cada 3 linhas de chaveiros, uma linha com o vídeo num espaço e um
     chaveiro ao lado, lado alternado; quando passa de 5 blocos as animações se repetem (cópias, mesmo arquivo);
   - nunca na última linha: depois do bloco vem pelo menos uma linha inteira de cards (não cai em cima do vídeo
     do Mario, no canto inferior direito do #colecao); categoria com menos de 2 linhas fica sem vídeo;
   - refeito quando o filtro troca os cards (colecionaveis.js faz grid.replaceChildren) ou a grade muda de colunas;
   - entrada em mosaico de pixel (blocos grandes -> nítido), na ida e na volta: ao sair da tela o mosaico volta;
   - WebM com alfa (Chrome, Firefox, Edge); no Safari/iPhone, MP4 "-ios" com a transparência empilhada, montada
     por assets/alfa-safari.js (o mix-blend lighten de antes não vale no iOS: aparecia o quadrado); o mosaico
     usa o pôster;
   - movimento reduzido: só o pôster parado. Estilos em assets/mostruario-quebras.css. */
(() => {
  const grid = document.getElementById("drop-grid");
  if (!grid) return;
  const BLOCOS = [32, 24, 18, 13, 9, 6, 4, 3, 2, 1]; // tamanho do pixel do mosaico, passo a passo
  const PASSO = 70; // ms por passo do mosaico
  const V = "?v=fino1";
  const ANIM = [
    { nome: "inosuke", w: 400, h: 336 },
    { nome: "coragem", w: 408, h: 336 },
    { nome: "kiki", w: 584, h: 336 },
    { nome: "hollow", w: 336, h: 336 },
    { nome: "aranha", w: 592, h: 504, v: "?v=nitido1" }, // cena detalhada: 1,5x a grade das outras
  ];

  const reduz = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const ua = navigator.userAgent;
  const safari = /Safari\//.test(ua) && !/Chrome\/|Chromium\/|Edg\//.test(ua);
  const AS = window.AlfaSafari;
  const viaIos = !!(AS && AS.precisa);
  const alfa = !viaIos && !safari && !!document.createElement("video").canPlayType('video/webm; codecs="vp9"');
  const mini = document.createElement("canvas");
  const mctx = mini.getContext("2d");

  const criaFaixa = (a) => {
    const el = document.createElement("div");
    el.className = "quebra";
    el.setAttribute("aria-hidden", "true");
    const video = document.createElement("video");
    video.muted = true; video.loop = true; video.playsInline = true;
    video.preload = "none";
    video.width = a.w; video.height = a.h;
    const urlPoster = "assets/ascii/quebra-" + a.nome + ".webp" + (a.v || V); // entra perto da tela (carrega)
    const canvas = document.createElement("canvas");
    canvas.className = "quebra-mosaico";
    canvas.width = a.w; canvas.height = a.h;
    el.append(video, canvas);
    const poster = new Image();
    return { a, urlPoster, el, video, canvas, ctx: canvas.getContext("2d"), poster, estado: "fora", anim: 0, passo: 0 };
  };
  const faixas = ANIM.map(criaFaixa);
  // cópias de uma animação (celular, mais de 5 blocos); "registra" liga cada cópia nova aos observadores
  const copias = {};
  let registra = () => {};

  if (!alfa && !viaIos) grid.classList.add("quebras-sem-alfa");
  const poePoster = (f) => { if (!f.poster.src) { f.poster.src = f.urlPoster; f.video.poster = f.urlPoster; } };
  if (reduz) {
    faixas.forEach((f) => { f.el.classList.add("is-dentro"); poePoster(f); });
    registra = (f) => { f.el.classList.add("is-dentro"); poePoster(f); };
  }

  /* ---------- posição na grade ---------- */
  let ocupado = false, ultimasColunas = 0;
  const colunas = () => getComputedStyle(grid).gridTemplateColumns.split(" ").filter(Boolean).length || 1;
  const sorteia = (lista) => {
    const a = lista.slice();
    for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; }
    return a;
  };
  let ordem = sorteia(faixas), assinatura = "";
  // k-ésimo bloco: a animação ordem[k % 5]; da 2ª volta em diante, uma cópia dela
  const pega = (k) => {
    const base = ordem[k % ordem.length], j = Math.floor(k / ordem.length);
    if (!j) return base;
    const lista = copias[base.a.nome] || (copias[base.a.nome] = []);
    while (lista.length < j) { const f = criaFaixa(base.a); lista.push(f); faixas.push(f); registra(f); }
    return lista[j - 1];
  };

  const observa = new MutationObserver(() => { if (!ocupado) requestAnimationFrame(posiciona); });
  function posiciona() {
    ocupado = true;
    faixas.forEach((f) => f.el.remove());
    const cards = [...grid.querySelectorAll(".specimen:not([hidden])")];
    const cols = ultimasColunas = colunas();
    const estreito = cols <= 2;
    const vao = estreito ? 1 : Math.min(2, cols); // computador: 2 espaços de card; celular: 1 (chaveiro ao lado)
    // categoria nova (outros cards) -> novo sorteio; só mudar de colunas mantém a ordem
    const nova = cards.map((c) => c.dataset.product).join("|");
    if (nova !== assinatura) { assinatura = nova; ordem = sorteia(ordem); }
    if (estreito) { celular(cards, cols, vao); } else {
    const linhas = Math.ceil(cards.length / cols);
    const n = linhas < 2 ? 0 : Math.min(ANIM.length, Math.max(1, Math.floor(linhas / 3)));
    const alvos = [];
    for (let k = 0; k < n; k++) {
      const lado = k % 2 ? "dir" : "esq";
      const linha = Math.max(1, Math.min(linhas - 1, Math.round(linhas * (k + 1) / (n + 1))));
      const off = lado === "dir" ? cols - vao : 0; // esquerda: começo da linha; direita: os 2 últimos espaços
      alvos.push({ celula: linha * cols + off, off });
      ordem[k].el.dataset.lado = lado;
      ordem[k].el.style.gridColumn = "span " + vao;
    }
    // anda pela grade: o bloco entra no 1º lugar, a partir da linha-alvo, no lado dele, e só se ainda sobrar
    // pelo menos uma linha inteira de cards depois
    let celula = 0, k = 0;
    cards.forEach((card, i) => {
      if (k < n && celula >= alvos[k].celula && celula % cols === alvos[k].off && cards.length - i >= cols) {
        card.before(ordem[k].el);
        celula += vao;
        k++;
      }
      celula++;
    });
    }
    ajustaAltura();
    observa.takeRecords();
    ocupado = false;
  }
  // celular: 3 linhas de chaveiros, depois uma linha [vídeo | chaveiro] ou [chaveiro | vídeo], alternando;
  // só entra se ainda houver o chaveiro do lado e uma linha inteira depois (nunca no fim, sobre o Mario)
  function celular(cards, cols, vao) {
    let celula = 0, k = 0, linhas = 0, pendente = null;
    cards.forEach((card, i) => {
      const linhaAntes = Math.floor(celula / cols);
      const col = celula % cols;
      if (pendente && col === cols - vao) {
        card.before(pendente.el); celula += vao; pendente = null;
      } else if (!pendente && col === 0 && linhas >= 3 && cards.length - i >= (cols - vao) + cols) {
        const f = pega(k), lado = k % 2 ? "dir" : "esq";
        k++;
        f.el.dataset.lado = lado;
        f.el.style.gridColumn = "span " + vao;
        linhas = -1; // a linha do vídeo não conta
        if (lado === "esq") { card.before(f.el); celula += vao; } else pendente = f;
      }
      celula++;
      linhas += Math.floor(celula / cols) - linhaAntes; // linhas fechadas nesta volta (o vídeo pode fechar uma)
    });
  }
  // o bloco fica da altura de um card (linha sozinha, no fim de uma categoria curta, também)
  function ajustaAltura() {
    const card = grid.querySelector(".specimen:not([hidden])");
    const alto = card ? card.offsetHeight : 0;
    faixas.forEach((f) => { f.el.style.minHeight = alto ? alto + "px" : ""; });
  }
  observa.observe(grid, { childList: true });
  addEventListener("resize", () => { if (colunas() !== ultimasColunas) posiciona(); else ajustaAltura(); });

  if (reduz) { posiciona(); return; }

  /* ---------- mosaico de pixel ---------- */
  const temPoster = (f) => f.poster.complete && f.poster.naturalWidth;
  // no iPhone o vídeo é o empilhado (cor + transparência): o mosaico usa o pôster, que já é recortado
  const fonte = (f) => (!viaIos && f.video.readyState >= 2 ? f.video : temPoster(f) ? f.poster : null);

  const desenha = (f, bloco) => {
    const { ctx, canvas } = f;
    const W = canvas.width, H = canvas.height;
    ctx.clearRect(0, 0, W, H);
    const src = fonte(f);
    if (!src) return;
    const w = Math.max(1, Math.round(W / bloco)), h = Math.max(1, Math.round(H / bloco));
    mini.width = w; mini.height = h;
    mctx.drawImage(src, 0, 0, w, h);
    ctx.imageSmoothingEnabled = false;
    ctx.drawImage(mini, 0, 0, w, h, 0, 0, W, H);
  };

  const carrega = (f) => {
    poePoster(f);
    if (f.video.getAttribute("src")) return;
    const base = "assets/ascii/quebra-" + f.a.nome;
    if (viaIos) { f.video.src = AS.url(base + ".webm"); AS.liga(f.video); return; }
    f.video.src = base + (alfa ? ".webm" : ".mp4") + (f.a.v || V);
  };

  // entra: o passo sobe até o último (nítido) e o vídeo aparece; sai: o passo volta a 0 (blocos grandes, apagado)
  const roda = (f, alvo) => {
    cancelAnimationFrame(f.anim);
    f.el.classList.remove("is-dentro");
    f.el.classList.add("is-mosaico");
    let t0 = 0;
    const inicio = f.passo;
    const fim = alvo === "dentro" ? BLOCOS.length - 1 : 0;
    const quadro = (t) => {
      if (!t0) t0 = t;
      const n = Math.min(Math.abs(fim - inicio), Math.floor((t - t0) / PASSO));
      f.passo = inicio + Math.sign(fim - inicio) * n;
      f.canvas.style.opacity = alvo === "fora" && f.passo === 0 ? 0 : Math.min(1, (f.passo + 1) / 4);
      desenha(f, BLOCOS[f.passo]);
      if (f.passo !== fim) { f.anim = requestAnimationFrame(quadro); return; }
      if (alvo === "dentro") {
        f.el.classList.remove("is-mosaico");
        f.el.classList.add("is-dentro");
      } else {
        f.video.pause();
      }
    };
    f.anim = requestAnimationFrame(quadro);
  };

  const entra = (f) => {
    if (f.estado === "dentro") return;
    f.estado = "dentro";
    carrega(f);
    f.video.play().catch(() => {});
    roda(f, "dentro");
  };
  const sai = (f) => {
    if (f.estado !== "dentro") return;
    f.estado = "saindo";
    roda(f, "fora");
  };
  const zera = (f) => {
    cancelAnimationFrame(f.anim);
    f.estado = "fora";
    f.passo = 0;
    f.video.pause();
    f.canvas.style.opacity = 0;
    f.el.classList.remove("is-dentro", "is-mosaico");
  };

  const io = new IntersectionObserver((entradas) => {
    entradas.forEach((e) => {
      const f = faixas.find((x) => x.el === e.target);
      if (!e.isIntersecting) zera(f);
      else if (e.intersectionRatio >= 0.45) entra(f);
      else sai(f);
    });
  }, { threshold: [0, 0.45] });
  faixas.forEach((f) => io.observe(f.el));
  registra = (f) => { io.observe(f.el); perto.observe(f.el); };

  // perto da tela: já baixa o vídeo, para o mosaico ter quadros em movimento
  const perto = new IntersectionObserver((entradas) => {
    entradas.forEach((e) => { if (e.isIntersecting) carrega(faixas.find((x) => x.el === e.target)); });
  }, { rootMargin: "500px 0px" });
  faixas.forEach((f) => perto.observe(f.el));

  posiciona();
})();
