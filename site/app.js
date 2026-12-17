import { night, score, label } from "./astro.js";

const SITES = {
  iquique: { name: "Iquique", lat: -20.214, lon: -70.152 },
  calama: { name: "Calama", lat: -22.456, lon: -68.924 },
  "san-pedro": { name: "San Pedro de Atacama", lat: -22.911, lon: -68.2 },
  paranal: { name: "Cerro Paranal area", lat: -24.627, lon: -70.404 },
  antofagasta: { name: "Antofagasta", lat: -23.65, lon: -70.4 },
};
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const day = (iso) => new Date(iso + "T12:00:00Z").toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", timeZone: "UTC" });

async function main() {
  const run = await (await fetch("run.json")).json();
  $("banner").textContent = `Recording of a real run on ${run.recorded_at.slice(0, 10)} (${run.recorded_at.slice(11, 16)} UTC) against the Firestore and Pub/Sub emulators. The weather inputs are simulated (${run.weather_data}), because the machine it ran on could not reach Open-Meteo.`;
  $("issued").textContent = `Issued after the night of ${run.issued_on}, for the next seven nights. Each cell: score, cloud cover forecast, Moon lit fraction.`;

  const nights = [...new Set(run.forecasts.map((f) => f.night_of))].sort();
  let html = `<div></div>` + nights.map((n) => `<div class="h">${day(n)}</div>`).join("");
  for (const key of Object.keys(SITES)) {
    html += `<div class="s">${esc(SITES[key].name)}</div>`;
    for (const n of nights) {
      const f = run.forecasts.find((x) => x.site === key && x.night_of === n);
      html += f ? `<div class="cell ${f.label}" title="dark ${f.dark_start}-${f.dark_end}, ${f.moonless_dark_hours} h without Moon"><b>${f.score}</b>${Math.round(f.cloud)}% cloud<br>Moon ${Math.round(f.moon_illumination * 100)}%</div>` : `<div></div>`;
    }
  }
  $("grid").innerHTML = html;

  const t0 = Date.parse(run.events[0].at);
  $("events").innerHTML = run.events.map((e) => `<li><time>+${Math.round((Date.parse(e.at) - t0) / 1000)} s</time>${esc(e.text)}</li>`).join("")
    + `<li><time>done</time>${run.checks.filter((c) => c.ok).length} of ${run.checks.length} checks passed. ${run.alerts.length} alerts stored for nights scoring 50 or more.</li>`;
  $("play").onclick = () => {
    const items = [...document.querySelectorAll("#events li")];
    items.forEach((li) => li.classList.add("hidden"));
    let last = 0;
    items.forEach((li, i) => {
      const e = run.events[i];
      const at = e ? (Date.parse(e.at) - t0) / 1000 : last + 1;
      last = at;
      setTimeout(() => li.classList.remove("hidden"), at * 100 + 300);  // ten times faster than real time
    });
  };

  const m = run.model;
  $("model").innerHTML = `<p class="note">Mean absolute error of the night cloud cover forecast, in percentage points, over ${m.n.toLocaleString("en")} held-out forecasts (2025 and 2026, 1 to 7 nights ahead). Measured on the simulated data, so these numbers show the method works, not how good a real forecast is.</p>
  <table><tr><th>Method</th><th>Error</th></tr>
  <tr><td>HistGradientBoostingRegressor (this project)</td><td><b>${m.mae_model.toFixed(2)}</b></td></tr>
  <tr><td>Persistence: tomorrow looks like tonight</td><td>${m.mae_persistence.toFixed(2)}</td></tr>
  <tr><td>Climatology: average for that place and month</td><td>${m.mae_climatology.toFixed(2)}</td></tr></table>`;

  const sel = $("site");
  sel.innerHTML = Object.entries(SITES).map(([k, s]) => `<option value="${k}">${esc(s.name)}</option>`).join("");
  sel.value = "san-pedro";
  $("date").value = nights[0];
  const update = () => {
    const s = SITES[sel.value], cloud = +$("cloud").value;
    $("cloudv").textContent = cloud + "%";
    if (!$("date").value) return;
    const n = night(s.lat, s.lon, $("date").value);
    const v = score(cloud, n.dark_hours, n.moonless_dark_hours, n.moon_illumination);
    $("result").innerHTML = `<div><span>Score</span><b>${v}</b> ${label(v)}</div>
      <div><span>Fully dark</span><b>${n.dark_start ?? "-"} to ${n.dark_end ?? "-"}</b></div>
      <div><span>Dark hours</span><b>${n.dark_hours}</b></div>
      <div><span>Dark and no Moon</span><b>${n.moonless_dark_hours} h</b></div>
      <div><span>Moon lit at midnight</span><b>${Math.round(n.moon_illumination * 100)}%</b></div>`;
  };
  ["site", "date", "cloud"].forEach((id) => $(id).addEventListener("input", update));
  update();
}
main();
