"""
Helper Script untuk Mengambil Tangkapan Layar (Screenshot) Otomatis
Halaman PageRank Analysis dan Top 10 Ranking menggunakan Headless Chrome.
"""
import os
import time
import threading
import subprocess
import requests
from app import create_app

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
OUTPUT_DIR = os.path.abspath(r"app\static\images")
os.makedirs(OUTPUT_DIR, exist_ok=True)


def run_flask_server():
    app = create_app('development')
    app.run(host='127.0.0.1', port=5055, debug=False, use_reloader=False)


def capture_screenshot(url, output_path):
    cmd = [
        CHROME_PATH,
        '--headless',
        '--disable-gpu',
        '--hide-scrollbars',
        '--window-size=1400,1050',
        f'--screenshot={output_path}',
        url
    ]
    subprocess.run(cmd, check=True)
    print(f"Screenshot tersimpan: {output_path} (Ukuran: {os.path.getsize(output_path)} bytes)")


def main():
    if not os.path.exists(CHROME_PATH):
        print(f"Chrome tidak ditemukan di {CHROME_PATH}")
        return 1

    # Jalankan Flask Server di Background Thread
    server_thread = threading.Thread(target=run_flask_server, daemon=True)
    server_thread.start()

    # Tunggu server siap
    ready = False
    for _ in range(10):
        try:
            r = requests.get('http://127.0.0.1:5055/health', timeout=2)
            if r.status_code == 200:
                ready = True
                break
        except Exception:
            time.sleep(0.5)

    if not ready:
        print("Gagal memulai Flask server lokal.")
        return 1

    print("Flask server aktif di http://127.0.0.1:5055. Mengambil screenshot...")

    # 1. Screenshot Dashboard
    capture_screenshot("http://127.0.0.1:5055/dashboard", os.path.join(OUTPUT_DIR, "screenshot_dashboard.png"))

    # 2. Screenshot Visualisasi Graf
    capture_screenshot("http://127.0.0.1:5055/graph?session_id=3", os.path.join(OUTPUT_DIR, "screenshot_graph.png"))

    # 3. Screenshot Adjacency Matrix
    capture_screenshot("http://127.0.0.1:5055/adjacency-matrix?session_id=3", os.path.join(OUTPUT_DIR, "screenshot_matrix.png"))

    # 4. Screenshot Analisis Properti Graf
    capture_screenshot("http://127.0.0.1:5055/analysis?session_id=3", os.path.join(OUTPUT_DIR, "screenshot_analysis.png"))

    # 5. Screenshot Halaman PageRank Analysis
    capture_screenshot("http://127.0.0.1:5055/pagerank?session_id=3", os.path.join(OUTPUT_DIR, "screenshot_pagerank.png"))

    # 6. Screenshot Halaman Top 10 Ranking
    capture_screenshot("http://127.0.0.1:5055/pagerank/top10?session_id=3", os.path.join(OUTPUT_DIR, "screenshot_top10.png"))

    # 7. Screenshot Pusat Unduhan
    capture_screenshot("http://127.0.0.1:5055/download?session_id=3", os.path.join(OUTPUT_DIR, "screenshot_download.png"))

    print("Pengambilan screenshot selesai dengan sukses!")
    return 0


if __name__ == '__main__':
    exit(main())

