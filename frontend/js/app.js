const $ = (id) => document.getElementById(id);
const esc = (v) => String(v).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const pct = (v) => (v == null ? "?" : Math.round(v) + " %");
const time = (d) => d.toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "medium" });
let live = false, connected = false, paused = false, busy = false, lastOk = null, session = 0;

function points(history, index) {
  const n = Math.max(1, history.length - 1);
  return history.map((v, i) => `${(i / n) * 100},${56 - (v[index] / 100) * 54}`).join(" ");
}

function card(m) {
  return `<article class="machine ${m.level}">
    <h3>${esc(m.name)}</h3><p class="state">${esc(m.status)}</p>
    <dl><div><dt>CPU</dt><dd>${pct(m.cpu)}</dd></div><div><dt>RAM</dt><dd>${pct(m.ram)}</dd></div>
    <div><dt>Disque</dt><dd>${pct(m.disk)}</dd></div></dl>
    <svg viewBox="0 0 100 56" preserveAspectRatio="none" role="img" aria-label="Courbes CPU et RAM">
      <polyline class="cpu" points="${points(m.history, 0)}"/><polyline class="ram" points="${points(m.history, 1)}"/></svg>
    <small>CPU : trait plein. RAM : pointillés.</small>
    ${m.lines.map((l) => `<p class="net">${esc(l)}</p>`).join("")}
  </article>`;
}

function render({ machines, alerts }) {
  $("machines").innerHTML = machines.map(card).join("") || "<p>Aucune machine enregistrée.</p>";
  const open = alerts.filter((a) => !a.end).length;
  $("summary").textContent = open ? `▲ ${open} alerte(s) en cours` : "✔ Aucune alerte en cours";
  $("alerts").innerHTML = alerts.map((a) => `<li class="${a.end ? "ok" : "bad"}">
    <p class="state">${a.end ? "✔ Résolue" : "✖ En cours"}</p><p>${esc(a.title)}</p>
    <small>Début ${time(a.start)}${a.end ? ", fin " + time(a.end) : ""}</small></li>`).join("")
    || "<li>Aucune alerte.</li>";
}

function demoData() {
  return {
    machines: Demo.machines.map((m) => {
      const active = Object.values(m.active);
      const level = !active.length ? "ok" : !m.up || !m.port ? "bad" : "warn";
      const head = { ok: "✔ Normal", warn: "▲ Attention", bad: "✖ En panne" }[level];
      return { ...m, level,
        status: active.length ? head + " : " + active.map((a) => a.label).join(", ") : head,
        lines: [`Ping : ${m.up ? "✔ répond, " + Math.round(m.latency) + " ms" : "✖ sans réponse"}, pertes ${m.loss} %`,
                `Port 443 : ${m.port ? "✔ ouvert" : "✖ fermé"}`] };
    }),
    alerts: Demo.alerts.map((a) => ({ ...a, title: `${a.machine} : ${a.label}` }))
  };
}

function clear() {
  $("machines").innerHTML = $("alerts").innerHTML = $("summary").textContent = "";
}

async function refresh() {
  if (!live || !connected || busy) return;
  busy = true;
  const current = session;
  try {
    const data = await Api.load();
    if (current !== session) return;
    render(data);
    lastOk = new Date();
    $("banner").hidden = true;
  } catch (err) {
    if (current !== session) return;
    $("banner").textContent = "▲ " + err.message
      + (lastOk ? " Données affichées du " + time(lastOk) + "." : "");
    $("banner").hidden = false;
  } finally {
    busy = false;
  }
}

function connect(url, key) {
  try {
    Api.configure(url, key);
  } catch (err) {
    $("banner").textContent = "▲ " + err.message;
    $("banner").hidden = false;
    return;
  }
  sessionStorage.setItem("api", url);
  sessionStorage.setItem("key", key);
  connected = true; session++; lastOk = null; busy = false;
  clear();
  refresh();
}

$("switch").onclick = () => {
  live = !live; connected = false; session++; clear();
  $("mode").textContent = live ? "Mode Live : données réelles" : "Mode démo : données simulées";
  $("switch").textContent = live ? "Revenir à la démo" : "Passer en mode Live";
  $("login").hidden = !live;
  $("fail").hidden = $("pause").hidden = live;
  $("banner").hidden = true;
  if (!live) return render(demoData());
  const url = sessionStorage.getItem("api"), key = sessionStorage.getItem("key");
  if (url && key) { $("url").value = url; connect(url, key); }
};
$("login").onsubmit = (e) => {
  e.preventDefault();
  connect($("url").value, $("key").value);
  $("key").value = "";
};
$("fail").onclick = () => Demo.fail();
$("pause").onclick = () => {
  paused = !paused;
  $("pause").textContent = paused ? "Reprendre" : "Mettre en pause";
  $("pause").setAttribute("aria-pressed", paused);
};
setInterval(() => { if (!live && !paused) { Demo.tick(); render(demoData()); } }, 2000);
setInterval(refresh, 15000);
render(demoData());
