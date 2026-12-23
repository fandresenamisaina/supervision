const $ = (id) => document.getElementById(id);
const pct = (v) => Math.round(v) + " %";
const time = (d) => d.toLocaleTimeString("fr-FR");
let paused = false;

function points(history, index) {
  return history.map((v, i) => `${(i / 39) * 100},${56 - (v[index] / 100) * 54}`).join(" ");
}

// Les noms viennent de demo.js (constantes). En mode Live, ils devront etre echappes.
function card(m) {
  const active = Object.values(m.active);
  const bad = !m.up || !m.port;
  const level = active.length ? (bad ? "bad" : "warn") : "ok";
  const text = { ok: "✔ Normal", warn: "▲ Attention", bad: "✖ En panne" }[level];
  return `<article class="machine ${level}">
    <h3>${m.name}</h3>
    <p class="state">${text}${active.length ? " : " + active.map((a) => a.label).join(", ") : ""}</p>
    <dl><div><dt>CPU</dt><dd>${pct(m.cpu)}</dd></div><div><dt>RAM</dt><dd>${pct(m.ram)}</dd></div>
    <div><dt>Disque</dt><dd>${pct(m.disk)}</dd></div></dl>
    <svg viewBox="0 0 100 56" preserveAspectRatio="none" role="img" aria-label="Courbes CPU et RAM">
      <polyline class="cpu" points="${points(m.history, 0)}"/><polyline class="ram" points="${points(m.history, 1)}"/></svg>
    <small>CPU : trait plein. RAM : pointillés.</small>
    <p class="net">Ping : ${m.up ? "✔ répond, " + Math.round(m.latency) + " ms" : "✖ sans réponse"}, pertes ${m.loss} %</p>
    <p>Port 443 : ${m.port ? "✔ ouvert" : "✖ fermé"}</p>
  </article>`;
}

function render() {
  $("machines").innerHTML = Demo.machines.map(card).join("");
  const open = Demo.alerts.filter((a) => !a.end).length;
  const text = open ? `▲ ${open} alerte(s) en cours` : "✔ Aucune alerte en cours";
  if ($("summary").textContent !== text) $("summary").textContent = text;
  $("alerts").innerHTML = Demo.alerts.map((a) => `<li class="${a.end ? "ok" : "bad"}">
    <p class="state">${a.end ? "✔ Résolue" : "✖ En cours"}</p>
    <p>${a.machine} : ${a.label}</p>
    <small>Début ${time(a.start)}${a.end ? ", fin " + time(a.end) : ""}</small></li>`).join("")
    || "<li>Aucune alerte. Utilisez « Simuler une panne » pour en créer une.</li>";
}

$("fail").onclick = () => { Demo.fail(); };
$("pause").onclick = () => {
  paused = !paused;
  $("pause").textContent = paused ? "Reprendre" : "Mettre en pause";
  $("pause").setAttribute("aria-pressed", paused);
};
setInterval(() => { if (!paused) { Demo.tick(); render(); } }, 2000);
render();
