"use strict";

window.criarCarrossel = ({itens, inicial = 0, aoEscolher}) => {
  const el = document.createElement("div");
  el.className = "orbit";
  const track = document.createElement("div");
  track.className = "orbs";
  track.tabIndex = 0;
  track.setAttribute("role", "listbox");
  track.setAttribute("aria-label", "Categorias do mostruário");
  track.setAttribute("aria-orientation", "horizontal");

  const count = itens.length;
  const wrap = n => ((n % count) + count) % count;
  const offset = (index, center) => wrap(index - center + count / 2) - count / 2;
  const reduced = matchMedia("(prefers-reduced-motion: reduce)");
  let center = inicial, target = center, selected = -1, frame = 0, step = 100;
  let drag = null, dragged = false, wheelTimer = 0;
  const buttons = itens.map((item, index) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "orb";
    button.id = "categoria-orb-" + index;
    button.tabIndex = -1;
    button.setAttribute("role", "option");
    button.setAttribute("aria-selected", "false");
    button.setAttribute("aria-controls", "drop-grid");
    let visual;
    if (item.icone) {
      visual = document.createElement("span");
      visual.className = "orb-badge";
      visual.setAttribute("aria-hidden", "true");
      const iconImg = document.createElement("img");
      iconImg.className = "orb-icon";
      iconImg.src = item.icone;
      iconImg.alt = "";
      iconImg.loading = "lazy"; // vira "eager" quando o carrossel chega perto (ver fim)
      iconImg.decoding = "async";
      iconImg.draggable = false;
      visual.append(iconImg);
    } else {
      visual = document.createElement("canvas");
      visual.width = visual.height = 112;
      visual.setAttribute("aria-hidden", "true");
    }
    if (item.cor) button.style.setProperty("--orb-accent", item.cor);
    button.setAttribute("aria-label", item.nome + (item.legenda ? " — " + item.legenda : ""));
    if (item.logo) {
      const logo = document.createElement("img");
      logo.className = "orb-logo";
      logo.src = item.logo;
      logo.alt = item.nome;
      logo.loading = "lazy";
      logo.decoding = "async";
      logo.draggable = false;
      button.append(visual, logo);
    } else {
      const label = document.createElement("span");
      label.textContent = item.nome;
      button.append(visual, label);
    }
    button.addEventListener("pointerenter", e => {
      if (e.pointerType === "mouse" && !drag && !frame) choose(index);
    });
    button.addEventListener("pointermove", e => {
      if (e.pointerType === "mouse" && !drag && (e.movementX || e.movementY)) choose(index);
    });
    button.addEventListener("click", () => {
      if (!dragged) ir(index);
      track.focus({preventScroll: true});
    });
    track.append(button);
    return button;
  });

  function choose(index) {
    if (index === selected) return;
    buttons[selected]?.setAttribute("aria-selected", "false");
    selected = index;
    buttons[index].setAttribute("aria-selected", "true");
    track.setAttribute("aria-activedescendant", buttons[index].id);
    aoEscolher(index);
  }

  function draw() {
    buttons.forEach((button, index) => {
      const distance = offset(index, center);
      const d = Math.abs(distance);
      button.style.setProperty("--dx", (distance * step).toFixed(2) + "px");
      button.style.setProperty("--s", Math.max(.72, 1 - d * .09).toFixed(3));
      button.style.setProperty("--icon-scale", (1 + .08 * Math.max(0, 1 - d)).toFixed(3));
      button.style.opacity = Math.max(.30, 1 - d * .17).toFixed(2);
    });
  }
  function tick() {
    const delta = target - center;
    center = Math.abs(delta) < .007 || reduced.matches ? target : center + delta * .26;
    draw();
    frame = center === target ? 0 : requestAnimationFrame(tick);
  }
  function ir(index) {
    const i = wrap(index);
    target = center + offset(i, center);
    choose(i);
    if (!frame) tick();
  }
  function stepBy(amount) {
    target = Math.round(target) + amount;
    choose(wrap(target));
    if (!frame) tick();
  }
  function stopMotion() {
    cancelAnimationFrame(frame);
    frame = 0;
    target = center;
    clearTimeout(wheelTimer);
  }
  function follow(value) {
    center = target = value;
    draw();
    choose(wrap(Math.round(center)));
  }
  track.addEventListener("pointerdown", e => {
    if (!e.isPrimary || e.button !== 0) return;
    stopMotion();
    drag = {id: e.pointerId, x: e.clientX, start: center};
    dragged = false;
  });
  window.addEventListener("pointermove", e => {
    if (!drag || drag.id !== e.pointerId) return;
    const dx = e.clientX - drag.x;
    if (!dragged && Math.abs(dx) <= 5) return;
    if (!dragged) track.setPointerCapture(e.pointerId);
    dragged = true;
    track.classList.add("is-dragging");
    follow(drag.start - dx / step);
  });
  function release(e) {
    if (!drag || (e.pointerId !== undefined && drag.id !== e.pointerId)) return;
    drag = null;
    track.classList.remove("is-dragging");
    if (dragged || center !== Math.round(center)) ir(Math.round(center));
  }
  window.addEventListener("pointerup", release);
  window.addEventListener("pointercancel", release);
  window.addEventListener("blur", release);
  track.addEventListener("wheel", e => {
    if (e.ctrlKey || drag) return;
    const distance = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY;
    if (!distance) return;
    e.preventDefault();
    stopMotion();
    const unit = e.deltaMode === 1 ? 16 : e.deltaMode === 2 ? step : 1;
    follow(center + distance * unit / step);
    wheelTimer = setTimeout(() => ir(Math.round(center)), 110);
  }, {passive: false});
  track.addEventListener("keydown", e => {
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) return;
    e.preventDefault();
    stopMotion();
    ir(e.key === "Home" ? 0 : e.key === "End" ? count - 1 : selected + (e.key === "ArrowLeft" ? -1 : 1));
  });

  function arrow(direction) {
    const b = document.createElement("button");
    b.type = "button";
    b.className = direction < 0 ? "orbit-step orbit-prev" : "orbit-step orbit-next";
    b.setAttribute("aria-label", direction < 0 ? "Categoria anterior" : "Próxima categoria");
    const glyph = document.createElement("span");
    glyph.className = "orbit-arrow";
    glyph.setAttribute("aria-hidden", "true");
    b.append(glyph);
    b.addEventListener("click", () => { clearTimeout(wheelTimer); stepBy(direction); });
    return b;
  }
  el.append(arrow(-1), track, arrow(1));
  function layout() {
    step = buttons[0].offsetWidth + 8;
    draw();
  }
  if ("ResizeObserver" in window) new ResizeObserver(layout).observe(track);
  else window.addEventListener("resize", layout);
  choose(inicial);
  requestAnimationFrame(layout);
  window.animarCapasPixel(track, buttons, itens);
  // imagens do carrossel: lazy na abertura (fica longe do topo); perto da tela viram eager de uma vez,
  // para nenhuma bolinha aparecer vazia ao girar (as de lado estão fora da tela por transform)
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entradas) => {
      if (!entradas.some((e) => e.isIntersecting)) return;
      io.disconnect();
      el.querySelectorAll("img[loading='lazy']").forEach((img) => { img.loading = "eager"; });
    }, {rootMargin: "1200px 0px"});
    io.observe(el);
  }
  return {el, ir};
};
