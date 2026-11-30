"use strict";

(() => {
  const wheel = document.querySelector(".character-wheel");
  const faces = [...wheel.querySelectorAll(".wheel-face")];
  const select = document.querySelector("#category-select");
  const cards = document.querySelectorAll(".demo-card");
  const title = document.querySelector(".wheel-name");
  let current = 0;

  function selectCategory(index) {
    const count = faces.length;
    current = (index + count) % count;
    const active = faces[current];
    const name = active.getAttribute("aria-label");
    faces.forEach((face, position) => {
      const ahead = (position - current + count) % count;
      const distance = ahead > count / 2 ? ahead - count : ahead;
      face.hidden = Math.abs(distance) > 3;
      face.dataset.slot = distance;
      face.setAttribute("aria-pressed", String(position === current));
    });
    for (const card of cards) card.hidden = card.dataset.family !== name;
    select.value = active.dataset.category;
    title.textContent = name;
  }

  faces.forEach((face, index) => face.addEventListener("click", () => selectCategory(index)));
  select.addEventListener("change", () => selectCategory(faces.findIndex(face => face.dataset.category === select.value)));
  for (const step of wheel.querySelectorAll("[data-step]")) {
    step.addEventListener("click", () => selectCategory(current + Number(step.dataset.step)));
  }
  wheel.addEventListener("keydown", event => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    selectCategory(current + (event.key === "ArrowLeft" ? -1 : 1));
    faces[current].focus();
  });
  selectCategory(0);
})();
