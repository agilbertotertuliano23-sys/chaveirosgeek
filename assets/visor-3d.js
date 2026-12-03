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

const keychainViewer = (() => {
  const viewer = document.querySelector("#keychain-viewer");
  const poster = document.querySelector("#display-poster");
  const stage = viewer.parentElement;
  let version = 0;
  let objectUrl;
  let motionAllowed = false;
  let manipulated = false;
  let frame = null;
  const originalOrbit = viewer.getAttribute("camera-orbit");
  // a biblioteca 3D (914 KB) e o modelo só baixam quando o expositor chega perto da tela (antes baixavam na abertura)
  const perto = new Promise((resolve) => {
    if (!("IntersectionObserver" in window)) return resolve();
    const io = new IntersectionObserver((entradas) => {
      if (entradas.some((e) => e.isIntersecting)) { io.disconnect(); resolve(); }
    }, { rootMargin: "900px 0px" });
    io.observe(stage);
  });

  let distanceCache = null;

  function frameModel() {
    if (!frame || manipulated || !stage.clientWidth || !stage.clientHeight) return;
    const [width, height, depth] = frame.dimensoes;
    const aspect = stage.clientWidth / stage.clientHeight;
    // Allow room for the chain and the 14° initial turn in a 30° vertical field of view.
    const halfHeight = Math.max(height + depth * .13, (width + depth * .25) / aspect) / 2;
    const distance = halfHeight / (Math.tan(Math.PI / 12) * .90) + (depth + width * .25 + height * .13) / 2;
    distanceCache = distance;
    viewer.setAttribute("camera-target", frame.centro.map(value => value + "m").join(" "));
    viewer.setAttribute("field-of-view", "30deg");
    viewer.setAttribute("max-camera-orbit", "auto auto " + distance * 2 + "m");
    viewer.setAttribute("camera-orbit", "14deg 83deg " + distance + "m");
  }
  if ("ResizeObserver" in window) new ResizeObserver(frameModel).observe(stage);

  function setAngle(azimuth, polar) {
    manipulated = true;
    updateRotation();
    const radius = distanceCache ? distanceCache + "m" : "104%";
    viewer.setAttribute("camera-orbit", azimuth + "deg " + polar + "deg " + radius);
  }

  function updateRotation() {
    viewer.toggleAttribute("auto-rotate", motionAllowed && !manipulated);
  }
  // Leave the chosen angle in place after a visitor takes control.
  for (const event of ["pointerdown", "wheel", "keydown"]) {
    viewer.addEventListener(event, () => {
      manipulated = true;
      updateRotation();
    }, {passive: true});
  }

  viewer.addEventListener("load", () => {
    if (viewer.loaded && viewer.hasAttribute("src")) {
      if (!manipulated) viewer.jumpCameraToGoal();
      stage.dataset.ready = "true";
    }
  });
  viewer.addEventListener("error", () => { stage.dataset.ready = "false"; });

  async function select(product) {
    const request = ++version;
    const id = product.id;
    manipulated = false;
    updateRotation();
    stage.dataset.ready = "false";
    viewer.removeAttribute("src");
    frame = product.frame;
    distanceCache = null;
    if (frame) frameModel();
    else {
      viewer.removeAttribute("camera-target");
      viewer.removeAttribute("field-of-view");
      viewer.removeAttribute("max-camera-orbit");
      viewer.setAttribute("camera-orbit", originalOrbit);
    }
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    objectUrl = undefined;
    poster.src = product.image;
    poster.alt = product.alt;
    viewer.alt = product.name + " em 3D";
    try {
      await perto;
      if (request !== version) return;
      await loadViewerScript("assets/vendor/model-viewer-classic.min.js");
      if (request !== version) return;
      let src = product.model;
      if (location.protocol === "file:" && !product.layered) {
        await loadViewerScript("assets/3d/offline.js");
        if (request !== version) return;
        const bytes = Uint8Array.from(atob(window.localKeychainModels[id]), c => c.charCodeAt(0));
        const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
        const binary = await new Response(stream).arrayBuffer();
        if (request !== version) return;
        objectUrl = URL.createObjectURL(new Blob([binary], {type: "model/gltf-binary"}));
        src = objectUrl;
      }
      viewer.setAttribute("src", src);
    } catch {
      if (request === version) stage.dataset.ready = "false";
    }
  }
  return { select, setAngle, animate(enabled) { motionAllowed = enabled; updateRotation(); } };
})();
