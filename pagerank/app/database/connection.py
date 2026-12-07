"""
Modul koneksi dan pemeriksaan database MySQL untuk PPW-PageRank.
"""
import logging
from sqlalchemy import text
from app.extensions import db

logger = logging.getLogger(__name__)

EXPECTED_TABLES = [
    'crawl_sessions',
    'pages',
    'links',
    'pagerank_results',
    'crawl_logs'
]


def test_connection():
    """
    Menguji koneksi ke database MySQL dan memverifikasi keberadaan seluruh tabel.
    
    Returns:
        dict: Hasil pengujian koneksi, daftar tabel, dan jumlah baris data.
    """
    result = {
        'success': False,
        'message': '',
        'tables_found': [],
        'missing_tables': [],
        'row_counts': {}
    }

    try:
        # Jalankan query sederhana untuk mengetes koneksi
        with db.engine.connect() as connection:
            # Dapatkan versi MySQL
            version_query = connection.execute(text("SELECT VERSION()"))
            db_version = version_query.scalar()
            logger.info(f"Terhubung ke MySQL versi: {db_version}")

            # Ambil daftar tabel yang ada di skema aktif
            tables_query = connection.execute(text("SHOW TABLES"))
            tables_found = [row[0] for row in tables_query.fetchall()]
            result['tables_found'] = tables_found

            # Periksa tabel yang kurang
            missing_tables = [t for t in EXPECTED_TABLES if t not in tables_found]
            result['missing_tables'] = missing_tables

            # Hitung jumlah baris per tabel
            for table in EXPECTED_TABLES:
                if table in tables_found:
                    count_query = connection.execute(text(f"SELECT COUNT(*) FROM `{table}`"))
                    result['row_counts'][table] = count_query.scalar()
                else:
                    result['row_counts'][table] = None

            if not missing_tables:
                result['success'] = True
                result['message'] = f"Koneksi berhasil! Seluruh {len(EXPECTED_TABLES)} tabel ditemukan (MySQL {db_version})."
            else:
                result['success'] = False
                result['message'] = f"Koneksi berhasil, tetapi ada tabel yang belum ditemukan: {', '.join(missing_tables)}"

    except Exception as e:
        logger.error(f"Gagal menguji koneksi database: {e}", exc_info=True)
        result['success'] = False
        result['message'] = f"Koneksi database gagal: {str(e)}"

    return result

