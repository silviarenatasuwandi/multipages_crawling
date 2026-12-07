"""
analisis_graf.py — Tahap 4: Pembangunan 3 Graf Bibliometrik & Analisis NetworkX.

Membaca hasil_slr/referensi_long.csv dan membangun tiga graf:
1. Sitasi langsung (DiGraph: paper -> referensi)
2. Ko-sitasi (Graph: referensi <-> referensi, bobot = jumlah paper yang mengutip keduanya)
3. Kopling bibliografis (Graph: paper <-> paper, bobot = jumlah referensi yang sama)

Menghitung:
- Klaster dengan algoritma Louvain
- Degree, weighted degree, betweenness centrality
- Modularity dan density tiap graf
- Peringkat referensi dengan ko-sitasi tertinggi
- Uji ketahanan ambang (dikutip minimal k, ko-sitasi minimal w)

Semua hasil disimpan ke folder hasil_slr/graf/ untuk dipakai Dashboard (Tahap 5).
"""

from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import networkx as nx

ROOT_DIR = Path(__file__).resolve().parent
IN_CSV = ROOT_DIR / "hasil_slr" / "referensi_long.csv"
OUT_DIR = ROOT_DIR / "hasil_slr" / "graf"

# Ambang default untuk graf utama agar bersih dan informatif
MIN_SITASI_REF = 3
MIN_BOBOT_KOSITASI = 2
MIN_BOBOT_KOPLING = 2


def muat_pasangan_referensi(csv_path: Path) -> tuple[list[tuple[str, str]], dict[str, dict], dict[str, dict]]:
    """Baca referensi_long.csv, deduplikasi pasangan (paper_id, ref_id), dan simpan metadata."""
    if not csv_path.exists():
        raise FileNotFoundError(f"File tidak ditemukan: {csv_path}")

    pasangan_set: set[tuple[str, str]] = set()
    paper_meta: dict[str, dict] = {}
    ref_meta: dict[str, dict] = {}

    with csv_path.open("r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            pid = (row.get("paper_id") or "").strip()
            rid = (row.get("ref_id") or "").strip()
            if not pid or not rid:
                continue

            pasangan_set.add((pid, rid))
            if pid not in paper_meta:
                paper_meta[pid] = {
                    "label": (row.get("paper_title") or pid).strip(),
                    "year": (row.get("paper_year") or "").strip(),
                }
            if rid not in ref_meta:
                rtitle = (row.get("ref_title") or "").strip()
                rdoi = (row.get("ref_doi") or "").strip()
                ref_meta[rid] = {
                    "label": rtitle or rdoi or rid,
                    "doi": rdoi,
                    "year": (row.get("ref_year") or "").strip(),
                }

    return sorted(pasangan_set), paper_meta, ref_meta


def bangun_graf_sitasi(
    pasangan: list[tuple[str, str]],
    paper_meta: dict[str, dict],
    ref_meta: dict[str, dict],
    min_sitasi_ref: int = MIN_SITASI_REF,
) -> nx.DiGraph:
    """Graf berarah paper -> referensi (difilter ke referensi yang dikutip >= min_sitasi_ref)."""
    hitung_ref = Counter(r for _, r in pasangan)
    ref_lolos = {r for r, c in hitung_ref.items() if c >= min_sitasi_ref}

    G = nx.DiGraph()
    for pid, rid in pasangan:
        if rid not in ref_lolos:
            continue
        if pid not in G:
            pm = paper_meta.get(pid, {})
            G.add_node(
                f"P:{pid}",
                raw_id=pid,
                node_type="paper",
                label=pm.get("label", pid),
                year=pm.get("year", ""),
            )
        if f"R:{rid}" not in G:
            rm = ref_meta.get(rid, {})
            G.add_node(
                f"R:{rid}",
                raw_id=rid,
                node_type="referensi",
                label=rm.get("label", rid),
                year=rm.get("year", ""),
                doi=rm.get("doi", ""),
                cited_in_corpus=hitung_ref[rid],
            )
        G.add_edge(f"P:{pid}", f"R:{rid}", weight=1)

    return G


def bangun_graf_kositasi(
    pasangan: list[tuple[str, str]],
    ref_meta: dict[str, dict],
    min_sitasi_ref: int = MIN_SITASI_REF,
    min_bobot: int = MIN_BOBOT_KOSITASI,
) -> nx.Graph:
    """Graf tak berarah antar-referensi yang dikutip bersama oleh paper yang sama."""
    hitung_ref = Counter(r for _, r in pasangan)
    ref_lolos = {r for r, c in hitung_ref.items() if c >= min_sitasi_ref}

    paper_ke_refs: dict[str, list[str]] = defaultdict(list)
    for pid, rid in pasangan:
        if rid in ref_lolos:
            paper_ke_refs[pid].append(rid)

    bobot_pair: Counter[tuple[str, str]] = Counter()
    for refs in paper_ke_refs.values():
        if len(refs) < 2:
            continue
        for r1, r2 in combinations(sorted(set(refs)), 2):
            bobot_pair[(r1, r2)] += 1

    G = nx.Graph()
    for (r1, r2), w in bobot_pair.items():
        if w < min_bobot:
            continue
        for rid in (r1, r2):
            if rid not in G:
                rm = ref_meta.get(rid, {})
                G.add_node(
                    rid,
                    raw_id=rid,
                    node_type="referensi",
                    label=rm.get("label", rid),
                    year=rm.get("year", ""),
                    doi=rm.get("doi", ""),
                    cited_in_corpus=hitung_ref[rid],
                )
        G.add_edge(r1, r2, weight=w)

    return G


def bangun_graf_kopling(
    pasangan: list[tuple[str, str]],
    paper_meta: dict[str, dict],
    min_bobot: int = MIN_BOBOT_KOPLING,
) -> nx.Graph:
    """Graf tak berarah antar-paper yang mengutip referensi yang sama."""
    ref_ke_papers: dict[str, list[str]] = defaultdict(list)
    for pid, rid in pasangan:
        ref_ke_papers[rid].append(pid)

    bobot_pair: Counter[tuple[str, str]] = Counter()
    for papers in ref_ke_papers.values():
        if len(papers) < 2:
            continue
        for p1, p2 in combinations(sorted(set(papers)), 2):
            bobot_pair[(p1, p2)] += 1

    G = nx.Graph()
    for (p1, p2), w in bobot_pair.items():
        if w < min_bobot:
            continue
        for pid in (p1, p2):
            if pid not in G:
                pm = paper_meta.get(pid, {})
                G.add_node(
                    pid,
                    raw_id=pid,
                    node_type="paper",
                    label=pm.get("label", pid),
                    year=pm.get("year", ""),
                )
        G.add_edge(p1, p2, weight=w)

    return G


def analisis_graf(G: nx.Graph, nama: str) -> tuple[dict, list[dict], list[dict]]:
    """Hitung Louvain, modularity, density, degree, weighted degree, dan betweenness."""
    if G.number_of_nodes() == 0 or G.number_of_edges() == 0:
        ringkasan = {
            "nama": nama,
            "nodes": G.number_of_nodes(),
            "edges": G.number_of_edges(),
            "density": 0.0,
            "num_clusters": 0,
            "modularity": 0.0,
        }
        return ringkasan, [], []

    G_undir = G.to_undirected() if G.is_directed() else G
    komunitas = nx.community.louvain_communities(G_undir, weight="weight", seed=42)
    modularity = float(nx.community.modularity(G_undir, komunitas, weight="weight"))
    density = float(nx.density(G))

    node_cluster: dict = {}
    for idx, comm in enumerate(sorted(komunitas, key=len, reverse=True), start=1):
        for n in comm:
            node_cluster[n] = idx

    # Gunakan sampling jika graf sangat besar (>1200 node) agar cepat
    k_sample = 300 if G_undir.number_of_nodes() > 1200 else None
    betweenness = nx.betweenness_centrality(G_undir, k=k_sample, seed=42)

    nodes_rows: list[dict] = []
    for n, attrs in G.nodes(data=True):
        deg = int(G.degree(n))
        wdeg = float(G.degree(n, weight="weight"))
        nodes_rows.append(
            {
                "id": str(n),
                "label": attrs.get("label", str(n)),
                "node_type": attrs.get("node_type", ""),
                "year": attrs.get("year", ""),
                "doi": attrs.get("doi", ""),
                "cited_in_corpus": attrs.get("cited_in_corpus", 0),
                "cluster": node_cluster.get(n, 0),
                "degree": deg,
                "weighted_degree": int(wdeg) if wdeg.is_integer() else round(wdeg, 3),
                "betweenness": round(float(betweenness.get(n, 0.0)), 6),
            }
        )

    nodes_rows.sort(key=lambda r: (r["weighted_degree"], r["degree"]), reverse=True)

    edges_rows: list[dict] = []
    for u, v, attrs in G.edges(data=True):
        edges_rows.append(
            {
                "source": str(u),
                "target": str(v),
                "weight": attrs.get("weight", 1),
            }
        )

    ringkasan = {
        "nama": nama,
        "nodes": G.number_of_nodes(),
        "edges": G.number_of_edges(),
        "density": round(density, 6),
        "num_clusters": len(komunitas),
        "modularity": round(modularity, 4),
    }
    return ringkasan, nodes_rows, edges_rows


def uji_ketahanan_ambang(
    pasangan: list[tuple[str, str]],
    ref_meta: dict[str, dict],
) -> list[dict]:
    """Uji sensitivitas struktur graf ko-sitasi terhadap variasi ambang (k, w)."""
    kombinasi = [
        (2, 1),
        (2, 2),
        (3, 2),
        (3, 3),
        (5, 2),
        (5, 3),
        (8, 3),
        (10, 4),
    ]
    hasil: list[dict] = []
    for k, w in kombinasi:
        G = bangun_graf_kositasi(pasangan, ref_meta, min_sitasi_ref=k, min_bobot=w)
        ringkasan, nodes_rows, _ = analisis_graf(G, f"k={k}, w={w}")
        top_ref = nodes_rows[0]["label"][:80] if nodes_rows else "-"
        hasil.append(
            {
                "min_dikutip_k": k,
                "min_kositasi_w": w,
                "nodes": ringkasan["nodes"],
                "edges": ringkasan["edges"],
                "density": ringkasan["density"],
                "num_clusters": ringkasan["num_clusters"],
                "modularity": ringkasan["modularity"],
                "top_referensi": top_ref,
            }
        )
    return hasil


def simpan_csv(path: Path, rows: list[dict], fieldnames: list[str] | None = None) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not rows and not fieldnames:
        return
    cols = fieldnames or list(rows[0].keys())
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=cols)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pasangan, paper_meta, ref_meta = muat_pasangan_referensi(IN_CSV)
    print(f"Memuat {len(pasangan)} pasangan sitasi unik ({len(paper_meta)} paper, {len(ref_meta)} referensi).")

    # 1. Sitasi langsung
    G_sitasi = bangun_graf_sitasi(pasangan, paper_meta, ref_meta, MIN_SITASI_REF)
    ring_sitasi, nodes_sitasi, edges_sitasi = analisis_graf(G_sitasi, "Sitasi Langsung")

    # 2. Ko-sitasi
    G_kositasi = bangun_graf_kositasi(pasangan, ref_meta, MIN_SITASI_REF, MIN_BOBOT_KOSITASI)
    ring_kositasi, nodes_kositasi, edges_kositasi = analisis_graf(G_kositasi, "Ko-sitasi")

    # 3. Kopling bibliografis
    G_kopling = bangun_graf_kopling(pasangan, paper_meta, MIN_BOBOT_KOPLING)
    ring_kopling, nodes_kopling, edges_kopling = analisis_graf(G_kopling, "Kopling Bibliografis")

    # 4. Peringkat referensi ko-sitasi tertinggi
    top_kositasi = nodes_kositasi[:50]

    # 5. Uji ketahanan ambang (k, w)
    ketahanan = uji_ketahanan_ambang(pasangan, ref_meta)

    # Simpan semua hasil
    simpan_csv(OUT_DIR / "nodes_sitasi.csv", nodes_sitasi)
    simpan_csv(OUT_DIR / "edges_sitasi.csv", edges_sitasi)
    simpan_csv(OUT_DIR / "nodes_kositasi.csv", nodes_kositasi)
    simpan_csv(OUT_DIR / "edges_kositasi.csv", edges_kositasi)
    simpan_csv(OUT_DIR / "nodes_kopling.csv", nodes_kopling)
    simpan_csv(OUT_DIR / "edges_kopling.csv", edges_kopling)
    simpan_csv(OUT_DIR / "top_kositasi.csv", top_kositasi)
    simpan_csv(OUT_DIR / "uji_ketahanan_ambang.csv", ketahanan)

    ringkasan_semua = {
        "total_pasangan_sitasi": len(pasangan),
        "total_paper": len(paper_meta),
        "total_referensi_unik": len(ref_meta),
        "ambang_default": {
            "min_sitasi_ref_k": MIN_SITASI_REF,
            "min_kositasi_w": MIN_BOBOT_KOSITASI,
            "min_kopling_w": MIN_BOBOT_KOPLING,
        },
        "graf": {
            "sitasi": ring_sitasi,
            "kositasi": ring_kositasi,
            "kopling": ring_kopling,
        },
    }
    (OUT_DIR / "ringkasan_graf.json").write_text(
        json.dumps(ringkasan_semua, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    print("\n=== RINGKASAN 3 GRAF BIBLIOMETRIK ===")
    for g in (ring_sitasi, ring_kositasi, ring_kopling):
        print(
            f"- {g['nama']:20s}: {g['nodes']} node, {g['edges']} edge, "
            f"density={g['density']}, klaster={g['num_clusters']}, modularity={g['modularity']}"
        )

    print("\n=== TOP 5 REFERENSI KO-SITASI TERTINGGI ===")
    for i, r in enumerate(top_kositasi[:5], start=1):
        print(
            f"{i}. [{r['year'] or '-'}] {r['label'][:75]} "
            f"(w_deg={r['weighted_degree']}, cited={r['cited_in_corpus']}, klaster={r['cluster']})"
        )

    print("\n=== UJI KETAHANAN AMBANG (KO-SITASI) ===")
    for row in ketahanan:
        print(
            f"  k>={row['min_dikutip_k']:2d}, w>={row['min_kositasi_w']} -> "
            f"nodes={row['nodes']:4d}, edges={row['edges']:5d}, "
            f"klaster={row['num_clusters']:2d}, mod={row['modularity']}"
        )

    print(f"\nSemua output graf disimpan ke: {OUT_DIR}")


if __name__ == "__main__":
    main()
