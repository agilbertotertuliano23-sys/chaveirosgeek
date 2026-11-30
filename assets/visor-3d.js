"use strict";

const keychainViewer = (() => {
  const viewer = document.querySelector("#keychain-viewer");
  const poster = document.querySelector("#display-poster");
  const stage = viewer.parentElement;
  const scripts = new Map();
  let version = 0;
  let objectUrl;
  let motionAllowed = false;
  let manipulated = false;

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

  function loadScript(path) {
    if (!scripts.has(path)) {
      scripts.set(path, new Promise((resolve, reject) => {
        const script = document.createElement("script");
        script.src = path;
        script.onload = resolve;
        script.onerror = () => {
          scripts.delete(path);
          script.remove();
          reject(new Error(path));
        };
        document.head.append(script);
      }));
    }
    return scripts.get(path);
  }

  viewer.addEventListener("load", () => {
    if (viewer.loaded && viewer.hasAttribute("src")) stage.dataset.ready = "true";
  });
  viewer.addEventListener("error", () => { stage.dataset.ready = "false"; });

  async function select(product) {
    const request = ++version;
    const id = product.id;
    manipulated = false;
    updateRotation();
    stage.dataset.ready = "false";
    viewer.removeAttribute("src");
    if (objectUrl) URL.revokeObjectURL(objectUrl);
    objectUrl = undefined;
    poster.src = "assets/3d/filmes/" + id + "/giro.webp";
    viewer.alt = product.name + " em 3D";
    try {
      await loadScript("assets/vendor/model-viewer-classic.min.js");
      if (request !== version) return;
      let src = "assets/3d/" + id + ".glb";
      if (location.protocol === "file:") {
        await loadScript("assets/3d/offline.js");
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
  return { select, animate(enabled) { motionAllowed = enabled; updateRotation(); } };
})();
