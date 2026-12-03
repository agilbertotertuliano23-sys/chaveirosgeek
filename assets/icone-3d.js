"use strict";

const viewerScripts = new Map();
function loadViewerScript(path) {
  const url = new URL(path, document.baseURI).href;
  if (!viewerScripts.has(url)) {
    viewerScripts.set(url, new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = url;
      script.onload = resolve;
      script.onerror = () => {
        viewerScripts.delete(url);
        script.remove();
        reject(new Error(url));
      };
      document.head.append(script);
    }));
  }
  return viewerScripts.get(url);
}

(() => {
  const vendor = new URL("vendor/model-viewer-classic.min.js", document.currentScript.src);
  const dialog = document.createElement("dialog");
  dialog.className = "icon-preview";
  dialog.setAttribute("aria-labelledby", "icon-preview-name");
  dialog.innerHTML = `<header><h2 id="icon-preview-name"></h2><button type="button" aria-label="Fechar modelo">×</button></header>
    <div class="icon-modes" role="group" aria-label="Visualização da peça">
      <button type="button" data-mode="modelo" aria-pressed="true">Modelo 3D</button>
      <button type="button" data-mode="video" aria-pressed="false">Vídeo 360°</button>
    </div>
    <div class="icon-stage"><div class="icon-model"></div><video controls playsinline preload="none" hidden></video></div>
    <p class="icon-status" role="status"></p>
    <a class="icon-download" download>Baixar modelo 3D (.glb)</a>`;
  const stage = dialog.querySelector(".icon-model");
  const video = dialog.querySelector("video");
  const modes = [...dialog.querySelectorAll("[data-mode]")];
  const status = dialog.querySelector(".icon-status");
  const download = dialog.querySelector(".icon-download");
  const close = dialog.querySelector("button");
  document.body.append(dialog);
  close.addEventListener("click", () => dialog.close());

  let request = 0;
  let modelStatus = "";
  let activeVideo = "";
  function selectMode(mode) {
    const isVideo = mode === "video";
    stage.hidden = isVideo;
    video.hidden = !isVideo;
    for (const button of modes) button.setAttribute("aria-pressed", String(button.dataset.mode === mode));
    status.textContent = isVideo ? "" : modelStatus;
    if (isVideo && !video.hasAttribute("src")) {
      video.src = activeVideo;
      video.preload = "metadata";
    }
    if (!isVideo) video.pause();
  }
  for (const button of modes) button.addEventListener("click", () => selectMode(button.dataset.mode));
  video.addEventListener("error", () => {
    if (dialog.open && !video.hidden) status.textContent = "Não foi possível carregar o vídeo desta peça.";
  });
  function updateModelStatus(message) {
    modelStatus = message;
    if (!stage.hidden) status.textContent = message;
  }
  function clearVideo() {
    video.pause();
    video.removeAttribute("src");
    video.removeAttribute("poster");
    video.load();
  }
  dialog.addEventListener("close", () => {
    if (dialog.open) return;
    request++;
    clearVideo();
    stage.replaceChildren();
  });

  async function open(link) {
    const version = ++request;
    const name = link.dataset.iconModel;
    dialog.querySelector("h2").textContent = name;
    download.href = link.href;
    download.download = name + ".glb";
    stage.replaceChildren();
    clearVideo();
    activeVideo = link.dataset.video || link.href.replace(/\.glb$/i, ".giro.mp4");
    video.poster = activeVideo.replace(/\.giro\.mp4$/i, ".preview.webp");
    video.setAttribute("aria-label", "Giro de 360 graus de " + name);
    modelStatus = "Carregando modelo…";
    selectMode("modelo");
    dialog.showModal();
    try {
      await loadViewerScript(vendor);
      if (!dialog.open || request !== version) return;
      const viewer = document.createElement("model-viewer");
      viewer.setAttribute("alt", name + ", chaveiro de quatro camadas");
      viewer.setAttribute("camera-controls", "");
      viewer.setAttribute("touch-action", "pan-y");
      viewer.setAttribute("camera-orbit", "32deg 84deg auto");
      viewer.setAttribute("environment-image", "neutral");
      viewer.addEventListener("load", () => {
        if (request === version) updateModelStatus("Arraste para ver as duas camadas coloridas e as duas pretas.");
      });
      viewer.addEventListener("error", failed);
      viewer.setAttribute("src", link.href);
      stage.append(viewer);
    } catch {
      failed();
    }

    function failed() {
      if (request === version) updateModelStatus("A prévia não carregou. Você pode assistir ao giro ou baixar o arquivo GLB.");
    }
  }

  document.addEventListener("click", event => {
    const link = event.target.closest("a[data-icon-model]");
    if (!link || event.defaultPrevented || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
    event.preventDefault();
    open(link);
  });
})();
