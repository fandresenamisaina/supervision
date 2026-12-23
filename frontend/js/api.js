// Lecture de l'API. La cle reste dans l'onglet (sessionStorage), jamais dans le code.
const Api = (() => {
  let base = "", key = "";

  function configure(url, readKey) {
    const u = new URL(url);
    const local = ["127.0.0.1", "localhost"].includes(u.hostname);
    if (u.protocol !== "https:" && !(local && u.protocol === "http:"))
      throw new Error("L’adresse doit commencer par https:// (http accepté en local).");
    base = u.origin;
    key = readKey.trim();
  }

  async function get(path) {
    let res;
    try {
      res = await fetch(base + "/api/v1" + path, {
        headers: { Authorization: "Bearer " + key }, signal: AbortSignal.timeout(60000) });
    } catch {
      throw new Error("API injoignable. Vérifiez qu’elle tourne et que CORS autorise cette page.");
    }
    if (res.status === 401 || res.status === 403) throw new Error("Clé de lecture refusée.");
    if (res.status === 429) throw new Error("Trop de requêtes, nouvel essai dans un instant.");
    if (!res.ok) throw new Error("Erreur de l’API : HTTP " + res.status);
    return res.json();
  }

  async function load() {
    const [overview, history] = await Promise.all([get("/overview"), get("/alerts?limit=30")]);
    const machines = await Promise.all(overview.agents.map(async (a) => {
      const past = await get(`/agents/${a.id}/metrics?range=1h`);
      const m = a.metrics, stale = a.state !== "ok";
      const level = stale ? "mute" : a.active_alerts ? "bad" : "";
      const status = {
        stale: "▲ Données anciennes", never: "▲ Aucune donnée",
        disabled: "▲ Désactivée",
        ok: a.active_alerts ? `✖ ${a.active_alerts} alerte(s)` : "✔ Normal" }[a.state];
      const pings = a.checks.filter((c) => c.kind === "ping");
      const times = pings.map((c) => c.latency_ms).filter((v) => v != null);
      return {
        name: a.name, level, status, info: a.os || "",
        cpu: m?.cpu_pct, ram: m?.ram_pct,
        disk: m?.disks.length ? Math.max(...m.disks.map((d) => d.pct)) : null,
        latency: times.length ? times.reduce((x, y) => x + y, 0) / times.length : null,
        loss: pings.length ? Math.max(...pings.map((c) => c.loss_pct ?? 0)) : null,
        age: a.age_s == null ? "?" : a.age_s + " s",
        history: past.points.map((p) => [p.cpu, p.ram]),
        ports: a.checks.map((c) => ({ ok: c.success,
          label: c.kind === "ping" ? `Ping ${c.target}` : `${c.target}:${c.port}` }))
      };
    }));
    const alerts = history.alerts.map((a) => ({ title: a.message,
      start: new Date(a.started_at), end: a.resolved_at ? new Date(a.resolved_at) : null }));
    return { machines, alerts };
  }

  return { configure, load };
})();