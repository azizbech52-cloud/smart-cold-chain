const h = htm.bind(React.createElement);
const { useState, useEffect, useRef } = React;
const fmtTime = ts => new Date(ts * 1000).toLocaleTimeString();
const LABEL = { NORMAL: "Chaîne du froid OK", AT_RISK: "Risque de rupture", WARNING: "Hors plage", CRITICAL: "RUPTURE", NONE: "En attente de données" };

async function api(path) {
  const r = await fetch(path);
  if (!r.ok) throw new Error(r.status);
  return r.json();
}

function Chart({ data, limits }) {
  const W = 700, H = 260, P = 34;
  if (!data.length) return h`<div class="empty">Aucune mesure</div>`;
  const temps = data.map(d => d.temperature);
  const lo = Math.min(limits.min - 2, ...temps) - 0.5, hi = Math.max(limits.max + 2, ...temps) + 0.5;
  const t0 = data[0].ts, t1 = data[data.length - 1].ts || t0 + 1;
  const x = t => P + ((t - t0) / Math.max(1, t1 - t0)) * (W - P - 10);
  const y = v => H - P - ((v - lo) / (hi - lo)) * (H - 2 * P);
  const pts = data.map(d => `${x(d.ts).toFixed(1)},${y(d.temperature).toFixed(1)}`).join(" ");
  const ticks = [0, 1, 2, 3, 4].map(i => lo + (i * (hi - lo)) / 4);
  return h`<svg viewBox="0 0 ${W} ${H}" style=${{width:"100%"}}>
    <rect x=${P} y=${y(limits.max)} width=${W - P - 10} height=${y(limits.min) - y(limits.max)} fill="#16a34a" opacity="0.15"/>
    <line x1=${P} x2=${W - 10} y1=${y(limits.max)} y2=${y(limits.max)} stroke="#ef4444" stroke-dasharray="5"/>
    <line x1=${P} x2=${W - 10} y1=${y(limits.min)} y2=${y(limits.min)} stroke="#3b82f6" stroke-dasharray="5"/>
    ${ticks.map(v => h`<g key=${v}><text x="2" y=${y(v) + 4} fill="#94a3b8" font-size="11">${v.toFixed(0)}°</text></g>`)}
    <polyline points=${pts} fill="none" stroke="#38bdf8" stroke-width="2.5"/>
    ${data.filter(d => d.temperature > limits.max || d.temperature < limits.min).map((d, i) =>
      h`<circle key=${i} cx=${x(d.ts)} cy=${y(d.temperature)} r="3.5" fill="#ef4444"/>`)}
    <text x=${P} y="14" fill="#94a3b8" font-size="11">${fmtTime(t0)}</text>
    <text x=${W - 70} y="14" fill="#94a3b8" font-size="11">${fmtTime(t1)}</text>
  </svg>`;
}

function MapView({ data }) {
  const el = useRef(null), map = useRef(null), line = useRef(null), mark = useRef(null);
  useEffect(() => {
    map.current = L.map(el.current).setView([46.6, 2.5], 6);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", { maxZoom: 18, attribution: "© OpenStreetMap" }).addTo(map.current);
    line.current = L.polyline([], { color: "#38bdf8", weight: 4 }).addTo(map.current);
    L.Icon.Default.imagePath = "/static/vendor/images/";
    return () => map.current.remove();
  }, []);
  useEffect(() => {
    if (!data.length) return;
    const path = data.map(d => [d.lat, d.lon]);
    const last = path[path.length - 1];
    line.current.setLatLngs(path);
    if (!mark.current) { mark.current = L.marker(last).addTo(map.current); map.current.fitBounds(L.latLngBounds(path).pad(0.3)); }
    mark.current.setLatLng(last);
    mark.current.bindPopup(`Camion – ${data[data.length - 1].temperature.toFixed(1)} °C`);
  }, [data]);
  return h`<div id="map" ref=${el}></div>`;
}

function App() {
  const [ids, setIds] = useState([]);
  const [sel, setSel] = useState(null);
  const [latest, setLatest] = useState(null);
  const [hist, setHist] = useState([]);
  const [alerts, setAlerts] = useState([]);
  const [tab, setTab] = useState("alerts");
  const [info, setInfo] = useState(null);
  const [err, setErr] = useState(false);

  useEffect(() => {
    let stop = false;
    const tick = async () => {
      try {
        const tr = await api("/api/transports");
        const list = tr.map(t => t.transport_id);
        setIds(list);
        const id = sel || list[0];
        if (id) {
          if (!sel) setSel(id);
          const [l, hi, al] = await Promise.all([api("/api/latest/" + id), api("/api/history/" + id + "?limit=300"), api("/api/alerts?transport_id=" + id)]);
          if (!stop) { setLatest(l); setHist(hi); setAlerts(al); }
        }
        setInfo(await api("/api/status"));
        setErr(false);
      } catch (e) { setErr(true); }
    };
    tick();
    const t = setInterval(tick, 2000);
    return () => { stop = true; clearInterval(t); };
  }, [sel]);

  const st = latest ? latest.status : "NONE";
  const limits = latest ? latest.limits : { min: 2, max: 8 };
  return h`<div>
    <header>
      <h1>❄️ Smart Cold Chain</h1>
      <div style=${{display:"flex",gap:"12px",alignItems:"center"}}>
        ${err && h`<span class="badge CRITICAL">Serveur injoignable</span>`}
        <select value=${sel || ""} onChange=${e => setSel(e.target.value)}>${ids.map(i => h`<option key=${i}>${i}</option>`)}</select>
        <span class=${"badge " + st}>${LABEL[st]}</span>
      </div>
    </header>
    <main>
      <div class="kpis">
        <div class="card kpi"><h2>Température</h2><div class="v">${latest ? latest.temperature.toFixed(1) + " °C" : "–"}</div><div class="s">Plage autorisée ${limits.min}–${limits.max} °C</div></div>
        <div class="card kpi"><h2>Humidité</h2><div class="v">${latest && latest.humidity != null ? latest.humidity.toFixed(0) + " %" : "–"}</div><div class="s">Optionnelle</div></div>
        <div class="card kpi"><h2>Hors plage depuis</h2><div class="v">${latest ? latest.excursion_seconds + " s" : "–"}</div><div class="s">Rupture au-delà de ${info ? info.limits.max_excursion_s : "…"} s</div></div>
        <div class="card kpi"><h2>Dernière mesure</h2><div class="v" style=${{fontSize:"24px"}}>${latest ? fmtTime(latest.ts) : "–"}</div><div class="s">${info ? "Temps réel : " + info.storage.realtime + " · Historique : " + info.storage.history : ""}</div></div>
      </div>
      <div class="card"><h2>Carte du transport – trajectoire GPS</h2><${MapView} data=${hist} /></div>
      <div class="card"><h2>Température en temps réel</h2><${Chart} data=${hist} limits=${limits} /></div>
      <div class="card wide">
        <div class="tabs"><button class=${tab === "alerts" ? "on" : ""} onClick=${() => setTab("alerts")}>Alertes (${alerts.length})</button><button class=${tab === "hist" ? "on" : ""} onClick=${() => setTab("hist")}>Historique</button></div>
        <div class="scroll">
        ${tab === "alerts"
          ? (alerts.length ? alerts.map((a, i) => h`<div key=${i} class=${"alert " + a.severity}>${a.message}<small>${fmtTime(a.ts)} · ${a.type}</small></div>`) : h`<div class="empty">Aucune alerte</div>`)
          : h`<table><thead><tr><th>Heure</th><th>Temp. °C</th><th>Statut</th><th>Latitude</th><th>Longitude</th></tr></thead><tbody>
              ${[...hist].reverse().map((r, i) => h`<tr key=${i}><td>${fmtTime(r.ts)}</td><td>${r.temperature.toFixed(2)}</td><td>${r.status}</td><td>${r.lat.toFixed(4)}</td><td>${r.lon.toFixed(4)}</td></tr>`)}</tbody></table>`}
        </div>
      </div>
    </main>
  </div>`;
}
ReactDOM.createRoot(document.getElementById("root")).render(h`<${App} />`);
