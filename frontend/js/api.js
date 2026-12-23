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
      const level = stale ? "warn" : a.active_alerts ? "bad" : "ok";
      const status = {
        stale: `▲ Données anciennes (${a.age_s} s)`, never: "▲ Aucune donnée reçue",
        disabled: "▲ Désactivée",
        ok: a.active_alerts ? `✖ ${a.active_alerts} alerte(s)` : "✔ Normal" }[a.state];
      return {
        name: a.name, level, status,
        cpu: m?.cpu_pct, ram: m?.ram_pct,
        disk: m?.disks.length ? Math.max(...m.disks.map((d) => d.pct)) : null,
        history: past.points.map((p) => [p.cpu, p.ram]),
        lines: a.checks.map((c) => c.kind === "ping"
          ? `Ping ${c.target} : ${c.success ? "✔ " + Math.round(c.latency_ms) + " ms" : "✖ sans réponse"}, pertes ${c.loss_pct} %`
          : `Port ${c.target}:${c.port} : ${c.success ? "✔ ouvert" : "✖ fermé"}`)
      };
    }));
    const alerts = history.alerts.map((a) => ({ title: a.message,
      start: new Date(a.started_at), end: a.resolved_at ? new Date(a.resolved_at) : null }));
    return { machines, alerts };
  }

  return { configure, load };
})();
