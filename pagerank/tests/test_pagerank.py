"""
Unit Test dan Integration Test untuk Algoritma PageRank dan Top 10 Ranking.
Menguji 12 poin unit-test dan 9 poin integration-test sesuai Master Prompt TAHAP 6:

Unit Test:
1. Graf kosong (N=0)
2. Satu node (N=1)
3. Graf tanpa edge (E=0, N>1)
4. Graf sederhana dengan hubungan berarah
5. Graf dengan dangling node
6. Graf dengan beberapa komponen terpisah
7. Jumlah skor PageRank mendekati 1 (Sum PR = 1.0)
8. Ranking berdasarkan skor (monoton turun)
9. Konvergensi dan riwayat iterasi
10. Parameter damping factor
11. Batas maksimum iterasi (max_iter)
12. Penanganan kegagalan konvergensi (max_iter terlalu kecil)

Integration Test:
- GET /pagerank
- POST /pagerank/calculate
- GET /pagerank/top10
- Pemilihan session_id
- Penyimpanan hasil ke database (terhubung session_id dan page_id)
- Penghitungan ulang pada session yang sama (recalculation/idempotency)
- Isolasi hasil antarsesi (Session 1 vs Session 2)
- Session tanpa halaman
- Session yang belum mempunyai hasil PageRank
- Ekspor CSV PageRank dan Top 10
"""
import pytest
import networkx as nx
from sqlalchemy.ext.compiler import compiles
from sqlalchemy.types import BigInteger
from app import create_app
from app.extensions import db
from app.models import CrawlSession, Page, Link, PageRankResult
from app.graph.pagerank import PageRankCalculator
from app.services.pagerank_service import PageRankService

# Kompilasi BigInteger sebagai INTEGER pada SQLite agar mendukung autoincrement ID saat pengujian
@compiles(BigInteger, 'sqlite')
def _compile_bigint_sqlite(element, compiler, **kw):
    return 'INTEGER'


# ==============================================================================
# UNIT TESTS: LOGIKA ALGORITMA PAGERANK (NETWORKX & POWER ITERATION)
# ==============================================================================

def test_pagerank_empty_graph():
    """1. Graf kosong (N=0): harus mengembalikan skor kosong tanpa exception."""
    G = nx.DiGraph()
    calc = PageRankCalculator(G)
    res = calc.compute(alpha=0.85, max_iter=100, tol=1e-6)

    assert res['total_nodes'] == 0
    assert res['total_edges'] == 0
    assert res['scores'] == {}
    assert res['ranked_nodes'] == []
    assert res['actual_iterations'] == 0
    assert res['converged'] is True
    assert res['sum_scores'] == 0.0


def test_pagerank_single_node():
    """2. Satu node (N=1): harus mendapatkan skor 1.0 dan rank 1."""
    G = nx.DiGraph()
    G.add_node(10, title="Single Page", url="https://example.com/one", domain="example.com")
    calc = PageRankCalculator(G)
    res = calc.compute(alpha=0.85, max_iter=100, tol=1e-6)

    assert res['total_nodes'] == 1
    assert res['total_edges'] == 0
    assert res['scores'][10] == 1.0
    assert res['ranked_nodes'][0]['ranking'] == 1
    assert res['ranked_nodes'][0]['page_id'] == 10
    assert res['converged'] is True
    assert res['sum_scores'] == 1.0


def test_pagerank_no_edges():
    """3. Graf tanpa edge (E=0, N=4): seluruh node bernilai setara 1/N."""
    G = nx.DiGraph()
    for i in range(1, 5):
        G.add_node(i, title=f"Page {i}", url=f"https://site.com/{i}", domain="site.com")

    calc = PageRankCalculator(G)
    res = calc.compute(alpha=0.85, max_iter=100, tol=1e-6)

    assert res['total_nodes'] == 4
    assert res['total_edges'] == 0
    for i in range(1, 5):
        assert abs(res['scores'][i] - 0.25) < 1e-5
    assert abs(res['sum_scores'] - 1.0) < 1e-5
    assert res['converged'] is True


def test_pagerank_simple_directed_graph():
    """4. Graf sederhana dengan hubungan berarah: A -> B -> C -> A."""
    G = nx.DiGraph()
    G.add_edges_from([(1, 2), (2, 3), (3, 1)])
    calc = PageRankCalculator(G)
    res = calc.compute(alpha=0.85, max_iter=100, tol=1e-6)

    # Pada siklus simetris 3 node, skor tiap node adalah 1/3 ~ 0.333333
    assert res['total_nodes'] == 3
    assert res['total_edges'] == 3
    for node in (1, 2, 3):
        assert abs(res['scores'][node] - (1.0 / 3.0)) < 1e-5
    assert abs(res['sum_scores'] - 1.0) < 1e-5


def test_pagerank_with_dangling_nodes():
    """
    5. Graf dengan dangling node (out_degree = 0):
    Node: 1, 2, 3, 4
    Edges: 1->2, 1->3, 2->3, 3->1. Node 4 dangling & isolated.
    """
    G = nx.DiGraph()
    G.add_edges_from([(1, 2), (1, 3), (2, 3), (3, 1)])
    G.add_node(4, title="Dangling", url="https://site.com/d", domain="site.com")

    calc = PageRankCalculator(G)
    res = calc.compute(alpha=0.85, max_iter=100, tol=1e-6)

    # Bandingkan dengan standar NetworkX nx.pagerank
    nx_pr = nx.pagerank(G, alpha=0.85, max_iter=100, tol=1e-6)

    assert res['total_nodes'] == 4
    assert res['total_edges'] == 4
    assert 4 in res['scores']
    # Node dangling tetap menerima probabilitas dari teleportasi & dangling redistribution
    assert res['scores'][4] > 0.0

    for k in res['scores']:
        assert abs(res['scores'][k] - nx_pr[k]) < 1e-5


def test_pagerank_disconnected_components():
    """6. Graf dengan beberapa komponen terpisah (misal dua komponen terpisah {1,2} dan {3,4})."""
    G = nx.DiGraph()
    G.add_edges_from([(1, 2), (2, 1)])  # Komponen 1
    G.add_edges_from([(3, 4), (4, 3)])  # Komponen 2

    calc = PageRankCalculator(G)
    res = calc.compute(alpha=0.85, max_iter=100, tol=1e-6)

    assert res['total_nodes'] == 4
    assert res['total_edges'] == 4
    # Karena simetris, seluruh node memiliki skor identik 0.25
    for n in (1, 2, 3, 4):
        assert abs(res['scores'][n] - 0.25) < 1e-5
    assert abs(res['sum_scores'] - 1.0) < 1e-5


def test_pagerank_sum_to_one():
    """7. Jumlah skor PageRank harus mendekati 1 (stokastik: sum(PR) = 1.0)."""
    G = nx.fast_gnp_random_graph(n=15, p=0.3, directed=True, seed=42)
    calc = PageRankCalculator(G)
    res = calc.compute(alpha=0.85, max_iter=100, tol=1e-6)

    assert abs(res['sum_scores'] - 1.0) < 1e-4
    assert res['converged'] is True


def test_pagerank_ranking_ordering():
    """8. Ranking terurut monoton turun dari skor terbesar ke terkecil."""
    G = nx.DiGraph()
    # Star graph masuk: 1, 2, 3, 4 semuanya menunjuk ke 5
    for i in range(1, 5):
        G.add_edge(i, 5)

    calc = PageRankCalculator(G)
    res = calc.compute(alpha=0.85, max_iter=100, tol=1e-6)

    ranked = res['ranked_nodes']
    assert len(ranked) == 5
    # Node 5 harus memiliki skor tertinggi (Rank 1)
    assert ranked[0]['page_id'] == 5
    assert ranked[0]['ranking'] == 1

    # Verifikasi urutan skor selalu monoton turun
    for i in range(len(ranked) - 1):
        assert ranked[i]['pagerank_score'] >= ranked[i + 1]['pagerank_score']
        assert ranked[i + 1]['ranking'] == ranked[i]['ranking'] + 1


def test_pagerank_convergence_history():
    """9. Proses iterasi mencatat riwayat perubahan dan status konvergensi."""
    G = nx.DiGraph([(1, 2), (1, 3), (2, 3), (3, 1)])
    G.add_node(4)

    calc = PageRankCalculator(G)
    res = calc.compute(alpha=0.85, max_iter=100, tol=1e-6)

    assert res['converged'] is True
    assert res['actual_iterations'] > 0
    assert len(res['history']) == res['actual_iterations']
    # Error iterasi harus mengecil seiring berjalannya iterasi
    first_error = res['history'][0]['error']
    last_error = res['history'][-1]['error']
    assert last_error < first_error


def test_pagerank_damping_factor_effect():
    """10. Efek variasi parameter damping factor (alpha)."""
    G = nx.DiGraph([(1, 2), (2, 3), (3, 1), (4, 1)])
    calc = PageRankCalculator(G)

    res_low = calc.compute(alpha=0.20, max_iter=100, tol=1e-6)
    res_high = calc.compute(alpha=0.95, max_iter=100, tol=1e-6)

    # Ketika damping factor tinggi, pengaruh struktur tautan (node 1) lebih besar dibanding saat alpha rendah
    assert res_high['scores'][1] > res_low['scores'][1]
    assert abs(res_low['sum_scores'] - 1.0) < 1e-4
    assert abs(res_high['sum_scores'] - 1.0) < 1e-4


def test_pagerank_max_iterations_bound():
    """11. Batas maksimum iterasi dihormati."""
    G = nx.fast_gnp_random_graph(n=25, p=0.2, directed=True, seed=123)
    calc = PageRankCalculator(G)

    # Set max_iter = 5 dengan toleransi sangat ketat
    res = calc.compute(alpha=0.85, max_iter=5, tol=1e-15)

    assert res['actual_iterations'] <= 5
    assert len(res['history']) <= 5


def test_pagerank_non_convergence_handling():
    """12. Penanganan kondisi ketika iterasi mencapai batas tanpa konvergen (converged=False)."""
    G = nx.DiGraph([(1, 2), (1, 3), (2, 3), (3, 1)])
    G.add_node(4)

    calc = PageRankCalculator(G)
    # Set max_iter = 2 yang tidak cukup untuk mencapai tol 1e-12
    res = calc.compute(alpha=0.85, max_iter=2, tol=1e-12)

    assert res['actual_iterations'] == 2
    assert res['converged'] is False
    # Skor tetap dihasilkan dan jumlah skor tetap valid
    assert len(res['scores']) == 4
    assert abs(res['sum_scores'] - 1.0) < 1e-4


# ==============================================================================
# INTEGRATION TESTS: DATABASE MYSQL & ROUTE FLASK (TESTING ENVIRONMENT)
# ==============================================================================

@pytest.fixture
def test_app():
    """Fixture aplikasi Flask testing dengan basis data terisolasi."""
    app = create_app('testing')
    with app.app_context():
        db.create_all()
        yield app
        db.session.remove()
        db.drop_all()


@pytest.fixture
def client(test_app):
    """Fixture HTTP test client."""
    return test_app.test_client()


def seed_test_database(app):
    """Helper untuk mengisi sesi crawling uji coba."""
    with app.app_context():
        # Sesi 1: Memiliki 4 halaman berhasil dan 4 directed edge
        s1 = CrawlSession(start_url="https://site1.edu/", max_pages=10, total_crawled=4, status='completed')
        db.session.add(s1)
        db.session.flush()

        p1 = Page(session_id=s1.id, url="https://site1.edu/", url_hash="hash1", domain="site1.edu", title="Home", crawl_status='success')
        p2 = Page(session_id=s1.id, url="https://site1.edu/about", url_hash="hash2", domain="site1.edu", title="About", crawl_status='success')
        p3 = Page(session_id=s1.id, url="https://site1.edu/contact", url_hash="hash3", domain="site1.edu", title="Contact", crawl_status='success')
        p4 = Page(session_id=s1.id, url="https://site1.edu/faq", url_hash="hash4", domain="site1.edu", title="FAQ", crawl_status='success')
        db.session.add_all([p1, p2, p3, p4])
        db.session.flush()

        # Links: p1->p2, p1->p3, p2->p3, p3->p1. p4 dangling.
        l1 = Link(session_id=s1.id, source_page_id=p1.id, target_page_id=p2.id, target_url=p2.url, target_url_hash="hash2")
        l2 = Link(session_id=s1.id, source_page_id=p1.id, target_page_id=p3.id, target_url=p3.url, target_url_hash="hash3")
        l3 = Link(session_id=s1.id, source_page_id=p2.id, target_page_id=p3.id, target_url=p3.url, target_url_hash="hash3_2")
        l4 = Link(session_id=s1.id, source_page_id=p3.id, target_page_id=p1.id, target_url=p1.url, target_url_hash="hash1")
        db.session.add_all([l1, l2, l3, l4])

        # Sesi 2: Sesi kedua untuk pengujian isolasi data
        s2 = CrawlSession(start_url="https://site2.org/", max_pages=5, total_crawled=2, status='completed')
        db.session.add(s2)
        db.session.flush()

        p21 = Page(session_id=s2.id, url="https://site2.org/", url_hash="hash21", domain="site2.org", title="Site 2 Home", crawl_status='success')
        p22 = Page(session_id=s2.id, url="https://site2.org/news", url_hash="hash22", domain="site2.org", title="Site 2 News", crawl_status='success')
        db.session.add_all([p21, p22])
        db.session.flush()

        l21 = Link(session_id=s2.id, source_page_id=p21.id, target_page_id=p22.id, target_url=p22.url, target_url_hash="hash22")
        db.session.add(l21)

        # Sesi 3: Sesi kosong (tanpa halaman)
        s3 = CrawlSession(start_url="https://empty.com/", max_pages=10, total_crawled=0, status='failed')
        db.session.add(s3)

        db.session.commit()
        return s1.id, s2.id, s3.id


def test_get_pagerank_empty_db(client):
    """Integration: GET /pagerank pada database kosong."""
    resp = client.get('/pagerank')
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Belum Ada Hasil PageRank" in html or "Belum Ada Sesi" in html


def test_calculate_and_save_database(test_app):
    """Integration: Perhitungan PageRank dan penyimpanan ke database."""
    s1_id, s2_id, s3_id = seed_test_database(test_app)

    with test_app.app_context():
        res = PageRankService.calculate_and_save(session_id=s1_id, alpha=0.85, max_iter=100, tol=1e-6)

        assert res['total_saved'] == 4
        assert res['converged'] is True

        # Periksa record di tabel pagerank_results
        saved = PageRankResult.query.filter_by(session_id=s1_id).order_by(PageRankResult.ranking_position.asc()).all()
        assert len(saved) == 4
        assert saved[0].ranking_position == 1
        assert saved[0].session_id == s1_id
        assert saved[0].page_id is not None
        assert saved[0].pagerank_score > 0.0
        assert saved[0].damping_factor == 0.85


def test_recalculate_idempotency(test_app):
    """Integration: Penghitungan ulang pada session yang sama mengganti data lama tanpa duplikasi."""
    s1_id, _, _ = seed_test_database(test_app)

    with test_app.app_context():
        # Hitung pertama
        res1 = PageRankService.calculate_and_save(session_id=s1_id, alpha=0.85, max_iter=100)
        assert res1['total_saved'] == 4
        count1 = PageRankResult.query.filter_by(session_id=s1_id).count()
        assert count1 == 4

        # Hitung ulang dengan parameter berbeda (alpha=0.90)
        res2 = PageRankService.calculate_and_save(session_id=s1_id, alpha=0.90, max_iter=50)
        assert res2['total_saved'] == 4
        count2 = PageRankResult.query.filter_by(session_id=s1_id).count()
        # Jumlah baris harus tetap 4, tidak boleh mendua
        assert count2 == 4

        saved = PageRankResult.query.filter_by(session_id=s1_id).all()
        for r in saved:
            assert r.damping_factor == 0.90


def test_session_isolation(test_app):
    """Integration: Isolasi data antarsesi (perhitungan Sesi 1 tidak menyentuh Sesi 2)."""
    s1_id, s2_id, _ = seed_test_database(test_app)

    with test_app.app_context():
        # Hitung PageRank untuk Sesi 1
        PageRankService.calculate_and_save(session_id=s1_id)

        # Sesi 2 belum memiliki hasil PageRank
        count_s2 = PageRankResult.query.filter_by(session_id=s2_id).count()
        assert count_s2 == 0

        # Hitung PageRank untuk Sesi 2
        PageRankService.calculate_and_save(session_id=s2_id)
        assert PageRankResult.query.filter_by(session_id=s1_id).count() == 4
        assert PageRankResult.query.filter_by(session_id=s2_id).count() == 2


def test_session_without_pages(test_app):
    """Integration: Sesi tanpa halaman sukses harus melempar ValueError yang tertangani."""
    _, _, s3_id = seed_test_database(test_app)

    with test_app.app_context():
        with pytest.raises(ValueError) as exc:
            PageRankService.calculate_and_save(session_id=s3_id)
        assert "tidak memiliki halaman sukses" in str(exc.value)


def test_post_pagerank_calculate_route(test_app, client):
    """Integration: POST /pagerank/calculate menjalankan proses dan redirect."""
    s1_id, _, _ = seed_test_database(test_app)

    post_data = {
        'session_id': s1_id,
        'damping_factor': '0.85',
        'max_iterations': '100',
        'tolerance': '0.000001'
    }
    resp = client.post('/pagerank/calculate', data=post_data, follow_redirects=True)
    assert resp.status_code == 200
    html = resp.get_data(as_text=True)
    assert "Perhitungan PageRank" in html or "berhasil" in html.lower()


def test_get_top10_route(test_app, client):
    """Integration: GET /pagerank/top10 dan /top10."""
    s1_id, _, _ = seed_test_database(test_app)

    # Hitung dulu PageRank-nya
    with test_app.app_context():
        PageRankService.calculate_and_save(session_id=s1_id)

    resp1 = client.get(f'/pagerank/top10?session_id={s1_id}')
    assert resp1.status_code == 200
    html1 = resp1.get_data(as_text=True)
    assert "#1" in html1
    assert "PageRank Score" in html1

    resp2 = client.get(f'/top10?session_id={s1_id}')
    assert resp2.status_code == 200


def test_export_csv_pagerank_and_top10(test_app, client):
    """Integration: Ekspor CSV seluruh PageRank dan Top 10."""
    s1_id, _, _ = seed_test_database(test_app)

    with test_app.app_context():
        PageRankService.calculate_and_save(session_id=s1_id)

    # Ekspor PageRank CSV
    resp_pr = client.get(f'/download/pagerank?session_id={s1_id}')
    assert resp_pr.status_code == 200
    assert resp_pr.mimetype == 'text/csv'
    csv_text = resp_pr.get_data(as_text=True)
    assert "Ranking,Page ID,PageRank Score" in csv_text
    assert "https://site1.edu/" in csv_text

    # Ekspor Top 10 CSV
    resp_top = client.get(f'/download/top10?session_id={s1_id}')
    assert resp_top.status_code == 200
    assert resp_top.mimetype == 'text/csv'
    csv_top_text = resp_top.get_data(as_text=True)
    assert "Ranking,Page ID,PageRank Score" in csv_top_text
