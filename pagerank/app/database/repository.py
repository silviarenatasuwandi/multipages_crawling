"""
Repository dasar untuk operasi database aplikasi PPW-PageRank.
Menyediakan abstraksi operasi CRUD dan query transaksi database.
"""
import logging
from datetime import datetime
from app.extensions import db
from app.models.crawl_session import CrawlSession
from app.models.page import Page
from app.models.link import Link
from app.models.pagerank_result import PageRankResult
from app.models.crawl_log import CrawlLog

logger = logging.getLogger(__name__)


class BaseRepository:
    """Kelas dasar repository dengan helper commit dan rollback."""

    @staticmethod
    def commit():
        try:
            db.session.commit()
            return True
        except Exception as e:
            db.session.rollback()
            logger.error(f"Database commit error: {e}", exc_info=True)
            raise

    @staticmethod
    def rollback():
        db.session.rollback()


class SessionRepository(BaseRepository):
    """Operasi database untuk sesi crawling."""

    @staticmethod
    def create_session(start_url: str, max_pages: int = 300) -> CrawlSession:
        session = CrawlSession(
            start_url=start_url,
            max_pages=max_pages,
            total_discovered=1,
            total_crawled=0,
            total_failed=0,
            status='pending',
            created_at=datetime.utcnow()
        )
        db.session.add(session)
        SessionRepository.commit()
        return session

    @staticmethod
    def get_by_id(session_id: int) -> CrawlSession:
        return db.session.get(CrawlSession, session_id)

    @staticmethod
    def get_latest_session() -> CrawlSession:
        return CrawlSession.query.order_by(CrawlSession.id.desc()).first()

    @staticmethod
    def list_all_sessions(limit: int = 50):
        return CrawlSession.query.order_by(CrawlSession.id.desc()).limit(limit).all()

    @staticmethod
    def update_status(session_id: int, status: str, started_at=None, finished_at=None):
        session = SessionRepository.get_by_id(session_id)
        if session:
            session.status = status
            if started_at:
                session.started_at = started_at
            if finished_at:
                session.finished_at = finished_at
            SessionRepository.commit()
        return session

    @staticmethod
    def update_counts(session_id: int, total_discovered: int, total_crawled: int, total_failed: int):
        session = SessionRepository.get_by_id(session_id)
        if session:
            session.total_discovered = total_discovered
            session.total_crawled = total_crawled
            session.total_failed = total_failed
            SessionRepository.commit()
        return session


class PageRepository(BaseRepository):
    """Operasi database untuk halaman website."""

    @staticmethod
    def get_by_id(page_id: int) -> Page:
        return db.session.get(Page, page_id)

    @staticmethod
    def get_by_hash(session_id: int, url_hash: str) -> Page:
        return Page.query.filter_by(session_id=session_id, url_hash=url_hash).first()

    @staticmethod
    def get_successful_pages(session_id: int):
        return Page.query.filter_by(session_id=session_id, crawl_status='success').all()

    @staticmethod
    def count_pages_by_status(session_id: int):
        from sqlalchemy import func
        results = db.session.query(
            Page.crawl_status, func.count(Page.id)
        ).filter(Page.session_id == session_id).group_by(Page.crawl_status).all()
        return dict(results)


class LinkRepository(BaseRepository):
    """Operasi database untuk hyperlink antarhalaman."""

    @staticmethod
    def get_links_by_session(session_id: int):
        return Link.query.filter_by(session_id=session_id).all()

    @staticmethod
    def get_resolved_links_by_session(session_id: int):
        """Mengambil hyperlink yang target_page_id-nya sudah terhubung ke halaman sukses."""
        return Link.query.filter(
            Link.session_id == session_id,
            Link.target_page_id.isnot(None)
        ).all()


class PageRankRepository(BaseRepository):
    """Operasi database untuk hasil perankingan PageRank."""

    @staticmethod
    def get_top_rankings(session_id: int, limit: int = 10):
        return PageRankResult.query.filter_by(session_id=session_id)\
            .order_by(PageRankResult.ranking_position.asc())\
            .limit(limit).all()

    @staticmethod
    def get_all_by_session(session_id: int):
        return PageRankResult.query.filter_by(session_id=session_id)\
            .order_by(PageRankResult.ranking_position.asc()).all()


class LogRepository(BaseRepository):
    """Operasi database untuk crawl logs."""

    @staticmethod
    def log(session_id: int, message: str, level: str = 'INFO', page_url: str = None):
        log_entry = CrawlLog(
            session_id=session_id,
            page_url=page_url,
            log_level=level,
            message=message,
            created_at=datetime.utcnow()
        )
        db.session.add(log_entry)
        LogRepository.commit()
        return log_entry

    @staticmethod
    def get_logs_by_session(session_id: int, limit: int = 100):
        return CrawlLog.query.filter_by(session_id=session_id)\
            .order_by(CrawlLog.id.desc()).limit(limit).all()

