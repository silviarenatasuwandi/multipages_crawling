"""
app.py — Tahap 5: Dashboard Web Akademik Analisis Bibliometrik (Flask + Plotly).

Menyajikan 5 tab:
1. Ringkasan
2. Peta Ko-sitasi
3. Jaringan Sitasi
4. Kopling Bibliografis
5. Tabel

Fitur:
- Desain akademik bersih tanpa emoji
- Graf jaringan interaktif berbasis Plotly (hover, zoom, pan, pilih jumlah node)
- Penamaan klaster Louvain yang tersimpan permanen di hasil_slr/graf/cluster_names.json
"""

from __future__ import annotations

import csv
import json
import os
from functools import lru_cache
from pathlib import Path

import networkx as nx
from flask import Flask, jsonify, render_template_string, request
from werkzeug.middleware.proxy_fix import ProxyFix

ROOT_DIR = Path(__file__).resolve().parent
GRAF_DIR = ROOT_DIR / "hasil_slr" / "graf"
CLUSTER_NAMES_FILE = GRAF_DIR / "cluster_names.json"

app = Flask(__name__)
app.json.sort_keys = False

# Dukung deployment di belakang reverse proxy (Nginx) pada sub-path, mis. /lulc
app.wsgi_app = ProxyFix(
    app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1
)


def baca_csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def baca_ringkasan() -> dict:
    p = GRAF_DIR / "ringkasan_graf.json"
    if not p.exists():
        return {}
    return json.loads(p.read_text(encoding="utf-8"))


def baca_nama_klaster() -> dict[str, dict[str, str]]:
    if not CLUSTER_NAMES_FILE.exists():
        return {"kositasi": {}, "sitasi": {}, "kopling": {}}
    data = json.loads(CLUSTER_NAMES_FILE.read_text(encoding="utf-8"))
    for k in ("kositasi", "sitasi", "kopling"):
        data.setdefault(k, {})
    return data


def simpan_nama_klaster(data: dict[str, dict[str, str]]) -> None:
    GRAF_DIR.mkdir(parents=True, exist_ok=True)
    CLUSTER_NAMES_FILE.write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8"
    )


@lru_cache(maxsize=16)
def hitung_layout_graf(jenis: str, top_n: int) -> dict:
    """Bangun subgraf Top-N berdasarkan weighted_degree dan hitung posisi spring_layout."""
    nodes = baca_csv(GRAF_DIR / f"nodes_{jenis}.csv")
    edges = baca_csv(GRAF_DIR / f"edges_{jenis}.csv")

    if not nodes:
        return {"nodes": [], "edges": [], "clusters": []}

    nodes_teratas = nodes[:top_n]
    id_set = {n["id"] for n in nodes_teratas}

    G = nx.Graph()
    for n in nodes_teratas:
        G.add_node(n["id"], **n)

    edges_terpilih = []
    for e in edges:
        if e["source"] in id_set and e["target"] in id_set:
            w = float(e.get("weight", 1) or 1)
            G.add_edge(e["source"], e["target"], weight=w)
            edges_terpilih.append(
                {"source": e["source"], "target": e["target"], "weight": w}
            )

    pos = nx.spring_layout(G, weight="weight", seed=42, k=0.45, iterations=60)

    nodes_out = []
    clusters_set = set()
    for n in nodes_teratas:
        nid = n["id"]
        x, y = pos.get(nid, (0.0, 0.0))
        cl = str(n.get("cluster", "0"))
        clusters_set.add(cl)
        nodes_out.append(
            {
                "id": nid,
                "label": n.get("label", nid),
                "node_type": n.get("node_type", ""),
                "year": n.get("year", ""),
                "doi": n.get("doi", ""),
                "cited_in_corpus": int(float(n.get("cited_in_corpus", 0) or 0)),
                "cluster": cl,
                "degree": int(float(n.get("degree", 0) or 0)),
                "weighted_degree": float(n.get("weighted_degree", 0) or 0),
                "betweenness": float(n.get("betweenness", 0) or 0),
                "x": round(float(x), 5),
                "y": round(float(y), 5),
            }
        )

    clusters_sorted = sorted(clusters_set, key=lambda c: int(c) if c.isdigit() else 999)
    return {"nodes": nodes_out, "edges": edges_terpilih, "clusters": clusters_sorted}


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Analisis Bibliometrik SLR — LULC Sentinel-2 &amp; Machine Learning</title>
  <script src="https://cdn.plot.ly/plotly-2.35.2.min.js"></script>
  <style>
    :root {
      --bg: #f6f7f9;
      --surface: #ffffff;
      --border: #d8dee6;
      --text: #1b2430;
      --muted: #526071;
      --primary: #1d3557;
      --accent: #2b5876;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }
    header {
      background: var(--primary);
      color: #ffffff;
      padding: 20px 32px;
      border-bottom: 3px solid #102138;
    }
    header h1 {
      margin: 0 0 4px 0;
      font-family: Georgia, "Times New Roman", serif;
      font-size: 1.45rem;
      font-weight: 600;
      letter-spacing: 0.2px;
    }
    header p {
      margin: 0;
      font-size: 0.9rem;
      color: #d6e0ec;
    }
    nav.tabs {
      display: flex;
      gap: 4px;
      background: #e9edf2;
      padding: 10px 32px 0 32px;
      border-bottom: 1px solid var(--border);
      flex-wrap: wrap;
    }
    nav.tabs button {
      border: 1px solid transparent;
      border-bottom: none;
      background: transparent;
      color: var(--muted);
      padding: 10px 18px;
      font-size: 0.92rem;
      font-weight: 600;
      cursor: pointer;
      border-radius: 6px 6px 0 0;
    }
    nav.tabs button.active {
      background: var(--surface);
      color: var(--primary);
      border-color: var(--border);
      margin-bottom: -1px;
      padding-bottom: 11px;
    }
    main {
      max-width: 1360px;
      margin: 24px auto;
      padding: 0 24px 40px 24px;
    }
    .tab-panel { display: none; }
    .tab-panel.active { display: block; }
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 16px;
      margin-bottom: 22px;
    }
    .card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 6px;
      padding: 18px 20px;
      margin-bottom: 20px;
    }
    .kpi-card .label {
      font-size: 0.8rem;
      text-transform: uppercase;
      letter-spacing: 0.5px;
      color: var(--muted);
    }
    .kpi-card .value {
      font-family: Georgia, "Times New Roman", serif;
      font-size: 1.7rem;
      font-weight: 700;
      color: var(--primary);
      margin-top: 4px;
    }
    h2 {
      font-family: Georgia, "Times New Roman", serif;
      font-size: 1.15rem;
      margin: 0 0 12px 0;
      color: var(--primary);
      border-bottom: 1px solid #edf0f4;
      padding-bottom: 8px;
    }
    .two-col {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 20px;
    }
    .graph-layout {
      display: grid;
      grid-template-columns: 1fr 310px;
      gap: 18px;
      align-items: start;
    }
    @media (max-width: 980px) {
      .two-col, .graph-layout { grid-template-columns: 1fr; }
    }
    .controls {
      display: flex;
      gap: 14px;
      align-items: center;
      flex-wrap: wrap;
      margin-bottom: 12px;
      font-size: 0.9rem;
    }
    select, input[type="text"] {
      padding: 6px 10px;
      border: 1px solid var(--border);
      border-radius: 4px;
      font-size: 0.9rem;
      color: var(--text);
      background: #fff;
    }
    button.btn {
      background: var(--primary);
      color: #fff;
      border: none;
      padding: 7px 14px;
      border-radius: 4px;
      font-size: 0.88rem;
      font-weight: 600;
      cursor: pointer;
    }
    button.btn:hover { background: var(--accent); }
    .cluster-item {
      display: flex;
      flex-direction: column;
      gap: 4px;
      margin-bottom: 10px;
    }
    .cluster-item label {
      font-size: 0.82rem;
      font-weight: 600;
      color: var(--muted);
    }
    table {
      width: 100%;
      border-collapse: collapse;
      font-size: 0.88rem;
    }
    th, td {
      text-align: left;
      padding: 9px 10px;
      border-bottom: 1px solid #e6ebf1;
      vertical-align: top;
    }
    th {
      background: #f3f5f8;
      color: var(--primary);
      font-weight: 600;
      position: sticky;
      top: 0;
    }
    .table-wrap {
      max-height: 520px;
      overflow: auto;
      border: 1px solid var(--border);
      border-radius: 4px;
    }
    .status-msg {
      font-size: 0.82rem;
      color: #1b6b3a;
      margin-top: 6px;
      min-height: 18px;
    }
    .plot-box { width: 100%; height: 620px; }
    .plot-small { width: 100%; height: 340px; }
  </style>
</head>
<body>
  <header>
    <h1>Dashboard Analisis Bibliometrik Berbasis Graf (SLR)</h1>
    <p>Topik: Land Use and Land Cover (LULC) Classification Menggunakan Citra Sentinel-2 dan Machine Learning (XGBoost)</p>
  </header>

  <nav class="tabs">
    <button class="active" onclick="bukaTab('ringkasan', this)">Ringkasan</button>
    <button onclick="bukaTab('kositasi', this)">Peta Ko-sitasi</button>
    <button onclick="bukaTab('sitasi', this)">Jaringan Sitasi</button>
    <button onclick="bukaTab('kopling', this)">Kopling Bibliografis</button>
    <button onclick="bukaTab('tabel', this)">Tabel</button>
  </nav>

  <main>
    <!-- TAB 1: RINGKASAN -->
    <section id="tab-ringkasan" class="tab-panel active">
      <div class="kpi-grid">
        <div class="card kpi-card">
          <div class="label">Total Artikel Sumber</div>
          <div class="value">{{ ringkasan.get('total_paper', 0) }}</div>
        </div>
        <div class="card kpi-card">
          <div class="label">Referensi Unik</div>
          <div class="value">{{ ringkasan.get('total_referensi_unik', 0) }}</div>
        </div>
        <div class="card kpi-card">
          <div class="label">Pasangan Sitasi Unik</div>
          <div class="value">{{ ringkasan.get('total_pasangan_sitasi', 0) }}</div>
        </div>
        <div class="card kpi-card">
          <div class="label">Klaster Ko-sitasi (Louvain)</div>
          <div class="value">{{ ringkasan.get('graf', {}).get('kositasi', {}).get('num_clusters', 0) }}</div>
        </div>
      </div>

      <div class="card">
        <h2>Perbandingan Metrik Tiga Graf Bibliometrik</h2>
        <table>
          <thead>
            <tr>
              <th>Jenis Graf</th>
              <th>Node</th>
              <th>Edge</th>
              <th>Density</th>
              <th>Jumlah Klaster</th>
              <th>Modularity</th>
            </tr>
          </thead>
          <tbody>
            {% for key in ['sitasi', 'kositasi', 'kopling'] %}
              {% set g = ringkasan.get('graf', {}).get(key, {}) %}
              <tr>
                <td><strong>{{ g.get('nama', key) }}</strong></td>
                <td>{{ g.get('nodes', 0) }}</td>
                <td>{{ g.get('edges', 0) }}</td>
                <td>{{ g.get('density', 0) }}</td>
                <td>{{ g.get('num_clusters', 0) }}</td>
                <td>{{ g.get('modularity', 0) }}</td>
              </tr>
            {% endfor %}
          </tbody>
        </table>
      </div>

      <div class="two-col">
        <div class="card">
          <h2>Top 10 Referensi Ko-sitasi Tertinggi</h2>
          <div id="chart-top-kositasi" class="plot-small"></div>
        </div>
        <div class="card">
          <h2>Uji Ketahanan Ambang Ko-sitasi (k, w)</h2>
          <div id="chart-ketahanan" class="plot-small"></div>
        </div>
      </div>
    </section>

    <!-- TAB 2: PETA KO-SITASI -->
    <section id="tab-kositasi" class="tab-panel">
      <div class="graph-layout">
        <div class="card">
          <h2>Peta Jaringan Ko-sitasi Referensi</h2>
          <div class="controls">
            <label>Tampilkan Top Node:
              <select id="topn-kositasi" onchange="muatGraf('kositasi')">
                <option value="50">50 node</option>
                <option value="100" selected>100 node</option>
                <option value="150">150 node</option>
                <option value="250">250 node</option>
              </select>
            </label>
          </div>
          <div id="plot-kositasi" class="plot-box"></div>
        </div>
        <div class="card">
          <h2>Penamaan Klaster (Ko-sitasi)</h2>
          <div id="cluster-form-kositasi"></div>
          <button class="btn" onclick="simpanKlaster('kositasi')">Simpan Nama Klaster</button>
          <div id="status-kositasi" class="status-msg"></div>
        </div>
      </div>
    </section>

    <!-- TAB 3: JARINGAN SITASI -->
    <section id="tab-sitasi" class="tab-panel">
      <div class="graph-layout">
        <div class="card">
          <h2>Jaringan Sitasi Langsung (Artikel ke Referensi)</h2>
          <div class="controls">
            <label>Tampilkan Top Node:
              <select id="topn-sitasi" onchange="muatGraf('sitasi')">
                <option value="80">80 node</option>
                <option value="120" selected>120 node</option>
                <option value="200">200 node</option>
              </select>
            </label>
          </div>
          <div id="plot-sitasi" class="plot-box"></div>
        </div>
        <div class="card">
          <h2>Penamaan Klaster (Sitasi)</h2>
          <div id="cluster-form-sitasi"></div>
          <button class="btn" onclick="simpanKlaster('sitasi')">Simpan Nama Klaster</button>
          <div id="status-sitasi" class="status-msg"></div>
        </div>
      </div>
    </section>

    <!-- TAB 4: KOPLING BIBLIOGRAFIS -->
    <section id="tab-kopling" class="tab-panel">
      <div class="graph-layout">
        <div class="card">
          <h2>Peta Kopling Bibliografis (Artikel Sumber)</h2>
          <div class="controls">
            <label>Tampilkan Top Node:
              <select id="topn-kopling" onchange="muatGraf('kopling')">
                <option value="50">50 node</option>
                <option value="100" selected>100 node</option>
                <option value="150">150 node</option>
                <option value="250">250 node</option>
              </select>
            </label>
          </div>
          <div id="plot-kopling" class="plot-box"></div>
        </div>
        <div class="card">
          <h2>Penamaan Klaster (Kopling)</h2>
          <div id="cluster-form-kopling"></div>
          <button class="btn" onclick="simpanKlaster('kopling')">Simpan Nama Klaster</button>
          <div id="status-kopling" class="status-msg"></div>
        </div>
      </div>
    </section>

    <!-- TAB 5: TABEL -->
    <section id="tab-tabel" class="tab-panel">
      <div class="card">
        <h2>Tabel Data Analisis Bibliometrik</h2>
        <p style="margin: -4px 0 12px 0; font-size: 0.88rem; color: var(--muted);">
          Klik judul kolom untuk mengurutkan data, atau gunakan kotak pencarian untuk menyaring baris.
        </p>
        <div class="controls" style="justify-content: space-between;">
          <div style="display: flex; gap: 12px; align-items: center; flex-wrap: wrap;">
            <label>Pilih Tabel:
              <select id="pilih-tabel" onchange="muatTabel()">
                <option value="top_kositasi">Peringkat Referensi Ko-sitasi</option>
                <option value="nodes_kositasi">Semua Node Graf Ko-sitasi</option>
                <option value="nodes_kopling">Semua Node Graf Kopling Bibliografis</option>
                <option value="uji_ketahanan_ambang">Uji Ketahanan Ambang (k, w)</option>
              </select>
            </label>
            <label>Cari:
              <input type="text" id="cari-tabel" placeholder="ketik judul, tahun, DOI, atau klaster..." oninput="filterTabel()" style="width: 260px;" />
            </label>
            <button class="btn" style="background: #ffffff; color: var(--text); border: 1px solid var(--border);" onclick="unduhCSV()">Unduh CSV</button>
          </div>
          <span id="info-baris" style="font-size: 0.85rem; color: var(--muted);"></span>
        </div>
        <div class="table-wrap">
          <table id="data-tabel">
            <thead></thead>
            <tbody></tbody>
          </table>
        </div>
      </div>
    </section>
  </main>

  <script>
    const SCRIPT_ROOT = "{{ request.script_root }}";
    const PALET_WARNA = [
      "#1d3557", "#2a9d8f", "#e76f51", "#e9c46a", "#457b9d",
      "#6d597a", "#b56576", "#3d5a80", "#588157", "#bc4749",
      "#264653", "#8d99ae", "#a44a3f", "#4a5759", "#3a86ff"
    ];
    let clusterNames = {{ cluster_names | tojson }};
    let tabelRows = [];
    let filteredRows = [];
    let sortCol = null;
    let sortAsc = true;
    const grafLoaded = {};

    function bukaTab(nama, btn) {
      document.querySelectorAll(".tab-panel").forEach(p => p.classList.remove("active"));
      document.querySelectorAll("nav.tabs button").forEach(b => b.classList.remove("active"));
      document.getElementById("tab-" + nama).classList.add("active");
      btn.classList.add("active");

      if (["kositasi", "sitasi", "kopling"].includes(nama)) {
        if (!grafLoaded[nama]) {
          muatGraf(nama);
          grafLoaded[nama] = true;
        } else {
          Plotly.Plots.resize("plot-" + nama);
        }
      }
      if (nama === "tabel" && tabelRows.length === 0) {
        muatTabel();
      }
    }

    function namaKlaster(jenis, cid) {
      const custom = (clusterNames[jenis] || {})[String(cid)];
      return custom && custom.trim() ? `Klaster ${cid}: ${custom.trim()}` : `Klaster ${cid}`;
    }

    async function muatGraf(jenis) {
      const topN = document.getElementById("topn-" + jenis).value;
      const resp = await fetch(`${SCRIPT_ROOT}/api/graph/${jenis}?top_n=${topN}`);
      const data = await resp.json();
      renderFormKlaster(jenis, data.clusters);
      gambarPlotlyGraf(jenis, data);
    }

    function renderFormKlaster(jenis, clusters) {
      const container = document.getElementById("cluster-form-" + jenis);
      container.innerHTML = "";
      clusters.forEach(cid => {
        const div = document.createElement("div");
        div.className = "cluster-item";
        const val = (clusterNames[jenis] || {})[String(cid)] || "";
        div.innerHTML = `
          <label>Klaster ${cid}</label>
          <input type="text" data-cluster="${cid}" value="${val.replace(/"/g, '&quot;')}" placeholder="Beri nama topik klaster..." />
        `;
        container.appendChild(div);
      });
    }

    async function simpanKlaster(jenis) {
      const inputs = document.querySelectorAll(`#cluster-form-${jenis} input`);
      clusterNames[jenis] = clusterNames[jenis] || {};
      inputs.forEach(inp => {
        clusterNames[jenis][inp.dataset.cluster] = inp.value.trim();
      });
      const resp = await fetch(`${SCRIPT_ROOT}/api/cluster-names`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(clusterNames)
      });
      if (resp.ok) {
        document.getElementById("status-" + jenis).textContent = "Nama klaster tersimpan.";
        muatGraf(jenis);
      }
    }

    function gambarPlotlyGraf(jenis, data) {
      const posMap = {};
      data.nodes.forEach(n => { posMap[n.id] = n; });

      const edgeX = [];
      const edgeY = [];
      data.edges.forEach(e => {
        const s = posMap[e.source];
        const t = posMap[e.target];
        if (s && t) {
          edgeX.push(s.x, t.x, null);
          edgeY.push(s.y, t.y, null);
        }
      });

      const traces = [{
        x: edgeX,
        y: edgeY,
        mode: "lines",
        line: { width: 0.6, color: "rgba(130, 145, 165, 0.35)" },
        hoverinfo: "none",
        showlegend: false
      }];

      data.clusters.forEach((cid, idx) => {
        const group = data.nodes.filter(n => n.cluster === String(cid));
        const maxW = Math.max(...data.nodes.map(n => n.weighted_degree), 1);
        traces.push({
          x: group.map(n => n.x),
          y: group.map(n => n.y),
          mode: "markers",
          name: namaKlaster(jenis, cid),
          marker: {
            size: group.map(n => 9 + 24 * Math.sqrt(n.weighted_degree / maxW)),
            color: PALET_WARNA[idx % PALET_WARNA.length],
            line: { width: 1, color: "#ffffff" },
            opacity: 0.9
          },
          text: group.map(n =>
            `<b>${n.label.slice(0, 90)}</b><br>` +
            `Tahun: ${n.year || "-"} | ${namaKlaster(jenis, cid)}<br>` +
            `Degree: ${n.degree} | Weighted Degree: ${n.weighted_degree}<br>` +
            `Betweenness: ${n.betweenness}`
          ),
          hoverinfo: "text"
        });
      });

      Plotly.newPlot("plot-" + jenis, traces, {
        margin: { l: 10, r: 10, t: 10, b: 10 },
        hovermode: "closest",
        xaxis: { showgrid: false, zeroline: false, showticklabels: false },
        yaxis: { showgrid: false, zeroline: false, showticklabels: false },
        legend: { orientation: "v", x: 1.01, y: 1, font: { size: 11 } },
        paper_bgcolor: "#ffffff",
        plot_bgcolor: "#fafbfd"
      }, { responsive: true });
    }

    async function muatTabel() {
      const jenis = document.getElementById("pilih-tabel").value;
      const resp = await fetch(`${SCRIPT_ROOT}/api/table/${jenis}`);
      tabelRows = await resp.json();
      sortCol = null;
      sortAsc = true;
      document.getElementById("cari-tabel").value = "";
      filteredRows = tabelRows.slice();
      renderTabel(filteredRows);
    }

    function filterTabel() {
      const q = document.getElementById("cari-tabel").value.toLowerCase().trim();
      filteredRows = !q
        ? tabelRows.slice()
        : tabelRows.filter(r =>
            Object.values(r).some(v => String(v).toLowerCase().includes(q))
          );
      renderTabel(filteredRows);
    }

    function urutkanTabel(kolom) {
      if (sortCol === kolom) {
        sortAsc = !sortAsc;
      } else {
        sortCol = kolom;
        sortAsc = true;
      }
      filteredRows.sort((a, b) => {
        const va = a[kolom] ?? "";
        const vb = b[kolom] ?? "";
        const na = Number(va);
        const nb = Number(vb);
        if (va !== "" && vb !== "" && !Number.isNaN(na) && !Number.isNaN(nb)) {
          return sortAsc ? na - nb : nb - na;
        }
        return sortAsc
          ? String(va).localeCompare(String(vb))
          : String(vb).localeCompare(String(va));
      });
      renderTabel(filteredRows);
    }

    function renderTabel(rows) {
      const thead = document.querySelector("#data-tabel thead");
      const tbody = document.querySelector("#data-tabel tbody");
      const info = document.getElementById("info-baris");
      thead.innerHTML = "";
      tbody.innerHTML = "";

      const tampil = rows.slice(0, 500);
      info.textContent = `Menampilkan ${tampil.length} dari ${rows.length} baris`;

      if (!rows.length) {
        tbody.innerHTML = "<tr><td>Tidak ada data.</td></tr>";
        return;
      }
      const cols = Object.keys(rows[0]);
      const trHead = document.createElement("tr");
      cols.forEach(c => {
        const th = document.createElement("th");
        th.style.cursor = "pointer";
        th.style.userSelect = "none";
        const tanda = sortCol === c ? (sortAsc ? " ▲" : " ▼") : "";
        th.textContent = c + tanda;
        th.onclick = () => urutkanTabel(c);
        trHead.appendChild(th);
      });
      thead.appendChild(trHead);

      tampil.forEach(r => {
        const tr = document.createElement("tr");
        cols.forEach(c => {
          const td = document.createElement("td");
          td.textContent = r[c];
          tr.appendChild(td);
        });
        tbody.appendChild(tr);
      });
    }

    function unduhCSV() {
      if (!filteredRows.length) return;
      const cols = Object.keys(filteredRows[0]);
      const esc = v => `"${String(v ?? "").replace(/"/g, '""')}"`;
      const lines = [cols.map(esc).join(",")];
      filteredRows.forEach(r => lines.push(cols.map(c => esc(r[c])).join(",")));
      const blob = new Blob(["\uFEFF" + lines.join("\n")], { type: "text/csv;charset=utf-8;" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${document.getElementById("pilih-tabel").value}.csv`;
      a.click();
      URL.revokeObjectURL(url);
    }

    async function muatRingkasanCharts() {
      const [topResp, ketResp] = await Promise.all([
        fetch(`${SCRIPT_ROOT}/api/table/top_kositasi`),
        fetch(`${SCRIPT_ROOT}/api/table/uji_ketahanan_ambang`)
      ]);
      const topData = (await topResp.json()).slice(0, 10).reverse();
      const ketData = await ketResp.json();

      Plotly.newPlot("chart-top-kositasi", [{
        type: "bar",
        orientation: "h",
        y: topData.map(r => (r.ref_title || r.label || "").slice(0, 38) + "..."),
        x: topData.map(r => Number(r.cocitation_weighted_degree || r.weighted_degree || 0)),
        marker: { color: "#1d3557" }
      }], {
        margin: { l: 210, r: 20, t: 10, b: 40 },
        xaxis: { title: "Weighted Degree" },
        paper_bgcolor: "#ffffff",
        plot_bgcolor: "#ffffff"
      }, { responsive: true });

      Plotly.newPlot("chart-ketahanan", [{
        type: "scatter",
        mode: "lines+markers",
        x: ketData.map(r => `k>=${r.min_dikutip_k}, w>=${r.min_kositasi_w}`),
        y: ketData.map(r => Number(r.nodes || 0)),
        name: "Jumlah Node",
        marker: { color: "#2a9d8f", size: 8 }
      }, {
        type: "scatter",
        mode: "lines+markers",
        x: ketData.map(r => `k>=${r.min_dikutip_k}, w>=${r.min_kositasi_w}`),
        y: ketData.map(r => Number(r.modularity || 0)),
        yaxis: "y2",
        name: "Modularity",
        marker: { color: "#e76f51", size: 8 }
      }], {
        margin: { l: 55, r: 55, t: 10, b: 70 },
        yaxis: { title: "Node" },
        yaxis2: { title: "Modularity", overlaying: "y", side: "right" },
        legend: { orientation: "h", y: 1.12 },
        paper_bgcolor: "#ffffff",
        plot_bgcolor: "#ffffff"
      }, { responsive: true });
    }

    muatRingkasanCharts();
  </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(
        HTML_TEMPLATE,
        ringkasan=baca_ringkasan(),
        cluster_names=baca_nama_klaster(),
    )


@app.route("/api/graph/<jenis>")
def api_graph(jenis: str):
    if jenis not in ("kositasi", "sitasi", "kopling"):
        return jsonify({"error": "Jenis graf tidak dikenal"}), 404
    top_n = max(20, min(300, int(request.args.get("top_n", 100))))
    return jsonify(hitung_layout_graf(jenis, top_n))


@app.route("/api/table/<nama>")
def api_table(nama: str):
    cluster_names = baca_nama_klaster()

    if nama in ("top_kositasi", "nodes_kositasi"):
        raw = baca_csv(GRAF_DIR / "nodes_kositasi.csv")
        k_map = cluster_names.get("kositasi", {})
        out = []
        for idx, r in enumerate(raw, start=1):
            cid = str(r.get("cluster", ""))
            cname = k_map.get(cid, "").strip() or f"Klaster {cid}"
            out.append(
                {
                    "rank": idx,
                    "ref_title": r.get("label", ""),
                    "ref_year": r.get("year", ""),
                    "ref_doi": r.get("doi", ""),
                    "citation_count": r.get("cited_in_corpus", "0"),
                    "cocitation_degree": r.get("degree", "0"),
                    "cocitation_weighted_degree": r.get("weighted_degree", "0"),
                    "betweenness": r.get("betweenness", "0"),
                    "cluster_name": cname,
                }
            )
        return jsonify(out)

    if nama == "nodes_kopling":
        raw = baca_csv(GRAF_DIR / "nodes_kopling.csv")
        k_map = cluster_names.get("kopling", {})
        out = []
        for idx, r in enumerate(raw, start=1):
            cid = str(r.get("cluster", ""))
            cname = k_map.get(cid, "").strip() or f"Klaster {cid}"
            out.append(
                {
                    "rank": idx,
                    "paper_title": r.get("label", ""),
                    "paper_year": r.get("year", ""),
                    "coupling_degree": r.get("degree", "0"),
                    "coupling_weighted_degree": r.get("weighted_degree", "0"),
                    "betweenness": r.get("betweenness", "0"),
                    "cluster_name": cname,
                }
            )
        return jsonify(out)

    if nama == "uji_ketahanan_ambang":
        return jsonify(baca_csv(GRAF_DIR / "uji_ketahanan_ambang.csv"))

    return jsonify([]), 404


@app.route("/api/cluster-names", methods=["POST"])
def api_cluster_names():
    payload = request.get_json(silent=True) or {}
    data = baca_nama_klaster()
    for k in ("kositasi", "sitasi", "kopling"):
        if isinstance(payload.get(k), dict):
            data[k] = {str(ck): str(cv) for ck, cv in payload[k].items()}
    simpan_nama_klaster(data)
    return jsonify({"status": "ok"})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
