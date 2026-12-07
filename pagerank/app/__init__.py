"""
Inisialisasi aplikasi Flask PPW-PageRank menggunakan Application Factory Pattern.
"""
import os
import logging
from logging.handlers import RotatingFileHandler
from flask import Flask, jsonify, render_template
from werkzeug.middleware.proxy_fix import ProxyFix
from config import config
from app.extensions import db


def create_app(config_name=None):
    """
    Application Factory untuk PPW-PageRank.
    
    Args:
        config_name (str): Nama konfigurasi ('development', 'production', 'testing')
        
    Returns:
        Flask: Instance aplikasi Flask yang telah dikonfigurasi.
    """
    if config_name is None:
        config_name = os.getenv('FLASK_ENV', 'development')

    app = Flask(__name__)
    app.config.from_object(config.get(config_name, config['default']))

    # Dukung deployment di belakang reverse proxy (Nginx) pada sub-path, mis. /pagerank
    app.wsgi_app = ProxyFix(
        app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_prefix=1
    )

    # Inisialisasi Ekstensi Database Flask-SQLAlchemy
    db.init_app(app)

    # Konfigurasi Logging
    _configure_logging(app)

    # Daftarkan Seluruh Blueprint Aplikasi
    _register_blueprints(app)

    # Daftarkan Error Handlers
    _register_error_handlers(app)

    # Route health check
    @app.route('/health')
    def health():
        return jsonify({
            'status': 'ok',
            'app': 'PPW-PageRank',
            'version': '1.0.0'
        })

    # Daftarkan command CLI untuk tes koneksi database
    @app.cli.command('test-db')
    def test_db_command():
        """Command CLI untuk menguji koneksi database."""
        from app.database.connection import test_connection
        result = test_connection()
        print("\n=== HASIL UJI KONEKSI DATABASE ===")
        print(f"Status   : {'BERHASIL' if result['success'] else 'GAGAL'}")
        print(f"Pesan    : {result['message']}")
        print(f"Tabel    : {result['tables_found']}")
        print(f"Baris    : {result['row_counts']}")
        print("===================================\n")

    return app


def _register_blueprints(app):
    """Mendaftarkan seluruh blueprint modul ke aplikasi Flask."""
    from app.routes.dashboard import dashboard_bp
    from app.routes.crawling import crawling_bp
    from app.routes.pages import pages_bp
    from app.routes.graph import graph_bp
    from app.routes.pagerank import pagerank_bp
    from app.routes.analysis import analysis_bp

    app.register_blueprint(dashboard_bp)
    app.register_blueprint(crawling_bp)
    app.register_blueprint(pages_bp)
    app.register_blueprint(graph_bp)
    app.register_blueprint(pagerank_bp)
    app.register_blueprint(analysis_bp)


def _register_error_handlers(app):
    """Mendaftarkan penangan halaman error 404 dan 500."""
    @app.errorhandler(404)
    def page_not_found(e):
        return render_template(
            'base.html',
            error_code=404,
            error_message="Halaman yang Anda tuju tidak ditemukan."
        ), 404

    @app.errorhandler(500)
    def internal_server_error(e):
        return render_template(
            'base.html',
            error_code=500,
            error_message="Terjadi kesalahan internal pada server."
        ), 500


def _configure_logging(app):
    """Konfigurasi logging aplikasi ke console dan file."""
    log_dir = os.path.join(app.root_path, '..', 'logs')
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, 'app.log')

    # Handler file log dengan rotasi
    file_handler = RotatingFileHandler(log_file, maxBytes=10 * 1024 * 1024, backupCount=5, encoding='utf-8')
    file_handler.setFormatter(logging.Formatter(
        '[%(asctime)s] %(levelname)s in %(module)s (%(funcName)s:%(lineno)d): %(message)s'
    ))
    file_handler.setLevel(logging.INFO)

    # Handler console
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter(
        '[%(asctime)s] %(levelname)s: %(message)s'
    ))
    console_handler.setLevel(logging.DEBUG if app.debug else logging.INFO)

    # Pasang logger ke app
    if not app.logger.handlers:
        app.logger.addHandler(file_handler)
        app.logger.addHandler(console_handler)
    app.logger.setLevel(logging.INFO)
