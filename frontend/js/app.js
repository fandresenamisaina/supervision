const $ = (id) => document.getElementById(id);
const esc = (v) => String(v).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const pct = (v) => (v == null ? "?" : Math.round(v) + " %");
const time = (d) => d.toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "medium" });
let live = false, connected = false, paused = false, busy = false, lastOk = null, session = 0;
let known = null, levels = {}, recovered = {}, toastTimer;

function points(history, index) {
  const n = Math.max(1, history.length - 1);
  return history.map((v, i) => `${(i / n) * 100},${55 - (v[index] / 100) * 53}`).join(" ");
}

function gauge(label, value) {
  return `<div class="m"><span>${label}</span><i><b style="width:${value ?? 0}%"></b></i><span>${pct(value)}</span></div>`;
}

function card(m) {
  const res = recovered[m.name] > Date.now() ? "res" : "";
  return `<article class="card ${m.level} ${res}">
    <div class="top"><div><h2>${esc(m.name)}</h2><span class="ip">${esc(m.info)}</span></div>
      <span class="st">${esc(m.status)}</span></div>
    <div class="body">
      ${gauge("CPU", m.cpu)}${gauge("RAM", m.ram)}${gauge("Disque", m.disk)}
      <div class="net">
        <div class="${m.latency == null || m.latency >= 200 ? "hot" : ""}">Latence<b>${m.latency == null ? "?" : Math.round(m.latency) + " ms"}</b></div>
        <div class="${m.loss >= 20 ? "hot" : ""}">Pertes<b>${pct(m.loss)}</b></div>
        <div>Relevé<b>${esc(m.age)}</b></div>
      </div>
      <svg viewBox="0 0 100 56" preserveAspectRatio="none" role="img" aria-label="CPU en trait plein, RAM en pointillés">
        <polyline points="${points(m.history, 0)}"/><polyline stroke-dasharray="4 3" points="${points(m.history, 1)}"/></svg>
      <div class="ports">${m.ports.map((p) => `<span class="${p.ok ? "" : "x"}">${esc(p.label)} ${p.ok ? "✔" : "✖"}</span>`).join("")}</div>
    </div>
  </article>`;
}

function toast(alert) {
  const box = $("toast");
  box.innerHTML = `<strong>${alert.end ? "✔ Alerte résolue" : "✖ Nouvelle alerte"}</strong><p class="em">${esc(alert.title)}</p>`;
  box.className = alert.end ? "on ok" : "on";
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => box.classList.remove("on"), 4000);
}

function render({ machines, alerts }) {
  for (const m of machines) {
    if (levels[m.name] === "bad" && m.level === "") recovered[m.name] = Date.now() + 5000;
    levels[m.name] = m.level;
  }
  const next = new Map(alerts.map((a) => [a.title + a.start.getTime(), !a.end]));
  if (known) {
    const changed = alerts.find((a) => {
      const before = known.get(a.title + a.start.getTime());
      return before === undefined ? !a.end : before && a.end;
    });
    if (changed) toast(changed);
  }
  known = next;

    Fx.paint($("grid"), machines.map(card).join("") || "<p>Aucune machine enregistrée.</p>");
  const open = alerts.filter((a) => !a.end).length;
  $("sum").textContent = open ? `▲ ${open} alerte(s) en cours` : "✔ Aucune alerte en cours";
  $("sum").className = open ? "bad" : "res";
    Fx.paint($("log"), alerts.map((a) => `<li class="${a.end ? "" : "bad"}">
    <strong>${a.end ? "✔ Résolue" : "✖ En cours"}</strong><p>${esc(a.title)}</p>
    <time>Début ${time(a.start)}${a.end ? ", fin " + time(a.end) : ""}</time></li>`).join("")
    || "<li>Aucune alerte.</li>");
}

// Barre de progression jusqu'au prochain rafraîchissement
function progress(seconds) {
  const bar = $("bar");
  bar.style.transition = "none";
  bar.style.width = "0";
  if (!seconds) return;
  bar.offsetWidth; // force le navigateur à repartir de zéro
  bar.style.transition = `width ${seconds}s linear`;
  bar.style.width = "100%";
}

function demoData() {
  return {
    machines: Demo.machines.map((m) => {
      const active = Object.values(m.active);
      return {
        ...m, age: "0 s", info: "Simulation",
        level: active.length ? "bad" : "",
        status: active.length ? "✖ " + active.map((a) => a.label).join(", ") : "✔ Normal",
        ports: [{ label: "Ping", ok: m.up }, { label: "Port 443", ok: m.port }]
      };
    }),
    alerts: Demo.alerts.map((a) => ({ ...a, title: `${a.machine} : ${a.label}` }))
  };
}

function clear() {
  $("grid").innerHTML = $("log").innerHTML = $("sum").textContent = "";
  $("toast").className = "";
  known = null; levels = {}; recovered = {};
  progress(0);
}

async function refresh() {
  if (!live || !connected || busy) return;
  busy = true;
  const current = session;
  try {
    const data = await Api.load();
    if (current !== session) return;
    render(data);
    progress(15);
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
  $("mode").classList.toggle("live", live);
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
  if (paused) progress(0);
};
setInterval(() => { if (!live && !paused) { Demo.tick(); render(demoData()); progress(2); } }, 2000);
setInterval(refresh, 15000);
render(demoData());