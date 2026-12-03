/* Vídeos recortados (WebM com alfa) de #universos-jogo e do Ateliê (ilha + ícones das etapas):
   carrega e toca só quando aparecem na tela.
   Safari/iPhone (sem alfa em WebM): MP4 "-ios" com a transparência empilhada, montada por assets/alfa-safari.js.
   Movimento reduzido (ou Safari sem WebGL): fica o pôster. */
(() => {
  const videos = [...document.querySelectorAll("#universos-jogo video[data-src], video[data-alfa][data-src]")];
  if (!videos.length) return;

  const ua = navigator.userAgent;
  const safari = /Safari\//.test(ua) && !/Chrome\/|Chromium\/|Edg\//.test(ua);
  const semWebm = !document.createElement("video").canPlayType('video/webm; codecs="vp9"');
  const calmo = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const estreito = matchMedia("(max-width: 760px)").matches; // celular: data-src-celular (ilha de 540 px)

  const AS = window.AlfaSafari;
  const viaIos = !!(AS && AS.precisa); // Safari, sem WebM, ou ?alfa-ios (teste)
  if (calmo || ((safari || semWebm) && !viaIos)) {
    videos.forEach((v) => {
      const img = document.createElement("img");
      img.src = v.dataset.poster || v.poster;
      img.alt = v.getAttribute("aria-label") || "";
      img.className = v.className;
      img.decoding = "async";
      img.loading = "lazy";
      v.replaceWith(img);
    });
    return;
  }

  const io = new IntersectionObserver((entradas) => {
    entradas.forEach(({ target: v, isIntersecting }) => {
      if (isIntersecting) {
        if (!v.src) {
          const url = (estreito && v.dataset.srcCelular) || v.dataset.src;
          v.src = viaIos ? AS.url(url) : url;
          if (viaIos) AS.liga(v);
        }
        v.play().catch(() => {});
      } else {
        v.pause();
      }
    });
  }, { rootMargin: "200px 0px" });

  videos.forEach((v) => io.observe(v));
})();

/* Tabela de tamanho e preço (#como-e-feito .size-chart): os 3 modelos 3D giráveis carregam só quando a
   régua aparece na tela; até lá (ou se o 3D falhar) fica a foto do slot "poster". */
(() => {
  const modelos = [...document.querySelectorAll(".size-chart-model[data-src]")];
  if (!modelos.length || location.protocol === "file:") return;
  const carregar = () => {
    const pronto = typeof loadViewerScript === "function"
      ? loadViewerScript("assets/vendor/model-viewer-classic.min.js")
      : Promise.reject();
    pronto.then(() => modelos.forEach((m) => m.setAttribute("src", m.dataset.src))).catch(() => {});
  };
  if (!("IntersectionObserver" in window)) return carregar();
  const io = new IntersectionObserver((entradas) => {
    if (entradas.some((e) => e.isIntersecting)) { io.disconnect(); carregar(); }
  }, { rootMargin: "300px 0px" });
  io.observe(modelos[0].closest(".size-chart"));
})();
