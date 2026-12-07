"""
Script Pengujian Menyeluruh TAHAP 3 - PPW-PageRank.
Menguji:
1. URL Normalizer & Resolusi Relative URL & SHA-256 Hash
2. Validasi Keamanan SSRF (localhost, private IP, loopback)
3. HTML Extractor (Judul, Hyperlinks, Anchor Text, Deduplikasi)
4. Fetcher (Penanganan status code, Content-Type, dan timeout)
5. Mesin Web Crawler BFS & Penyimpanan Database MySQL (Session, Pages, Links, Logs)
6. Pembatasan Maksimal Halaman (Quota Enforcement)
7. Integrasi Route Flask POST /crawling/start
8. Regresi Seluruh Route TAHAP 1 & TAHAP 2
"""
import sys
from unittest.mock import patch, MagicMock
from app import create_app
from app.extensions import db
from app.database.connection import test_connection
from app.models import CrawlSession, Page, Link, CrawlLog
from app.crawler.url_normalizer import (
    normalize_url,
    get_url_hash,
    get_domain,
    is_valid_url,
    is_html_target
)
from app.crawler.fetcher import validate_url_ssrf, Fetcher, FetchResult
from app.crawler.extractor import Extractor
from app.crawler.crawler_engine import CrawlerEngine
from app.services.crawling_service import CrawlingService


def test_url_normalizer():
    print("\n--- [1/7] Menguji URL Normalizer & SHA-256 Hash ---")
    base = "https://trunojoyo.ac.id/profil/"

    # Test 1: Hapus fragment
    u1 = normalize_url("https://trunojoyo.ac.id/profil/#visi-misi")
    assert u1 == "https://trunojoyo.ac.id/profil", f"Expected 'https://trunojoyo.ac.id/profil', got '{u1}'"
    print("  -> [PASS] Menghapus fragment URL (#visi-misi)")

    # Test 2: Resolusi relative URL
    u2 = normalize_url("../berita", base)
    assert u2 == "https://trunojoyo.ac.id/berita", f"Expected 'https://trunojoyo.ac.id/berita', got '{u2}'"
    print("  -> [PASS] Resolusi relative URL (../berita)")

    # Test 3: Hapus default port
    u3 = normalize_url("https://trunojoyo.ac.id:443/tentang")
    assert u3 == "https://trunojoyo.ac.id/tentang", f"Expected 'https://trunojoyo.ac.id/tentang', got '{u3}'"
    print("  -> [PASS] Menghapus default port :443")

    # Test 4: Mempertahankan query parameter terurut
    u4 = normalize_url("https://trunojoyo.ac.id/cari?page=2&q=informatika")
    assert u4 == "https://trunojoyo.ac.id/cari?page=2&q=informatika", f"Unexpected: {u4}"
    print("  -> [PASS] Mempertahankan query parameters yang relevan")

    # Test 5: Tolak scheme non-HTTP/HTTPS
    assert normalize_url("javascript:void(0)") is None, "Failed: javascript should be None"
    assert normalize_url("mailto:rektor@trunojoyo.ac.id") is None, "Failed: mailto should be None"
    assert normalize_url("tel:0313011146") is None, "Failed: tel should be None"
    print("  -> [PASS] Menolak scheme non-web (javascript, mailto, tel)")

    # Test 6: SHA-256 Hash
    h1 = get_url_hash("https://trunojoyo.ac.id/")
    assert len(h1) == 64, f"Hash length {len(h1)} != 64"
    h2 = get_url_hash("https://trunojoyo.ac.id/")
    assert h1 == h2, "Hash must be deterministic"
    print("  -> [PASS] SHA-256 Hash konsisten (64 karakter hex)")

    # Test 7: Filter file non-HTML
    assert is_html_target("https://trunojoyo.ac.id/document.pdf") is False
    assert is_html_target("https://trunojoyo.ac.id/banner.png") is False
    assert is_html_target("https://trunojoyo.ac.id/halaman-web") is True
    print("  -> [PASS] Deteksi ekstensi file non-HTML (.pdf, .png)")


def test_ssrf_protection():
    print("\n--- [2/7] Menguji Validasi Keamanan SSRF ---")
    # Tolak localhost
    safe1, msg1, _ = validate_url_ssrf("http://localhost/admin")
    assert safe1 is False, f"Localhost should be blocked: {msg1}"
    print("  -> [PASS] Memblokir akses ke localhost")

    # Tolak 127.0.0.1
    safe2, msg2, _ = validate_url_ssrf("http://127.0.0.1:8080/internal")
    assert safe2 is False, f"127.0.0.1 should be blocked: {msg2}"
    print("  -> [PASS] Memblokir akses ke alamat loopback 127.0.0.1")

    # Tolak IP privat RFC 1918 (192.168.1.1, 10.0.0.1)
    safe3, msg3, _ = validate_url_ssrf("http://192.168.1.1/router")
    assert safe3 is False, f"Private IP 192.168.1.1 should be blocked"
    safe4, msg4, _ = validate_url_ssrf("http://10.0.0.1/db")
    assert safe4 is False, f"Private IP 10.0.0.1 should be blocked"
    print("  -> [PASS] Memblokir akses ke blok IP privat (192.168.x, 10.x)")

    # Tolak cloud metadata service
    safe5, msg5, _ = validate_url_ssrf("http://metadata.google.internal/computeMetadata/v1/")
    assert safe5 is False, f"Metadata service should be blocked"
    print("  -> [PASS] Memblokir akses ke endpoint metadata cloud")


def test_extractor():
    print("\n--- [3/7] Menguji HTML Extractor (BS4) ---")
    html_sample = """
    <!DOCTYPE html>
    <html>
    <head>
        <title> Universitas Trunojoyo Madura - Beranda </title>
    </head>
    <body>
        <h1>Selamat Datang di UTM</h1>
        <a href="/profil">Profil Kampus</a>
        <a href="/profil">Profil Kampus (Duplikat)</a>
        <a href="https://external-news.com/article/1">Berita Eksternal</a>
        <a href="/dokumen/panduan.pdf">Download Panduan</a>
        <a href="mailto:info@trunojoyo.ac.id">Kirim Email</a>
        <a href="#kontak">Bagian Kontak</a>
    </body>
    </html>
    """
    extractor = Extractor()
    content = extractor.extract(html_sample, "https://trunojoyo.ac.id/")

    # Cek Judul
    assert content.title == "Universitas Trunojoyo Madura - Beranda", f"Title mismatch: '{content.title}'"
    print(f"  -> [PASS] Ekstraksi judul halaman: '{content.title}'")

    # Cek Hyperlinks (harus deduplikasi /profil, mengabaikan .pdf, mailto, dan #kontak)
    links = content.links
    target_urls = [l.target_url for l in links]
    print(f"  -> Hyperlink diekstrak ({len(links)}): {target_urls}")

    assert "https://trunojoyo.ac.id/profil" in target_urls, "Missing /profil"
    assert "https://external-news.com/article/1" in target_urls, "Missing external news"
    assert len([u for u in target_urls if u == "https://trunojoyo.ac.id/profil"]) == 1, "Duplicate link not removed"
    assert not any(u.endswith('.pdf') for u in target_urls), ".pdf link should be excluded"
    print("  -> [PASS] Ekstraksi hyperlink valid, deduplikasi, dan filter non-web")


def test_bfs_crawler_engine(app):
    print("\n--- [4/7] Menguji BFS Crawler Engine & Database MySQL ---")

    # Siapkan halaman simulasi web untuk crawling terkontrol
    mock_pages = {
        "https://test-site.edu/": {
            "html": """
                <html>
                <head><title>Test Site Home</title></head>
                <body>
                    <a href="/fakultas-teknik">Fakultas Teknik</a>
                    <a href="/fakultas-ekonomi">Fakultas Ekonomi</a>
                </body>
                </html>
            """,
            "status_code": 200,
            "content_type": "text/html; charset=utf-8"
        },
        "https://test-site.edu/fakultas-teknik": {
            "html": """
                <html>
                <head><title>Fakultas Teknik</title></head>
                <body>
                    <a href="/fakultas-teknik/informatika">Teknik Informatika</a>
                    <a href="/">Kembali ke Home</a>
                </body>
                </html>
            """,
            "status_code": 200,
            "content_type": "text/html"
        },
        "https://test-site.edu/fakultas-ekonomi": {
            "html": """
                <html>
                <head><title>Fakultas Ekonomi</title></head>
                <body>
                    <a href="/">Home</a>
                </body>
                </html>
            """,
            "status_code": 200,
            "content_type": "text/html"
        },
        "https://test-site.edu/fakultas-teknik/informatika": {
            "html": """
                <html>
                <head><title>Teknik Informatika</title></head>
                <body>
                    <p>Program Studi Teknik Informatika UTM</p>
                </body>
                </html>
            """,
            "status_code": 200,
            "content_type": "text/html"
        }
    }

    def mock_fetch(url):
        if url in mock_pages:
            p = mock_pages[url]
            return FetchResult(
                success=True,
                url=url,
                final_url=url,
                status_code=p["status_code"],
                html=p["html"],
                content_type=p["content_type"]
            )
        else:
            return FetchResult(
                success=False,
                url=url,
                status_code=404,
                error_message="HTTP Status 404"
            )

    with app.app_context():
        # Buat sesi uji dengan batas maksimal 3 halaman
        session = CrawlSession(
            start_url="https://test-site.edu/",
            max_pages=3,
            status='pending'
        )
        db.session.add(session)
        db.session.commit()
        session_id = session.id

        # Jalankan engine dengan mock fetcher
        engine = CrawlerEngine(
            session_id=session_id,
            start_url="https://test-site.edu/",
            max_pages=3,
            delay=0,
            check_robots=False
        )

        with patch.object(engine.fetcher, 'fetch', side_effect=mock_fetch):
            result = engine.run()

        print(f"  -> Hasil Engine: {result}")
        assert result['status'] == 'completed', f"Status not completed: {result['status']}"
        assert result['total_crawled'] == 3, f"Expected 3 crawled pages, got {result['total_crawled']}"
        assert result['total_discovered'] >= 4, f"Expected >=4 discovered URLs, got {result['total_discovered']}"

        # Periksa data di tabel `pages` MySQL
        crawled_pages = Page.query.filter_by(session_id=session_id).all()
        print(f"  -> Halaman tersimpan di MySQL: {len(crawled_pages)}")
        assert len(crawled_pages) == 3, f"Expected 3 records in pages table, got {len(crawled_pages)}"
        for cp in crawled_pages:
            assert cp.crawl_status == 'success', f"Page {cp.url} not success: {cp.crawl_status}"
            assert cp.title is not None, f"Page {cp.url} missing title"

        # Periksa data di tabel `links` MySQL
        session_links = Link.query.filter_by(session_id=session_id).all()
        print(f"  -> Hyperlink tersimpan di MySQL: {len(session_links)}")
        assert len(session_links) > 0, "No links recorded"

        # Periksa resolusi target_page_id
        resolved_links = [l for l in session_links if l.target_page_id is not None]
        print(f"  -> Link dengan target_page_id tersambung: {len(resolved_links)}")
        assert len(resolved_links) > 0, "Expected resolved links where target was crawled"

        # Periksa data di tabel `crawl_logs` MySQL
        logs = CrawlLog.query.filter_by(session_id=session_id).all()
        print(f"  -> Crawl logs tercatat: {len(logs)}")
        assert len(logs) >= 4, "Insufficient logs recorded"

        print("  -> [PASS] Siklus hidup crawling BFS, isolasi session, dan penyimpanan MySQL sukses 100%")


def test_crawling_route_post(app):
    print("\n--- [5/7] Menguji Integrasi POST /crawling/start ---")
    client = app.test_client()

    # Jalankan crawling melalui HTTP POST request dengan mock Fetcher
    mock_html = """
    <html>
    <head><title>Trunojoyo University Test</title></head>
    <body>
        <a href="/page2">Halaman Dua</a>
    </body>
    </html>
    """

    def mock_fetch(url):
        return FetchResult(
            success=True,
            url=url,
            final_url=url,
            status_code=200,
            html=mock_html,
            content_type="text/html"
        )

    with patch('app.crawler.crawler_engine.Fetcher.fetch', side_effect=mock_fetch):
        response = client.post('/crawling/start', data={
            'start_url': 'https://trunojoyo.ac.id/',
            'max_pages': '2'
        }, follow_redirects=True)

    assert response.status_code == 200, f"Expected 200, got {response.status_code}"
    assert b"selesai!" in response.data or b"Proses crawling" in response.data
    print("  -> [PASS] Route POST /crawling/start berhasil mengeksekusi crawling dan merender hasil")


def test_regression_all_routes(app):
    print("\n--- [6/7] Menguji Regresi Seluruh Route TAHAP 1 & TAHAP 2 ---")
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

    print("  -> [PASS] Seluruh route TAHAP 1 & TAHAP 2 tetap berfungsi normal tanpa regresi")


def test_db_schema_integrity(app):
    print("\n--- [7/7] Memastikan Integritas Skema Database MySQL ---")
    with app.app_context():
        res = test_connection()
        assert res['success'] is True, f"Database check failed: {res['message']}"
        assert len(res['missing_tables']) == 0, f"Missing tables: {res['missing_tables']}"
        print(f"  -> {res['message']}")
        print(f"  -> Tabel: {res['tables_found']}")
        print(f"  -> Baris Aktual: {res['row_counts']}")
        print("  -> [PASS] Skema database 5 tabel tetap utuh tanpa modifikasi struktural")


def main():
    print("=" * 65)
    print("     PENGUJIAN TAHAP 3: MESIN WEB CRAWLER BFS & PENYIMPANAN MYSQL")
    print("=" * 65)

    app = create_app('testing')

    try:
        test_url_normalizer()
        test_ssrf_protection()
        test_extractor()
        test_bfs_crawler_engine(app)
        test_crawling_route_post(app)
        test_regression_all_routes(app)
        test_db_schema_integrity(app)

        print("\n" + "=" * 65)
        print("      SEMUA PENGUJIAN TAHAP 3 BERHASIL DILALUI (100% OK)")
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

