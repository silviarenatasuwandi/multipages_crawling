"""
Service Layer untuk Pengelolaan dan Orkestran Sesi Web Crawling.
Menghubungkan Route Flask dengan Crawler Engine dan Database Repository.
"""
import logging
from app.extensions import db
from app.models import CrawlSession, CrawlLog, Page, Link
from app.database.repository import SessionRepository, LogRepository
from app.crawler.crawler_engine import CrawlerEngine
from app.crawler.url_normalizer import normalize_url

logger = logging.getLogger(__name__)


class CrawlingService:
    """Service untuk menjalankan dan mengelola siklus hidup sesi crawling."""

    @staticmethod
    def start_crawl(start_url: str, max_pages: int = 300,
                    timeout: int = 10, delay: float = 0.5,
                    check_robots: bool = True) -> dict:
        """
        Membuat sesi crawling baru di MySQL dan menjalankan CrawlerEngine BFS.
        
        Args:
            start_url (str): URL awal crawling.
            max_pages (int): Batas maksimal halaman unik yang sukses di-crawl.
            timeout (int): Timeout request HTTP (detik).
            delay (float): Jeda antar request (detik).
            check_robots (bool): Apakah memeriksa robots.txt.
            
        Returns:
            dict: Ringkasan hasil crawling.
        """
        # Normalisasi URL awal
        normalized_url = normalize_url(start_url)
        if not normalized_url:
            raise ValueError(f"URL awal '{start_url}' tidak valid atau skema bukan HTTP/HTTPS.")

        # Batasi max_pages antara 1 dan 300
        max_pages = min(max(1, int(max_pages)), 300)

        # 1. Buat record Sesi Baru di tabel `crawl_sessions`
        session = SessionRepository.create_session(
            start_url=normalized_url,
            max_pages=max_pages
        )

        logger.info(f"Sesi crawling #{session.id} dibuat. Target: {normalized_url}, Max: {max_pages}")

        # 2. Inisialisasi dan Jalankan Engine Crawler
        engine = CrawlerEngine(
            session_id=session.id,
            start_url=normalized_url,
            max_pages=max_pages,
            timeout=timeout,
            delay=delay,
            check_robots=check_robots
        )

        result = engine.run()
        return result

    @staticmethod
    def get_session_summary(session_id: int) -> dict:
        """Mengambil ringkasan detail suatu sesi crawling."""
        session = db.session.get(CrawlSession, session_id)
        if not session:
            return None

        total_links = Link.query.filter_by(session_id=session_id).count()
        logs = CrawlLog.query.filter_by(session_id=session_id)\
            .order_by(CrawlLog.id.asc()).limit(100).all()

        return {
            'session': session,
            'total_links': total_links,
            'logs': logs
        }

    @staticmethod
    def get_latest_session_data() -> dict:
        """Mengambil data sesi terbaru beserta statistik dan lognya."""
        latest_session = CrawlSession.query.order_by(CrawlSession.id.desc()).first()
        if not latest_session:
            return {
                'session': None,
                'total_links': 0,
                'logs': []
            }

        return CrawlingService.get_session_summary(latest_session.id)

