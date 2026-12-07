"""
Entry point utama untuk menjalankan aplikasi Flask PPW-PageRank.
"""
import os
import time

from app import create_app
from app.extensions import db

# Buat instance aplikasi Flask
app = create_app(os.getenv('FLASK_ENV', 'development'))


def _init_database(max_attempts=30, delay=2):
    """Pastikan skema database tersedia saat container pertama kali dijalankan."""
    from app import models as _models  # noqa: F401  (mendaftarkan model ke metadata)

    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            with app.app_context():
                db.create_all()
            app.logger.info("Skema database siap.")
            return
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            app.logger.warning(
                "Database belum siap (percobaan %s/%s): %s",
                attempt, max_attempts, exc,
            )
            time.sleep(delay)
    raise RuntimeError(f"Gagal menginisialisasi database: {last_error}")


if __name__ == '__main__':
    if os.getenv('AUTO_INIT_DB', '1') == '1':
        _init_database()

    host = os.getenv('FLASK_HOST', '0.0.0.0')
    port = int(os.getenv('FLASK_PORT', 5000))
    debug = os.getenv('FLASK_DEBUG', '0') == '1'
    app.run(host=host, port=port, debug=debug)

