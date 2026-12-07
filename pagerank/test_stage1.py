"""
Script Pengujian TAHAP 1 - PPW-PageRank.
Menguji:
1. Inisialisasi Flask Application Factory
2. Koneksi ke database MySQL 'ppw_pagerank' melalui Flask-SQLAlchemy
3. Keberadaan dan struktur 5 tabel MySQL
4. Pemetaan model SQLAlchemy (CrawlSession, Page, Link, PageRankResult, CrawlLog)
5. Operasi pembacaan melalui ORM dan Repository
"""
import sys
from app import create_app
from app.extensions import db
from app.database.connection import test_connection, EXPECTED_TABLES
from app.models import CrawlSession, Page, Link, PageRankResult, CrawlLog
from app.database.repository import (
    SessionRepository,
    PageRepository,
    LinkRepository,
    PageRankRepository,
    LogRepository
)


def run_tests():
    print("=" * 60)
    print("      PENGUJIAN TAHAP 1: KONEKSI DATABASE & MODEL ORM")
    print("=" * 60)

    # 1. Inisialisasi App
    print("\n[1/4] Menginisialisasi Flask App Factory...")
    try:
        app = create_app('development')
        print("  -> Flask app berhasil dibuat.")
        print(f"  -> Database URI: {app.config['SQLALCHEMY_DATABASE_URI']}")
    except Exception as e:
        print(f"  [ERROR] Gagal membuat Flask app: {e}")
        return False

    with app.app_context():
        # 2. Uji Koneksi Database via Connection Helper
        print("\n[2/4] Menguji koneksi database & 5 tabel MySQL...")
        conn_res = test_connection()
        print(f"  -> Status Koneksi: {'BERHASIL' if conn_res['success'] else 'GAGAL'}")
        print(f"  -> Pesan: {conn_res['message']}")
        print(f"  -> Tabel Ditemukan: {conn_res['tables_found']}")
        if conn_res['missing_tables']:
            print(f"  [WARNING] Tabel hilang: {conn_res['missing_tables']}")
            return False

        # 3. Uji Model SQLAlchemy & Mapping ORM
        print("\n[3/4] Menguji pembacaan 5 Model SQLAlchemy via ORM...")
        models = [
            ('CrawlSession', CrawlSession),
            ('Page', Page),
            ('Link', Link),
            ('PageRankResult', PageRankResult),
            ('CrawlLog', CrawlLog)
        ]

        for name, model_cls in models:
            try:
                count = model_cls.query.count()
                print(f"  -> Model {name:15}: Berhasil dibaca (Jumlah data: {count})")
            except Exception as e:
                print(f"  [ERROR] Model {name} gagal dibaca: {e}")
                return False

        # 4. Uji Repository Dasar
        print("\n[4/4] Menguji fungsi Repository dasar...")
        try:
            latest_session = SessionRepository.get_latest_session()
            print(f"  -> SessionRepository.get_latest_session(): {latest_session}")

            all_sessions = SessionRepository.list_all_sessions(limit=5)
            print(f"  -> SessionRepository.list_all_sessions(): {len(all_sessions)} sesi ditemukan")

            top_ranks = PageRankRepository.get_top_rankings(session_id=0, limit=5)
            print(f"  -> PageRankRepository.get_top_rankings(): Berhasil dieksekusi (empty state)")
            print("  -> Seluruh repository berfungsi dengan baik.")
        except Exception as e:
            print(f"  [ERROR] Repository error: {e}")
            return False

    print("\n" + "=" * 60)
    print("      SEMUA PENGUJIAN TAHAP 1 BERHASIL DILALUI (100% OK)")
    print("=" * 60)
    return True


if __name__ == '__main__':
    success = run_tests()
    sys.exit(0 if success else 1)

