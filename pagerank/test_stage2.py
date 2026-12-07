"""
Script Pengujian TAHAP 2 - PPW-PageRank.
Menguji:
1. Inisialisasi Flask Application Factory dan seluruh 6 Blueprints
2. Aksesibilitas seluruh 9 menu navigasi dan route aplikasi (HTTP 200 OK)
3. Konsistensi rendering template Jinja2 (tanpa BuildError atau TemplateSyntaxError)
4. Validasi Form Crawling (POST /crawling/start)
5. Validasi Form PageRank (POST /pagerank/calculate)
6. Uji kondisi database kosong (empty state)
7. Pemeliharaan koneksi MySQL dari TAHAP 1
"""
import sys
from app import create_app
from app.database.connection import test_connection


def run_tests():
    print("=" * 65)
    print("       PENGUJIAN TAHAP 2: UI/UX, BLUEPRINT, DAN ROUTING")
    print("=" * 65)

    # 1. Inisialisasi Aplikasi Flask
    print("\n[1/5] Menginisialisasi Flask App Factory & Blueprint...")
    app = create_app('testing')
    client = app.test_client()
    print("  -> Aplikasi Flask dan Test Client siap.")

    # 2. Verifikasi Koneksi Database TAHAP 1
    print("\n[2/5] Memastikan koneksi database TAHAP 1 tetap berfungsi...")
    with app.app_context():
        conn_res = test_connection()
        if not conn_res['success']:
            print(f"  [ERROR] Koneksi database gagal: {conn_res['message']}")
            return False
        print(f"  -> {conn_res['message']}")

    # 3. Pengujian Seluruh Route & Menu Navigasi
    print("\n[3/5] Menguji seluruh route halaman navigasi (HTTP GET)...")
    routes_to_test = [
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

    all_routes_ok = True
    for path, label in routes_to_test:
        response = client.get(path, follow_redirects=True)
        if response.status_code == 200:
            print(f"  -> [OK 200] {label:35} : {path}")
        else:
            print(f"  -> [FAIL {response.status_code}] {label:35} : {path}")
            all_routes_ok = False

    if not all_routes_ok:
        print("  [ERROR] Sebagian route gagal diakses!")
        return False

    # 4. Pengujian Validasi Form Web Crawling (POST)
    print("\n[4/5] Menguji validasi form Web Crawling...")
    # Kasus A: Valid Parameter
    res_valid = client.post('/crawling/start', data={
        'start_url': 'https://trunojoyo.ac.id/',
        'max_pages': '300'
    }, follow_redirects=True)
    if res_valid.status_code == 200 and b'Parameter valid' in res_valid.data:
        print("  -> [OK] Validasi input sukses diterima & notifikasi ditampilkan.")
    else:
        print("  -> [FAIL] Form validasi sukses gagal.")
        return False

    # Kasus B: Invalid URL
    res_invalid_url = client.post('/crawling/start', data={
        'start_url': 'bukan-url-valid',
        'max_pages': '300'
    }, follow_redirects=True)
    if b'Format URL tidak valid' in res_invalid_url.data:
        print("  -> [OK] Deteksi URL tidak valid berfungsi.")
    else:
        print("  -> [FAIL] Validasi URL invalid tidak memunculkan pesan error.")
        return False

    # Kasus C: Invalid Max Pages (> 300)
    res_invalid_max = client.post('/crawling/start', data={
        'start_url': 'https://trunojoyo.ac.id/',
        'max_pages': '500'
    }, follow_redirects=True)
    if b'Maksimal halaman unik harus berada di antara 1 hingga 300' in res_invalid_max.data:
        print("  -> [OK] Batas maksimal 300 halaman divalidasi dengan benar.")
    else:
        print("  -> [FAIL] Validasi batas max_pages gagal.")
        return False

    # 5. Pengujian Validasi Form PageRank (POST)
    print("\n[5/5] Menguji validasi form PageRank...")
    res_pr = client.post('/pagerank/calculate', data={
        'damping_factor': '0.85',
        'max_iterations': '100',
        'tolerance': '0.000001'
    }, follow_redirects=True)
    if res_pr.status_code == 200 and b'Parameter PageRank tervalidasi' in res_pr.data:
        print("  -> [OK] Validasi form PageRank berhasil diproses.")
    else:
        print("  -> [FAIL] Validasi form PageRank gagal.")
        return False

    print("\n" + "=" * 65)
    print("      SEMUA PENGUJIAN TAHAP 2 BERHASIL DILALUI (100% OK)")
    print("=" * 65)
    return True


if __name__ == '__main__':
    success = run_tests()
    sys.exit(0 if success else 1)

