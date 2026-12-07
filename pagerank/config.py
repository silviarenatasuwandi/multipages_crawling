import os
from urllib.parse import quote_plus
from dotenv import load_dotenv

# Ambil direktori dasar proyek
BASE_DIR = os.path.abspath(os.path.dirname(__file__))

# Muat environment variables dari file .env
load_dotenv(os.path.join(BASE_DIR, '.env'))


class Config:
    """Konfigurasi dasar aplikasi."""
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-secret-key-ppw-pagerank')

    # Konfigurasi Database MySQL
    DB_HOST = os.getenv('DB_HOST', '127.0.0.1')
    DB_PORT = os.getenv('DB_PORT', '3306')
    DB_USER = os.getenv('DB_USER', 'root')
    DB_PASSWORD = os.getenv('DB_PASSWORD', '')
    DB_NAME = os.getenv('DB_NAME', 'ppw_pagerank')

    # Buat URI SQLAlchemy PyMySQL dengan aman
    if DB_PASSWORD:
        password_encoded = quote_plus(DB_PASSWORD)
        SQLALCHEMY_DATABASE_URI = (
            f"mysql+pymysql://{DB_USER}:{password_encoded}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"
        )
    else:
        SQLALCHEMY_DATABASE_URI = (
            f"mysql+pymysql://{DB_USER}@{DB_HOST}:{DB_PORT}/{DB_NAME}?charset=utf8mb4"
        )

    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {
        'pool_recycle': 280,
        'pool_pre_ping': True,
    }

    # Konfigurasi Default Web Crawler
    CRAWL_DEFAULT_START_URL = os.getenv('CRAWL_DEFAULT_START_URL', 'https://trunojoyo.ac.id/')
    CRAWL_DEFAULT_MAX_PAGES = int(os.getenv('CRAWL_DEFAULT_MAX_PAGES', 300))
    CRAWL_REQUEST_TIMEOUT = int(os.getenv('CRAWL_REQUEST_TIMEOUT', 10))
    CRAWL_REQUEST_DELAY = float(os.getenv('CRAWL_REQUEST_DELAY', 0.5))

    # Konfigurasi Default PageRank
    PAGERANK_DEFAULT_DAMPING = float(os.getenv('PAGERANK_DEFAULT_DAMPING', 0.85))
    PAGERANK_DEFAULT_MAX_ITER = int(os.getenv('PAGERANK_DEFAULT_MAX_ITER', 100))
    PAGERANK_DEFAULT_TOL = float(os.getenv('PAGERANK_DEFAULT_TOL', 1e-6))


class DevelopmentConfig(Config):
    """Konfigurasi untuk fase development."""
    DEBUG = True


class ProductionConfig(Config):
    """Konfigurasi untuk fase production."""
    DEBUG = False


class TestingConfig(Config):
    """Konfigurasi untuk pengujian."""
    TESTING = True
    DEBUG = True
    SQLALCHEMY_DATABASE_URI = os.getenv('TEST_DATABASE_URI', 'sqlite:///:memory:')


config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'testing': TestingConfig,
    'default': DevelopmentConfig
}

