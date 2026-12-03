"use strict";
const heroGameplay = document.getElementById("hero-gameplay");
const heroMotion = window.matchMedia("(prefers-reduced-motion: reduce)");
const heroGameName = document.getElementById("cinema-game");
const gameShots = [
  ["FEZ", 50], ["Flinthook", 53], ["Platformines", 51], ["Guacamelee!", 51],
  ["Manifold Garden", 52], ["MOTORSLICE", 51], ["Street Fighter 6", 52],
  ["Kunitsu-Gami: Path of the Goddess", 50], ["Elden Ring", 52],
  ["LEGO Batman: Legacy of the Dark Knight", 47]
];
function updateHeroShot() {
  const index = Math.min(gameShots.length - 1, Math.floor(heroGameplay.currentTime / 2.4));
  const [name, focus] = gameShots[index];
  if (heroGameName.value === name) return;
  heroGameName.value = name;
  heroGameplay.style.setProperty("--game-focus", focus + "%");
}
heroGameplay.addEventListener("timeupdate", updateHeroShot);
heroGameplay.addEventListener("seeked", updateHeroShot);
// celular: versão de 640x360 (1,3 MB em vez de 2,7 MB); troca antes de tocar (preload="none" não baixou nada)
if (matchMedia("(max-width: 760px)").matches) heroGameplay.src = "assets/hero-jogos/dez-universos-celular.mp4?v=leve1";
if (!heroMotion.matches && !navigator.connection?.saveData) {
  heroGameplay.play().catch(() => { /* Os controles permitem iniciar a reprodução. */ });
}
heroMotion.addEventListener("change", event => {
  if (event.matches) heroGameplay.pause();
});
