// Simulation dans le navigateur : aucun appel reseau.
const Demo = (() => {
  const LIMITS = { cpu: 90, ram: 90, disk: 90, latency: 200, loss: 20 };
  const LABELS = { cpu: "CPU", ram: "RAM", disk: "Disque", latency: "Latence", loss: "Pertes",
                   ping: "Ping sans réponse", port: "Port fermé" };
  const FAILS = 3, OK = 2;
  const machines = ["serveur-web", "base-de-donnees", "pc-bureau", "vm-virtualbox"].map((name, i) => ({
    name, cpu: 20 + i * 8, ram: 40 + i * 7, disk: 45 + i * 9, latency: 12 + i * 5,
    loss: 0, up: true, port: true, outage: 0, kind: "", history: [], counters: {}, active: {}
  }));
  const alerts = [];
  let turn = 0;

  const drift = (v, base) => Math.max(1, Math.min(88, v + (base - v) * 0.2 + Math.random() * 10 - 5));

  function fail(machine = machines[Math.floor(Math.random() * machines.length)]) {
    machine.kind = ["cpu", "ping", "port", "disk"][turn++ % 4];
    machine.outage = 8;
  }

  function judge(m, key, bad) {
    const c = m.counters[key] ||= { bad: 0, good: 0 };
    c.bad = bad ? c.bad + 1 : 0;
    c.good = bad ? 0 : c.good + 1;
    if (!m.active[key] && c.bad >= FAILS) {
      m.active[key] = { machine: m.name, label: LABELS[key], start: new Date(), end: null };
      alerts.unshift(m.active[key]);
      alerts.length = Math.min(alerts.length, 30);
    } else if (m.active[key] && c.good >= OK) {
      m.active[key].end = new Date();
      delete m.active[key];
    }
  }

  function tick() {
    machines.forEach((m, i) => {
      const k = m.outage > 0 ? m.kind : "";
      if (m.outage > 0) m.outage--;
      m.cpu = k === "cpu" ? 97 : drift(m.cpu, 25 + i * 8);
      m.ram = drift(m.ram, 45 + i * 7);
      m.disk = k === "disk" ? 95 : 45 + i * 9;
      m.up = k !== "ping";
      m.port = k !== "port";
      m.latency = m.up ? drift(m.latency, 15 + i * 5) : null;
      m.loss = m.up ? 0 : 100;
      m.history.push([m.cpu, m.ram]);
      if (m.history.length > 40) m.history.shift();
      for (const key of ["cpu", "ram", "disk", "latency", "loss"]) judge(m, key, m[key] >= LIMITS[key]);
      judge(m, "ping", !m.up);
      judge(m, "port", !m.port);
    });
  }

  for (let i = 0; i < 20; i++) tick();
  return { machines, alerts, tick, fail };
})();
