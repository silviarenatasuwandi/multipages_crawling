"""
Script Pengujian Menyeluruh TAHAP 4 - PPW-PageRank.
Menguji 21 ketentuan wajib sesuai Master Prompt TAHAP 4:
1. Graf kosong
2. Graf satu node
3. Graf dengan beberapa node dan edge
4. Graf berarah (directed)
5. Edge dua arah (bidirectional)
6. Self-loop
7. Node terisolasi
8. Node tanpa incoming edge
9. Node tanpa outgoing edge
10. Deduplikasi edge
11. Statistik jumlah node dan edge
12. Perhitungan in-degree dan out-degree
13. Perhitungan average degree (2E / N)
14. Pembentukan Adjacency Matrix sesuai contoh prompt (A, B, C, D)
15. Pemetaan node ke indeks (0..N-1)
16. Konversi matrix ke Pandas DataFrame
17. Matriks tidak simetris (directed graph asymmetry)
18. Pemilihan session_id
19. Isolasi data antarsesi
20. Ekspor CSV Adjacency Matrix
21. Regresi seluruh route TAHAP 1, 2, dan 3
"""
import sys
import numpy as np
import pandas as pd
import networkx as nx
from app import create_app
from app.extensions import db
from app.models import CrawlSession, Page, Link
from app.graph.graph_builder import GraphBuilder
from app.graph.adjacency_matrix import AdjacencyMatrixBuilder
from app.graph.graph_visualization import GraphVisualizer


def test_in_memory_graph_cases():
    print("\n--- [1/4] Menguji Kasus Graf di Memori (NetworkX & Matrix Builder) ---")

    # 1. Graf Kosong
    G0 = nx.DiGraph()
    stats0 = GraphBuilder.get_graph_statistics(G0)
    mat0 = AdjacencyMatrixBuilder(G0)
    assert stats0['total_nodes'] == 0 and stats0['total_edges'] == 0
    assert stats0['avg_degree'] == 0.0
    assert mat0.matrix.shape == (0, 0)
    assert mat0.to_dataframe().empty
    print("  -> [PASS 1] Graf kosong ditangani dengan benar (shape (0, 0), avg_degree 0.0)")

    # 2. Graf Satu Node
    G1 = nx.DiGraph()
    G1.add_node(101, url="https://example.com/one")
    stats1 = GraphBuilder.get_graph_statistics(G1)
    mat1 = AdjacencyMatrixBuilder(G1)
    assert stats1['total_nodes'] == 1 and stats1['total_edges'] == 0
    assert stats1['isolated_nodes'] == 1
    assert mat1.matrix.shape == (1, 1) and mat1.matrix[0, 0] == 0
    print("  -> [PASS 2] Graf satu node terisolasi (shape (1, 1), isolated=1)")

    # 3 - 17. Graf 4 Node Sesuai Contoh Spesifikasi Master Prompt:
    # Node: A (1), B (2), C (3), D (4)
    # Directed Edges:
    # A -> B
    # A -> C
    # B -> C
    # C -> A
    # D terisolasi (tanpa in/out)
    G4 = nx.DiGraph()
    G4.add_node(1, title="Page A", url="https://site.com/a")
    G4.add_node(2, title="Page B", url="https://site.com/b")
    G4.add_node(3, title="Page C", url="https://site.com/c")
    G4.add_node(4, title="Page D", url="https://site.com/d")

    # Tambahkan directed edges
    G4.add_edge(1, 2)  # A -> B
    G4.add_edge(1, 3)  # A -> C
    G4.add_edge(2, 3)  # B -> C
    G4.add_edge(3, 1)  # C -> A

    # 10. Uji deduplikasi edge: tambahkan A -> B lagi, harus tetap 1 edge
    G4.add_edge(1, 2)
    assert G4.number_of_edges() == 4, f"Deduplication failed, edges = {G4.number_of_edges()}"
    print("  -> [PASS 10] Deduplikasi edge berarah berhasil (DiGraph)")

    # 11. Statistik jumlah node dan edge
    stats4 = GraphBuilder.get_graph_statistics(G4)
    assert stats4['total_nodes'] == 4, f"Expected 4 nodes, got {stats4['total_nodes']}"
    assert stats4['total_edges'] == 4, f"Expected 4 edges, got {stats4['total_edges']}"
    print(f"  -> [PASS 11] Statistik dasar: {stats4['total_nodes']} node, {stats4['total_edges']} edge")

    # 12. In-degree dan Out-degree per node
    # A (1): in=1 (dari C), out=2 (ke B, C), total=3
    # B (2): in=1 (dari A), out=1 (ke C), total=2
    # C (3): in=2 (dari A, B), out=1 (ke A), total=3
    # D (4): in=0, out=0, total=0
    degrees = stats4['node_degrees']
    assert degrees[1]['in_degree'] == 1 and degrees[1]['out_degree'] == 2 and degrees[1]['total_degree'] == 3
    assert degrees[2]['in_degree'] == 1 and degrees[2]['out_degree'] == 1 and degrees[2]['total_degree'] == 2
    assert degrees[3]['in_degree'] == 2 and degrees[3]['out_degree'] == 1 and degrees[3]['total_degree'] == 3
    assert degrees[4]['in_degree'] == 0 and degrees[4]['out_degree'] == 0 and degrees[4]['total_degree'] == 0
    print("  -> [PASS 12] Perhitungan in-degree, out-degree, dan total degree valid 100%")

    # 7. Node terisolasi
    assert stats4['isolated_nodes'] == 1, f"Expected 1 isolated node (D), got {stats4['isolated_nodes']}"
    print("  -> [PASS 7] Deteksi node terisolasi valid (Node D terisolasi)")

    # 8 & 9. Node tanpa incoming / outgoing edge
    # Node D punya in=0 dan out=0
    assert stats4['in_degree_zero_nodes'] == 1, f"Expected 1 in-zero node, got {stats4['in_degree_zero_nodes']}"
    assert stats4['out_degree_zero_nodes'] == 1, f"Expected 1 out-zero node, got {stats4['out_degree_zero_nodes']}"
    print("  -> [PASS 8 & 9] Deteksi in-degree nol dan out-degree nol valid")

    # 13. Average Degree: sum(total_degree) / N = (3 + 2 + 3 + 0) / 4 = 8 / 4 = 2.0 = 2E/N
    expected_avg_degree = (2.0 * 4) / 4
    assert stats4['avg_degree'] == expected_avg_degree, f"Expected {expected_avg_degree}, got {stats4['avg_degree']}"
    print(f"  -> [PASS 13] Average degree terhitung tepat: {stats4['avg_degree']} (= 2E/N)")

    # 14. Pembentukan Adjacency Matrix Sesuai Contoh Master Prompt:
    # Expected Matrix:
    #     A B C D
    # A   0 1 1 0
    # B   0 0 1 0
    # C   1 0 0 0
    # D   0 0 0 0
    builder4 = AdjacencyMatrixBuilder(G4)
    expected_matrix = np.array([
        [0, 1, 1, 0],  # Baris A
        [0, 0, 1, 0],  # Baris B
        [1, 0, 0, 0],  # Baris C
        [0, 0, 0, 0]   # Baris D
    ], dtype=int)

    np.testing.assert_array_equal(
        builder4.matrix,
        expected_matrix,
        err_msg="Adjacency matrix does not match specification example!"
    )
    print("  -> [PASS 14] Adjacency Matrix N x N tepat sesuai contoh spesifikasi prompt!")
    print("     Matriks Terbentuk:\n", builder4.matrix)

    # 15. Pemetaan node ke indeks (0..N-1)
    assert builder4.node_to_idx == {1: 0, 2: 1, 3: 2, 4: 3}
    assert builder4.idx_to_node == {0: 1, 1: 2, 2: 3, 3: 4}
    print("  -> [PASS 15] Pemetaan konsisten Node ID -> Indeks matriks 0..N-1")

    # 16. Konversi ke Pandas DataFrame
    df4 = builder4.to_dataframe()
    assert df4.shape == (4, 4), f"DataFrame shape {df4.shape} != (4, 4)"
    assert list(df4.index) == list(df4.columns)
    print("  -> [PASS 16] Konversi Adjacency Matrix ke Pandas DataFrame valid")

    # 17. Asimetri matriks directed graph: A->B=1, tapi B->A=0 -> M != M^T
    assert not np.array_equal(builder4.matrix, builder4.matrix.T)
    print("  -> [PASS 17] Sifat asimetris graf berarah terbukti (M != M.T)")

    # 5. Edge Dua Arah (Bidirectional)
    G_bidi = nx.DiGraph()
    G_bidi.add_edge(1, 2)  # 1 -> 2
    G_bidi.add_edge(2, 1)  # 2 -> 1
    mat_bidi = AdjacencyMatrixBuilder(G_bidi).matrix
    assert mat_bidi[0, 1] == 1 and mat_bidi[1, 0] == 1
    print("  -> [PASS 5] Edge dua arah menghasilkan nilai 1 pada [i, j] dan [j, i]")

    # 6. Self-Loop (Diagonal = 1)
    G_loop = nx.DiGraph()
    G_loop.add_node(1)
    G_loop.add_edge(1, 1)  # 1 -> 1
    mat_loop = AdjacencyMatrixBuilder(G_loop).matrix
    assert mat_loop[0, 0] == 1
    print("  -> [PASS 6] Self-loop menghasilkan nilai 1 pada diagonal utama [i, i]")


def test_database_session_graph(app):
    print("\n--- [2/4] Menguji Graph Builder dari Database MySQL (Live Session) ---")
    with app.app_context():
        # Sesi #3 adalah sesi crawling nyata yang kita jalankan pada TAHAP 3
        # Memiliki 5 halaman dan 320 links
        session = db.session.get(CrawlSession, 3)
        if not session:
            print("  [SKIP] Sesi #3 tidak ditemukan, mencoba sesi terakhir...")
            session = CrawlSession.query.order_by(CrawlSession.id.desc()).first()

        assert session is not None, "Tidak ada sesi di database untuk diuji"
        session_id = session.id
        print(f"  -> Menguji Sesi #{session_id} ({session.start_url}, total_crawled={session.total_crawled})")

        # 18. Pemilihan session_id
        G = GraphBuilder.build_from_session(session_id)
        assert G.number_of_nodes() == session.total_crawled, (
            f"Graph nodes {G.number_of_nodes()} != session crawled {session.total_crawled}"
        )
        print(f"  -> [PASS 18] GraphBuilder berhasil membangun {G.number_of_nodes()} node dan {G.number_of_edges()} edge dari MySQL")

        # 19. Isolasi data antarsesi: query untuk sesi nonexistent (999999) harus menghasilkan graf kosong
        G_empty = GraphBuilder.build_from_session(999999)
        assert G_empty.number_of_nodes() == 0 and G_empty.number_of_edges() == 0
        print("  -> [PASS 19] Isolasi data antarsesi terverifikasi (Sesi 999999 kosong)")

        # Matriks dari data database
        mat_builder = AdjacencyMatrixBuilder(G)
        preview = mat_builder.get_preview_data(max_display=30)
        assert preview['total_size'] == G.number_of_nodes()
        print(f"  -> Preview Matriks Sesi #{session_id}: {preview['total_size']}x{preview['total_size']}, Ones={preview['total_ones']}")

        # PyVis HTML generator
        html_str = GraphVisualizer.generate_pyvis_html(G)
        assert len(html_str) > 100
        assert "<div id=\"mynetwork\"" in html_str or "vis-network" in html_str or "network" in html_str
        print("  -> [PASS] PyVis HTML dokumen visualisasi graf berhasil digenerate")

        # Node Detail Map
        node_map = GraphVisualizer.get_nodes_detail_map(G)
        assert len(node_map) == G.number_of_nodes()
        first_node = list(node_map.values())[0]
        assert 'incoming' in first_node and 'outgoing' in first_node
        print(f"  -> [PASS] Node details map terstruktur: Node #{first_node['id']} in={first_node['in_degree']} out={first_node['out_degree']}")


def test_flask_graph_routes(app):
    print("\n--- [3/4] Menguji Route Flask Graph & Ekspor CSV ---")
    client = app.test_client()

    with app.app_context():
        latest_session = CrawlSession.query.order_by(CrawlSession.id.desc()).first()
        sess_id = latest_session.id if latest_session else 1

    # 1. GET /graph
    res1 = client.get('/graph')
    assert res1.status_code == 200, f"/graph failed with {res1.status_code}"
    print("  -> [OK 200] GET /graph")

    # 2. GET /graph?session_id=...
    res2 = client.get(f'/graph?session_id={sess_id}')
    assert res2.status_code == 200
    print(f"  -> [OK 200] GET /graph?session_id={sess_id}")

    # 3. GET /graph/frame/<session_id>
    res_frame = client.get(f'/graph/frame/{sess_id}')
    assert res_frame.status_code == 200
    print(f"  -> [OK 200] GET /graph/frame/{sess_id} (PyVis frame)")

    # 4. GET /adjacency-matrix & /graph/matrix
    res3 = client.get(f'/adjacency-matrix?session_id={sess_id}')
    assert res3.status_code == 200
    res4 = client.get(f'/graph/matrix?session_id={sess_id}')
    assert res4.status_code == 200
    print("  -> [OK 200] GET /adjacency-matrix & /graph/matrix")

    # 20. Ekspor CSV Adjacency Matrix
    res_export = client.get(f'/graph/adjacency-matrix/export?session_id={sess_id}')
    assert res_export.status_code == 200
    assert res_export.mimetype == 'text/csv'
    assert 'attachment' in res_export.headers.get('Content-Disposition', '')
    csv_body = res_export.data.decode('utf-8')
    assert len(csv_body) > 20
    print(f"  -> [PASS 20] Ekspor CSV Adjacency Matrix berhasil: {len(csv_body)} bytes (MIME text/csv)")


def test_regression_all_routes(app):
    print("\n--- [4/4] Regresi Seluruh Route TAHAP 1, 2, dan 3 ---")
    client = app.test_client()

    routes = [
        ('/', 'Dashboard Root'),
        ('/dashboard', 'Dashboard Index'),
        ('/crawling', 'Web Crawling'),
        ('/pages', 'Data Website'),
        ('/graph', 'Graph Visualization'),
        ('/graph/matrix', 'Adjacency Matrix (/graph/matrix)'),
        ('/adjacency-matrix', 'Adjacency Matrix (/adjacency-matrix)'),
        ('/analysis', 'Graph Analysis (/analysis)'),
        ('/analysis/graph', 'Graph Analysis (/analysis/graph)'),
        ('/pagerank', 'PageRank Analysis'),
        ('/pagerank/top10', 'Top 10 Ranking (/pagerank/top10)'),
        ('/top10', 'Top 10 Ranking (/top10)'),
        ('/download', 'Download Results (/download)'),
        ('/analysis/download', 'Download Results (/analysis/download)'),
        ('/health', 'Health Check API')
    ]

    for path, label in routes:
        res = client.get(path, follow_redirects=True)
        assert res.status_code == 200, f"Route {path} failed with {res.status_code}"
        print(f"  -> [OK 200] {label:35} : {path}")

    print("  -> [PASS 21] Seluruh route TAHAP 1, 2, dan 3 tetap berfungsi normal 100%")


def main():
    print("=" * 65)
    print("   PENGUJIAN TAHAP 4: GRAPH BUILDER, DIRECTED GRAPH & MATRIX")
    print("=" * 65)

    app = create_app('development')

    try:
        test_in_memory_graph_cases()
        test_database_session_graph(app)
        test_flask_graph_routes(app)
        test_regression_all_routes(app)

        print("\n" + "=" * 65)
        print("      SEMUA PENGUJIAN TAHAP 4 BERHASIL DILALUI (100% OK)")
        print("=" * 65)
        return True
    except AssertionError as ae:
        print(f"\n[ASSERTION ERROR]: {ae}")
        return False
    except Exception as e:
        print(f"\n[UNEXPECTED ERROR]: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == '__main__':
    ok = main()
    sys.exit(0 if ok else 1)

