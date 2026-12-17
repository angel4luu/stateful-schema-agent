// Reproduce una conversación ya registrada en el orden en que se ejecutó: primero la configuración sin estado, después
// la que tiene estado y, al final, la comparación. La página llega completa desde el servidor (sin JavaScript se lee
// entera); aquí solo se oculta y se vuelve a mostrar, con la latencia registrada de cada llamada.
(() => {
  const button = document.getElementById("replay");
  const list = document.getElementById("conversation");
  const turns = [...document.querySelectorAll("[data-turn]")];
  const cells = [...document.querySelectorAll("[data-cell]")];
  if (!button || !list || !turns.length) return;
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const READ_S = 3; // pausa entre turnos, para leer la respuesta
  const wait = (s) => new Promise((r) => setTimeout(r, calm ? 0 : s * 1000));
  const scroll = (el, block) => el.scrollIntoView({ behavior: calm ? "auto" : "smooth", block });
  const step = (el, name) => el.querySelector(`[data-step="${name}"]`);
  const total = (key, value) => { document.querySelector(`[data-total="${key}"]`).textContent = value; };
  const phases = ["a", "b", "c"]; // sin estado, con estado, comparación
  let next = 0;

  function enter(phase) {
    list.dataset.phase = phase;
    cells.forEach((el) => el.classList.toggle("is-active", el.dataset.cell === phase));
  }

  async function answer(side) {
    const bars = [...side.querySelectorAll("[data-bar]")];
    const latencies = JSON.parse(side.dataset.calls);
    for (let i = 0; i < latencies.length; i++) {
      if (i > 0) { for (const s of ["fallback", "escalated"]) step(side, s)?.classList.remove("is-pending"); await wait(0.6); }
      bars[i].style.transitionDuration = `${calm ? 0 : latencies[i]}s`;
      bars[i].classList.remove("is-pending");
      await wait(latencies[i]);
    }
    side.querySelectorAll("[data-step]").forEach((el) => el.classList.remove("is-pending"));
  }

  function reset() {
    turns.forEach((t) => {
      t.hidden = true;
      t.querySelectorAll("[data-step], [data-bar]").forEach((el) => el.classList.add("is-pending"));
    });
    for (const s of ["a", "b"]) { total(`${s}-tokens`, "0"); total(`${s}-usd`, "0,000000"); total(`${s}-ex`, "—"); }
    total("tokens", "—");
    total("usd", "—");
    total("ex", "—");
    enter("a");
    next = 0;
    button.textContent = button.dataset.a;
  }

  async function run(phase) {
    turns.forEach((t) => { t.hidden = true; step(t, "reference").classList.add("is-pending"); });
    enter(phase);
    for (const [i, turn] of turns.entries()) {
      if (i > 0) await wait(READ_S);
      turn.hidden = false;
      scroll(turn, "end");
      await wait(0.9);
      await answer(turn.querySelector(`[data-side="${phase}"]`));
      step(turn, "reference").classList.remove("is-pending"); // aparece con la respuesta: el agente no la ve
      const values = JSON.parse(turn.dataset.totals);
      for (const k of [`${phase}-tokens`, `${phase}-usd`, `${phase}-ex`]) total(k, values[k]);
      button.dataset.done = `${phase}${i + 1}`;
    }
  }

  function compare() {
    enter("c");
    turns.forEach((t) => { t.hidden = false; step(t, "change").classList.remove("is-pending"); });
    const values = JSON.parse(turns.at(-1).dataset.totals);
    total("tokens", values.tokens);
    total("usd", values.usd);
    total("ex", values.ex);
    list.style.scrollMarginTop = `${document.querySelector(".ar-totals").offsetHeight}px`; // cabecera fija
    scroll(list, "start");
    button.dataset.done = "c";
  }

  async function play() {
    if (next === 0) reset();
    const phase = phases[next];
    button.disabled = true;
    button.textContent = "En curso…";
    if (phase === "c") compare(); else await run(phase);
    next = (next + 1) % phases.length;
    button.textContent = next ? button.dataset[phases[next]] : "Reproducir de nuevo";
    button.disabled = false;
  }

  button.hidden = false;
  button.addEventListener("click", play);
  if (location.hash === "#reproducir") reset(); // desde una ejecución o la comparación: empieza vacía
})();
