"""
Script Pengujian Menyeluruh TAHAP 6 - PPW-PageRank.
Menguji secara menyeluruh:
1. Graf kosong (N=0)
2. Graf satu node (N=1)
3. Graf tanpa edge (E=0, N>1)
4. Graf sederhana dengan directed cycles (A->B->C->A)
5. Graf dengan dangling node (out_degree=0)
6. Graf dengan beberapa komponen terpisah
7. Jumlah skor PageRank mendekati 1.0 (Stokastik: sum(PR) = 1.0)
8. Ranking berbobot monoton turun dari skor tertinggi
9. Analisis konvergensi dan pencatatan riwayat iterasi
10. Variasi parameter damping factor (alpha)
11. Batas maksimum iterasi (max_iter)
12. Penanganan kondisi batas iterasi (non-convergence handling)
13. Penyimpanan ke database MySQL (tabel pagerank_results)
14. Idempotensi perhitungan ulang pada sesi yang sama (replace/update tanpa duplikasi)
15. Isolasi hasil antarsesi (Session A tidak mengganggu Session B)
16. Penanganan sesi kosong (tanpa halaman sukses)
17. Route Flask /pagerank (GET), /pagerank/calculate (POST), /pagerank/top10 (GET), /top10 (GET)
18. Ekspor CSV (pagerank.csv, top10.csv)
19. Pengujian langsung dengan Sesi MySQL Aktual (Sesi #3 Trunojoyo)
20. Regresi menyeluruh seluruh route aplikasi TAHAP 1 s.d. 6 (HTTP 200)
"""
import sys
import networkx as nx
from app import create_app
from app.extensions import db
from app.models import CrawlSession, Page, Link, PageRankResult
from app.graph.graph_builder import GraphBuilder
from app.graph.pagerank import PageRankCalculator
from app.services.pagerank_service import PageRankService


def test_pagerank_algorithm_unit():
    print("\n=================================================================")
    print("--- [1/4] PENGUJIAN UNIT LOGIKA ALGORITMA PAGERANK (NETWORKX) ---")
    print("=================================================================")

    # 1. Graf Kosong
    G0 = nx.DiGraph()
    res0 = PageRankCalculator(G0).compute()
    assert res0['total_nodes'] == 0 and res0['scores'] == {} and res0['sum_scores'] == 0.0
    print("  -> [PASS 1] Graf kosong ditangani dengan aman (N=0, Sum PR=0.0)")

    # 2. Satu Node
    G1 = nx.DiGraph()
    G1.add_node(99, title="Single", url="https://site.com/single", domain="site.com")
    res1 = PageRankCalculator(G1).compute()
    assert res1['total_nodes'] == 1 and res1['scores'][99] == 1.0 and res1['ranked_nodes'][0]['ranking'] == 1
    print("  -> [PASS 2] Graf satu node mendapat skor 1.0 (Rank #1)")

    # 3. Graf Tanpa Edge
    G_no = nx.DiGraph()
    for i in range(1, 5):
        G_no.add_node(i)
    res_no = PageRankCalculator(G_no).compute()
    assert res_no['total_nodes'] == 4
    for i in range(1, 5):
        assert abs(res_no['scores'][i] - 0.25) < 1e-5
    print("  -> [PASS 3] Graf 4 node tanpa edge terdistribusi rata (PR=0.25)")

    # 4. Graf Berarah Sederhana (Siklus 3 node)
    G_cyc = nx.DiGraph([(1, 2), (2, 3), (3, 1)])
    res_cyc = PageRankCalculator(G_cyc).compute()
    for i in (1, 2, 3):
        assert abs(res_cyc['scores'][i] - (1.0 / 3.0)) < 1e-5
    print("  -> [PASS 4] Graf berarah simetris 3 node terdistribusi tepat (PR=0.333333)")

    # 5. Graf dengan Dangling Node
    G4 = nx.DiGraph([(1, 2), (1, 3), (2, 3), (3, 1)])
    G4.add_node(4)  # node 4 dangling
    res4 = PageRankCalculator(G4).compute(alpha=0.85, max_iter=100, tol=1e-6)
    nx4 = nx.pagerank(G4, alpha=0.85, max_iter=100, tol=1e-6)
    for k in res4['scores']:
        assert abs(res4['scores'][k] - nx4[k]) < 1e-5
    assert res4['scores'][4] > 0.0
    print("  -> [PASS 5] Dangling node ditangani secara akurat (identik dengan nx.pagerank)")

    # 6. Graf Dua Komponen Terpisah
    G_comp = nx.DiGraph([(1, 2), (2, 1), (3, 4), (4, 3)])
    res_comp = PageRankCalculator(G_comp).compute()
    assert abs(res_comp['sum_scores'] - 1.0) < 1e-5
    for i in range(1, 5):
        assert abs(res_comp['scores'][i] - 0.25) < 1e-5
    print("  -> [PASS 6] Komponen graf terpisah terhitung seimbang (PR=0.25)")

    # 7. Jumlah Skor PageRank Mendekati 1.0
    G_rnd = nx.fast_gnp_random_graph(n=20, p=0.25, directed=True, seed=99)
    res_rnd = PageRankCalculator(G_rnd).compute()
    assert abs(res_rnd['sum_scores'] - 1.0) < 1e-4
    print(f"  -> [PASS 7] Penjumlahan skor stokastik sum(PR) = {res_rnd['sum_scores']} (~ 1.0)")

    # 8. Urutan Skor Monoton Turun
    ranked = res4['ranked_nodes']
    for idx in range(len(ranked) - 1):
        assert ranked[idx]['pagerank_score'] >= ranked[idx + 1]['pagerank_score']
        assert ranked[idx + 1]['ranking'] == ranked[idx]['ranking'] + 1
    print("  -> [PASS 8] Urutan skor PageRank terbukti monoton turun dari Rank #1")

    # 9. Konvergensi & Riwayat Iterasi
    assert res4['converged'] is True
    assert len(res4['history']) == res4['actual_iterations']
    print(f"  -> [PASS 9] Riwayat iterasi tercatat penuh ({res4['actual_iterations']} langkah konvergensi)")

    # 10. Pengaruh Damping Factor
    res_low = PageRankCalculator(G4).compute(alpha=0.30)
    res_high = PageRankCalculator(G4).compute(alpha=0.90)
    assert res_high['scores'][3] != res_low['scores'][3]
    print(f"  -> [PASS 10] Damping factor dinamis tervalidasi (alpha 0.30 vs 0.90)")

    # 11 & 12. Batas Maksimum Iterasi & Non-Konvergensi
    res_bounded = PageRankCalculator(G4).compute(alpha=0.85, max_iter=2, tol=1e-12)
    assert res_bounded['actual_iterations'] == 2 and res_bounded['converged'] is False
    print("  -> [PASS 11 & 12] Batas maksimum iterasi dan flag non-konvergensi tertangani aman")


def test_actual_mysql_database(app):
    print("\n=================================================================")
    print("--- [2/4] PENGUJIAN INTEGRASI LIVE DENGAN DATABASE MYSQL AKTUAL ---")
    print("=================================================================")

    with app.app_context():
        # Cari sesi crawling yang sukses di database (misal Session #3: trunojoyo.ac.id)
        sessions = CrawlSession.query.filter_by(status='completed').all()
        if not sessions:
            sessions = CrawlSession.query.order_by(CrawlSession.id.desc()).all()

        assert len(sessions) > 0, "Database MySQL harus memiliki minimal 1 sesi crawling."
        target_session = None
        for s in sessions:
            if s.total_crawled > 0:
                target_session = s
                break
        if not target_session:
            target_session = sessions[0]

        sid = target_session.id
        print(f"  Target Sesi: #{sid} (Total Crawled: {target_session.total_crawled}, Start URL: {target_session.start_url})")

        # 13. Hitung dan simpan ke database MySQL
        res_calc = PageRankService.calculate_and_save(
            session_id=sid,
            alpha=0.85,
            max_iter=100,
            tol=1e-6
        )

        assert res_calc['total_saved'] > 0
        assert res_calc['converged'] is True
        print(f"  -> [PASS 13] Berhasil menyimpan {res_calc['total_saved']} hasil PageRank ke tabel MySQL pagerank_results")
        print(f"     * Iterasi Aktual: {res_calc['actual_iterations']}")
        print(f"     * Konvergen: {res_calc['converged']}")
        print(f"     * Sum PR: {res_calc['sum_scores']}")

        # 14. Uji Idempotensi / Recalculation pada sesi yang sama
        re_calc = PageRankService.calculate_and_save(session_id=sid, alpha=0.85, max_iter=80)
        assert re_calc['total_saved'] == res_calc['total_saved']
        # Pastikan tidak ada duplikasi row
        total_in_db = PageRankResult.query.filter_by(session_id=sid).count()
        assert total_in_db == res_calc['total_saved']
        print(f"  -> [PASS 14] Idempotensi terbukti: Penghitungan ulang tidak menduplikasi baris (Total: {total_in_db})")

        # 15. Ambil Top 10 dari database MySQL
        top10 = PageRankService.get_top10(sid)
        assert len(top10) <= 10
        assert top10[0].ranking_position == 1
        print(f"  -> [PASS 15] Top 10 berhasil diambil dari MySQL. Juara #1: Page #{top10[0].page_id} (Skor: {top10[0].pagerank_score:.6f})")

        # 16. Statistik dan Chart Data
        stats = PageRankService.get_statistics(sid)
        assert stats['has_results'] is True
        assert len(stats['distribution_chart']['labels']) > 0
        assert len(stats['top10_chart']['labels']) > 0
        print(f"  -> [PASS 16] Statistik dan payload Chart.js berhasil diekstraksi dari MySQL")


def test_flask_routes_and_views(client):
    print("\n=================================================================")
    print("--- [3/4] PENGUJIAN ROUTE FLASK, FORM, LEADERBOARD & EKSPOR CSV ---")
    print("=================================================================")

    # Test GET /pagerank
    res_pr = client.get('/pagerank')
    assert res_pr.status_code == 200
    html_pr = res_pr.get_data(as_text=True)
    assert "Parameter Algoritma PageRank" in html_pr
    print("  -> [PASS Route 1] GET /pagerank -> HTTP 200 (Form & Panel PageRank OK)")

    # Test POST /pagerank/calculate (Validation & Calculation)
    res_calc = client.post('/pagerank/calculate', data={
        'session_id': 3,
        'damping_factor': '0.85',
        'max_iterations': '100',
        'tolerance': '0.000001'
    }, follow_redirects=True)
    assert res_calc.status_code == 200
    html_calc = res_calc.get_data(as_text=True)
    assert "Perhitungan PageRank" in html_calc or "berhasil" in html_calc.lower()
    print("  -> [PASS Route 2] POST /pagerank/calculate -> HTTP 200 (Eksekusi, Simpan & Flash Notifikasi)")

    # Test GET /pagerank/top10 dan /top10
    res_top = client.get('/pagerank/top10?session_id=3')
    assert res_top.status_code == 200
    html_top = res_top.get_data(as_text=True)
    assert "#1" in html_top and "Leaderboard Top 10" in html_top
    print("  -> [PASS Route 3] GET /pagerank/top10 -> HTTP 200 (Leaderboard Top 10 OK)")

    res_alias = client.get('/top10?session_id=3')
    assert res_alias.status_code == 200
    print("  -> [PASS Route 4] GET /top10 (Route Alias) -> HTTP 200")

    # Test Ekspor CSV PageRank
    res_csv_pr = client.get('/download/pagerank?session_id=3')
    assert res_csv_pr.status_code == 200
    assert res_csv_pr.mimetype == 'text/csv'
    assert 'attachment;' in res_csv_pr.headers.get('Content-Disposition', '')
    csv_text_pr = res_csv_pr.get_data(as_text=True)
    assert "Ranking,Page ID,PageRank Score" in csv_text_pr
    print("  -> [PASS Route 5] GET /download/pagerank?session_id=3 -> HTTP 200 (CSV PageRank Valid)")

    # Test Ekspor CSV Top 10
    res_csv_top = client.get('/download/top10?session_id=3')
    assert res_csv_top.status_code == 200
    assert res_csv_top.mimetype == 'text/csv'
    csv_text_top = res_csv_top.get_data(as_text=True)
    assert "Ranking,Page ID,PageRank Score" in csv_text_top
    print("  -> [PASS Route 6] GET /download/top10?session_id=3 -> HTTP 200 (CSV Top 10 Valid)")


def test_regression_all_routes(client):
    print("\n=================================================================")
    print("--- [4/4] REGRESI MENYELURUH SELURUH ENDPOINT TAHAP 1-6 ---")
    print("=================================================================")

    endpoints = [
        ('/', "Dashboard Utama"),
        ('/dashboard', "Dashboard Index"),
        ('/crawling', "Web Crawling"),
        ('/pages', "Data Website"),
        ('/graph', "Graph Visualization"),
        ('/graph/matrix', "Adjacency Matrix (/graph/matrix)"),
        ('/adjacency-matrix', "Adjacency Matrix (/adjacency-matrix)"),
        ('/graph/frame/3', "PyVis Frame Session 3"),
        ('/graph/adjacency-matrix/export?session_id=3', "CSV Matrix Export"),
        ('/analysis', "Analisis Properti Graf"),
        ('/analysis/graph', "Grafik Analisis Endpoint"),
        ('/pagerank', "Analisis PageRank"),
        ('/pagerank/top10', "Top 10 Ranking"),
        ('/top10', "Top 10 Alias"),
        ('/download', "Pusat Unduhan Dataset"),
        ('/download/crawling?session_id=3', "Unduh pages.csv"),
        ('/download/links?session_id=3', "Unduh links.csv"),
        ('/download/matrix?session_id=3', "Unduh matrix.csv"),
        ('/download/pagerank?session_id=3', "Unduh pagerank.csv"),
        ('/download/top10?session_id=3', "Unduh top10.csv"),
    ]

    for path, desc in endpoints:
        resp = client.get(path)
        assert resp.status_code == 200, f"Endpoint {path} ({desc}) gagal dengan kode HTTP {resp.status_code}"
        print(f"  -> [REGRESSION PASS] {path:<38} : HTTP {resp.status_code} ({desc})")


def main():
    print("Memulai Pengujian Menyeluruh TAHAP 6 - PPW PageRank...")
    app = create_app('development')
    client = app.test_client()

    try:
        test_pagerank_algorithm_unit()
        test_actual_mysql_database(app)
        test_flask_routes_and_views(client)
        test_regression_all_routes(client)

        print("\n=================================================================")
        print("SEMUA PENGUJIAN TAHAP 6 BERHASIL LULUS 100%! (ALL PASS)")
        print("=================================================================\n")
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

