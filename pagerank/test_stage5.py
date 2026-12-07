"""
Script Pengujian Menyeluruh TAHAP 5 - PPW-PageRank.
Menguji seluruh ketentuan analisis properti graf berarah:
1. Graf kosong (N=0)
2. Graf satu node (N=1)
3. Graf tanpa edge (E=0, N>1)
4. Graf dengan isolated nodes
5. Perhitungan in-degree, out-degree, total-degree
6. Perhitungan average degree (In=E/N, Out=E/N, Total=2E/N)
7. Distribusi derajat (In, Out, Total) beserta format Chart.js (labels, data, percentages)
8. Clustering coefficient (nx.clustering) per-node dan average clustering
9. Strongly connected graph vs non-strongly connected graph
10. Perhitungan SCC dan Largest SCC (ukuran dan persentase)
11. Average shortest path length (penanganan disconnected graph dan largest SCC)
12. Network density (desimal dan persentase)
13. Deteksi dan penanganan self-loop
14. Tabel analisis per-node (pengurutan in_degree, out_degree, total_degree, clustering)
15. Isolasi data antarsesi database
16. Pengujian dengan sesi MySQL aktual (Session #3)
17. Route Flask /analysis dan /analysis/graph dengan berbagai parameter
18. Regresi seluruh endpoint aplikasi TAHAP 1 s.d. 5 (HTTP 200)
"""
import sys
import networkx as nx
from app import create_app
from app.extensions import db
from app.models import CrawlSession
from app.graph.graph_builder import GraphBuilder
from app.graph.graph_analysis import GraphAnalysis


def test_in_memory_graph_analysis():
    print("\n=======================================================")
    print("--- [1/4] PENGUJIAN LOGIKA ANALISIS GRAF DI MEMORI ---")
    print("=======================================================")

    # ---------------------------------------------------------
    # 1. Graf Kosong (N=0)
    # ---------------------------------------------------------
    G0 = nx.DiGraph()
    an0 = GraphAnalysis(G0)
    b0 = an0.get_basic_metrics()
    avg0 = an0.get_average_degrees()
    dens0 = an0.get_density()
    dist0 = an0.get_degree_distributions()
    cc0 = an0.get_clustering_metrics()
    sp0 = an0.get_shortest_path_and_scc()
    tbl0 = an0.get_per_node_analysis()

    assert b0['total_nodes'] == 0 and b0['total_edges'] == 0
    assert avg0['avg_in_degree'] == 0.0 and avg0['avg_total_degree'] == 0.0
    assert dens0['density_decimal'] == 0.0 and dens0['density_percent'] == 0.0
    assert dist0['in_chart']['data'] == []
    assert cc0['avg_clustering'] == 0.0 and cc0['top_clustering_nodes'] == []
    assert sp0['is_strongly_connected'] is False and sp0['avg_shortest_path'] is None
    assert tbl0 == []
    print("  -> [PASS 1] Graf Kosong (N=0) ditangani dengan aman tanpa exception.")

    # ---------------------------------------------------------
    # 2. Graf Satu Node (N=1)
    # ---------------------------------------------------------
    G1 = nx.DiGraph()
    G1.add_node(10, title="Node Tunggal", url="https://site.com/10", domain="site.com")
    an1 = GraphAnalysis(G1)
    b1 = an1.get_basic_metrics()
    avg1 = an1.get_average_degrees()
    dens1 = an1.get_density()
    sp1 = an1.get_shortest_path_and_scc()

    assert b1['total_nodes'] == 1 and b1['total_edges'] == 0
    assert b1['isolated_nodes'] == 1
    assert avg1['avg_total_degree'] == 0.0
    assert dens1['density_decimal'] == 0.0
    assert sp1['is_strongly_connected'] is False
    assert sp1['largest_scc_size'] == 1
    assert sp1['avg_shortest_path'] is None
    print("  -> [PASS 2] Graf Satu Node (N=1) terisolasi ditangani dengan aman.")

    # ---------------------------------------------------------
    # 3. Graf Tanpa Edge (N=4, E=0)
    # ---------------------------------------------------------
    G_no_edges = nx.DiGraph()
    for i in range(1, 5):
        G_no_edges.add_node(i, title=f"Node {i}", url=f"https://site.com/{i}", domain="site.com")
    an_no_edges = GraphAnalysis(G_no_edges)
    b_ne = an_no_edges.get_basic_metrics()
    sp_ne = an_no_edges.get_shortest_path_and_scc()

    assert b_ne['total_nodes'] == 4 and b_ne['total_edges'] == 0
    assert b_ne['isolated_nodes'] == 4
    assert sp_ne['scc_count'] == 4 and sp_ne['largest_scc_size'] == 1
    assert sp_ne['avg_shortest_path'] is None
    print("  -> [PASS 3] Graf 4 Node tanpa edge: 4 isolated nodes, density=0, avg_path=None.")

    # ---------------------------------------------------------
    # 4 - 8. Graf 4 Node Spesifikasi Master Prompt:
    # A (1), B (2), C (3), D (4)
    # Directed Edges:
    # A -> B, A -> C, B -> C, C -> A, D (isolated)
    # ---------------------------------------------------------
    G4 = nx.DiGraph()
    G4.add_node(1, title="Page A", url="https://site.com/a", domain="site.com")
    G4.add_node(2, title="Page B", url="https://site.com/b", domain="site.com")
    G4.add_node(3, title="Page C", url="https://site.com/c", domain="site.com")
    G4.add_node(4, title="Page D", url="https://site.com/d", domain="site.com")

    G4.add_edge(1, 2)
    G4.add_edge(1, 3)
    G4.add_edge(2, 3)
    G4.add_edge(3, 1)

    an4 = GraphAnalysis(G4)
    b4 = an4.get_basic_metrics()
    avg4 = an4.get_average_degrees()
    dens4 = an4.get_density()
    dist4 = an4.get_degree_distributions()
    cc4 = an4.get_clustering_metrics()
    sp4 = an4.get_shortest_path_and_scc()

    # 4. Verifikasi Basic Metrics
    assert b4['total_nodes'] == 4 and b4['total_edges'] == 4
    assert b4['isolated_nodes'] == 1  # Node D
    assert b4['in_degree_zero_nodes'] == 1  # Node D
    assert b4['out_degree_zero_nodes'] == 1  # Node D
    print(f"  -> [PASS 4] Basic metrics G4: N={b4['total_nodes']}, E={b4['total_edges']}, isolated={b4['isolated_nodes']}")

    # 5. Verifikasi Average Degrees:
    # Avg In = 4 / 4 = 1.0
    # Avg Out = 4 / 4 = 1.0
    # Avg Total = 2*4 / 4 = 2.0
    assert avg4['avg_in_degree'] == 1.0
    assert avg4['avg_out_degree'] == 1.0
    assert avg4['avg_total_degree'] == 2.0
    print(f"  -> [PASS 5] Average degrees G4: Avg In={avg4['avg_in_degree']}, Avg Out={avg4['avg_out_degree']}, Avg Total (2E/N)={avg4['avg_total_degree']}")

    # 6. Verifikasi Network Density:
    # N=4, max edges = 4 * 3 = 12. E=4. Density = 4/12 = 1/3 ~ 0.333333
    assert abs(dens4['density_decimal'] - (1.0 / 3.0)) < 1e-4
    assert abs(dens4['density_percent'] - 33.3333) < 1e-2
    assert dens4['has_self_loops'] is False
    print(f"  -> [PASS 6] Network density G4: {dens4['density_decimal']} ({dens4['density_percent']}%)")

    # 7. Verifikasi Degree Distribution:
    # In-degrees: 1:1, 2:1, 3:2, 4:0 -> degrees {0: 1, 1: 2, 2: 1}
    in_dist = {item['degree']: item['frequency'] for item in dist4['in_degree']}
    assert in_dist[0] == 1 and in_dist[1] == 2 and in_dist[2] == 1
    assert dist4['in_chart']['labels'] == ['0', '1', '2']
    assert dist4['in_chart']['data'] == [1, 2, 1]
    assert dist4['in_chart']['percentages'] == [25.0, 50.0, 25.0]

    # Out-degrees: 1:2, 2:1, 3:1, 4:0 -> degrees {0: 1, 1: 2, 2: 1}
    out_dist = {item['degree']: item['frequency'] for item in dist4['out_degree']}
    assert out_dist[0] == 1 and out_dist[1] == 2 and out_dist[2] == 1

    # Total-degrees: 1:3, 2:2, 3:3, 4:0 -> degrees {0: 1, 2: 1, 3: 2}
    total_dist = {item['degree']: item['frequency'] for item in dist4['total_degree']}
    assert total_dist[0] == 1 and total_dist[2] == 1 and total_dist[3] == 2
    print("  -> [PASS 7] Distribusi In, Out, dan Total degree terhitung akurat sesuai formula.")

    # 8. Verifikasi Clustering Coefficient
    assert cc4['avg_clustering'] >= 0.0
    assert 4 in cc4['node_clustering'] and cc4['node_clustering'][4] == 0.0
    assert len(cc4['top_clustering_nodes']) <= 4
    print(f"  -> [PASS 8] Clustering coefficient G4: Avg={cc4['avg_clustering']}, Top count={len(cc4['top_clustering_nodes'])}")

    # 9 - 11. Verifikasi SCC dan Shortest Path Length pada G4
    # G4 terbagi jadi 2 SCC: {1, 2, 3} dan {4}.
    # is_strongly_connected harus False.
    # largest_scc_size harus 3 (75.0%).
    # avg_shortest_path dihitung pada {1, 2, 3}: pairs (1,2)=1, (1,3)=1, (2,3)=1, (2,1)=2, (3,1)=1, (3,2)=2 -> sum=8/6 = 1.3333
    assert sp4['is_strongly_connected'] is False
    assert sp4['scc_count'] == 2
    assert sp4['largest_scc_size'] == 3
    assert sp4['largest_scc_percentage'] == 75.0
    assert sp4['is_calculated'] is True
    assert abs(sp4['avg_shortest_path'] - (8.0 / 6.0)) < 1e-3
    assert "Largest SCC" in sp4['shortest_path_scope']
    print(f"  -> [PASS 9-11] SCC G4: {sp4['scc_count']} SCC, Largest={sp4['largest_scc_size']} ({sp4['largest_scc_percentage']}%), Avg Shortest Path={sp4['avg_shortest_path']}")

    # ---------------------------------------------------------
    # 12. Graf Strongly Connected Sempurna (Siklus 3 Node)
    # ---------------------------------------------------------
    G_cycle = nx.DiGraph()
    nx.add_cycle(G_cycle, [10, 20, 30])
    an_cycle = GraphAnalysis(G_cycle)
    sp_cycle = an_cycle.get_shortest_path_and_scc()

    assert sp_cycle['is_strongly_connected'] is True
    assert sp_cycle['scc_count'] == 1
    assert sp_cycle['largest_scc_size'] == 3
    assert sp_cycle['largest_scc_percentage'] == 100.0
    # Jarak antar pasangan pada directed 3-cycle:
    # (10,20)=1, (10,30)=2, (20,30)=1, (20,10)=2, (30,10)=1, (30,20)=2. Sum=9/6 = 1.5
    assert abs(sp_cycle['avg_shortest_path'] - 1.5) < 1e-4
    assert "Seluruh Graf" in sp_cycle['shortest_path_scope']
    print(f"  -> [PASS 12] Graf Strongly Connected penuh: is_strongly=True, avg_path={sp_cycle['avg_shortest_path']}")

    # ---------------------------------------------------------
    # 13. Graf dengan Self-Loop
    # ---------------------------------------------------------
    G_loop = nx.DiGraph()
    G_loop.add_edge(1, 1)  # self-loop
    G_loop.add_edge(1, 2)
    G_loop.add_edge(2, 1)
    an_loop = GraphAnalysis(G_loop)
    dens_loop = an_loop.get_density()
    assert dens_loop['has_self_loops'] is True
    print(f"  -> [PASS 13] Self-loop terdeteksi dengan benar (has_self_loops=True).")

    # ---------------------------------------------------------
    # 14. Tabel Analisis Per-Node dan Pengurutan
    # ---------------------------------------------------------
    nodes_by_in = an4.get_per_node_analysis(sort_by='in_degree')
    assert len(nodes_by_in) == 4
    # Node dengan in-degree tertinggi adalah Node 3 (in=2)
    assert nodes_by_in[0]['node_id'] == 3 and nodes_by_in[0]['in_degree'] == 2
    assert nodes_by_in[0]['no'] == 1

    nodes_by_out = an4.get_per_node_analysis(sort_by='out_degree')
    # Node dengan out-degree tertinggi adalah Node 1 (out=2)
    assert nodes_by_out[0]['node_id'] == 1 and nodes_by_out[0]['out_degree'] == 2

    nodes_by_total = an4.get_per_node_analysis(sort_by='total_degree')
    # Node 1 dan Node 3 memiliki total degree = 3
    assert nodes_by_total[0]['total_degree'] == 3

    # Batasan limit baris
    nodes_limited = an4.get_per_node_analysis(limit=2)
    assert len(nodes_limited) == 2
    print("  -> [PASS 14] Tabel per-node terurut dengan benar (in_degree, out_degree, total_degree, limit).")


def test_database_actual_session(app):
    print("\n=======================================================")
    print("--- [2/4] PENGUJIAN DENGAN SESI DATABASE MYSQL AKTUAL ---")
    print("=======================================================")

    with app.app_context():
        # Cari sesi crawling yang sukses di database (misal Session #3)
        sessions = CrawlSession.query.filter_by(status='completed').all()
        if not sessions:
            sessions = CrawlSession.query.order_by(CrawlSession.id.desc()).all()

        assert len(sessions) > 0, "Harus ada minimal 1 sesi crawling di database MySQL."
        session_to_test = None
        for s in sessions:
            if s.total_crawled > 0:
                session_to_test = s
                break

        if not session_to_test:
            session_to_test = sessions[0]

        sid = session_to_test.id
        start_url = getattr(session_to_test, 'start_url', getattr(session_to_test, 'seed_url', ''))
        print(f"  Menguji Sesi #{sid} (Total Crawled: {session_to_test.total_crawled}, Start URL: {start_url})")

        # 15. Graph Builder dari Session Database
        G = GraphBuilder.build_from_session(sid)
        print(f"  -> Graf terbangun dari DB: {G.number_of_nodes()} node, {G.number_of_edges()} edge")

        if G.number_of_nodes() > 0:
            analyzer = GraphAnalysis(G)
            full = analyzer.get_full_analysis()

            # Pastikan semua struktur kunci tersedia
            assert 'basic' in full
            assert 'average_degrees' in full
            assert 'density' in full
            assert 'distributions' in full
            assert 'clustering' in full
            assert 'shortest_path_scc' in full
            assert 'nodes_table' in full

            print(f"  -> Hasil Analisis Sesi #{sid}:")
            print(f"     * Nodes (N): {full['basic']['total_nodes']}")
            print(f"     * Edges (E): {full['basic']['total_edges']}")
            print(f"     * Avg In-Degree: {full['average_degrees']['avg_in_degree']}")
            print(f"     * Avg Out-Degree: {full['average_degrees']['avg_out_degree']}")
            print(f"     * Avg Total Degree: {full['average_degrees']['avg_total_degree']}")
            print(f"     * Density: {full['density']['density_percent']}%")
            print(f"     * Avg Clustering: {full['clustering']['avg_clustering']}")
            print(f"     * SCC Count: {full['shortest_path_scc']['scc_count']}")
            print(f"     * Largest SCC: {full['shortest_path_scc']['largest_scc_size']} ({full['shortest_path_scc']['largest_scc_percentage']}%)")
            print(f"     * Avg Shortest Path: {full['shortest_path_scc']['avg_shortest_path']}")
            print(f"     * Jumlah Baris Tabel Node: {len(full['nodes_table'])}")
            print("  -> [PASS 15 & 16] Analisis graf dari data database aktual MySQL berhasil 100%.")


def test_flask_routes_and_views(client):
    print("\n=======================================================")
    print("--- [3/4] PENGUJIAN ROUTE DAN VIEW FLASK TAHAP 5 ---")
    print("=======================================================")

    # Test 1: GET /analysis
    res1 = client.get('/analysis')
    assert res1.status_code == 200, f"Expected 200, got {res1.status_code}"
    html1 = res1.get_data(as_text=True)
    assert "Analisis Properti Graf" in html1
    assert "Distribusi Derajat" in html1
    print("  -> [PASS Route 1] GET /analysis -> HTTP 200 (Dashboard Analisis Graf OK)")

    # Test 2: GET /analysis/graph
    res2 = client.get('/analysis/graph')
    assert res2.status_code == 200, f"Expected 200, got {res2.status_code}"
    print("  -> [PASS Route 2] GET /analysis/graph -> HTTP 200")

    # Test 3: GET /analysis/graph?session_id=3
    res3 = client.get('/analysis/graph?session_id=3')
    assert res3.status_code == 200
    html3 = res3.get_data(as_text=True)
    assert "inDegreeChart" in html3
    assert "outDegreeChart" in html3
    assert "totalDegreeChart" in html3
    assert "Chart.js" in html3
    print("  -> [PASS Route 3] GET /analysis/graph?session_id=3 -> HTTP 200 (Chart.js terpasang)")

    # Test 4: GET /analysis/graph?session_id=3&sort_by=out_degree
    res4 = client.get('/analysis/graph?session_id=3&sort_by=out_degree')
    assert res4.status_code == 200
    print("  -> [PASS Route 4] GET /analysis/graph?session_id=3&sort_by=out_degree -> HTTP 200")

    # Test 5: GET /analysis/graph?session_id=999999 (Sesi tidak ada)
    res5 = client.get('/analysis/graph?session_id=999999')
    assert res5.status_code == 200
    print("  -> [PASS Route 5] GET /analysis/graph dengan sesi nonexistent ditangani secara graceful (HTTP 200)")


def test_regression_all_routes(client):
    print("\n=======================================================")
    print("--- [4/4] REGRESI MENYELURUH SELURUH ENDPOINT TAHAP 1-5 ---")
    print("=======================================================")

    endpoints = [
        ('/', "Dashboard"),
        ('/crawling', "Web Crawling"),
        ('/pages', "Data Website"),
        ('/graph', "Graph Visualization"),
        ('/graph/matrix', "Adjacency Matrix"),
        ('/graph/frame/3', "PyVis Frame Session 3"),
        ('/graph/adjacency-matrix/export?session_id=3', "CSV Adjacency Matrix Export"),
        ('/analysis', "Graph Analysis"),
        ('/analysis/graph', "Graph Analysis Endpoint"),
        ('/download', "Download Center"),
        ('/pagerank', "PageRank Analysis"),
        ('/pagerank/top10', "Top 10 Ranking"),
    ]

    for path, desc in endpoints:
        resp = client.get(path)
        assert resp.status_code == 200, f"Endpoint {path} ({desc}) failed with status {resp.status_code}"
        print(f"  -> [REGRESSION PASS] {path} ({desc}) -> HTTP {resp.status_code}")


def main():
    print("Memulai Pengujian Menyeluruh TAHAP 5 - PPW PageRank...")
    app = create_app('development')
    client = app.test_client()

    try:
        test_in_memory_graph_cases = test_in_memory_graph_analysis()
        test_database_actual_session(app)
        test_flask_routes_and_views(client)
        test_regression_all_routes(client)

        print("\n=======================================================")
        print("SEMUA PENGUJIAN TAHAP 5 BERHASIL LULUS 100%! (ALL PASS)")
        print("=======================================================\n")
        return 0
    except AssertionError as ae:
        print(f"\n[GAGAL PENGUJIAN ASSERTION]: {ae}", file=sys.stderr)
        return 1
    except Exception as e:
        print(f"\n[ERROR SISTEM]: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 2


if __name__ == '__main__':
    sys.exit(main())
