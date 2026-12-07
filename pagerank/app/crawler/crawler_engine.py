"""
Modul Mesin Web Crawler Berbasis Breadth-First Search (BFS) untuk PPW-PageRank.
Menjalankan crawling rekursif antrean FIFO, menyimpan halaman dan hyperlink ke MySQL,
serta mematuhi kuota maksimal halaman dan aturan keamanan.
"""
import logging
from collections import deque
from datetime import datetime
from sqlalchemy import text
from app.extensions import db
from app.models import CrawlSession, Page, Link, CrawlLog
from app.crawler.url_normalizer import normalize_url, get_url_hash, get_domain
from app.crawler.fetcher import Fetcher
from app.crawler.extractor import Extractor

logger = logging.getLogger(__name__)


class CrawlerEngine:
    """Mesin Crawler BFS yang terintegrasi dengan database MySQL."""

    def __init__(self, session_id: int, start_url: str, max_pages: int = 300,
                 timeout: int = 10, delay: float = 0.5, check_robots: bool = True):
        self.session_id = session_id
        self.start_url = normalize_url(start_url)
        self.max_pages = min(max(1, max_pages), 300)
        self.fetcher = Fetcher(timeout=timeout, delay=delay, check_robots=check_robots)
        self.extractor = Extractor()

        # Antrean BFS: menyimpan tuple (url, depth)
        self.queue = deque()
        # Set hash untuk mencegah pemrosesan ulang URL di dalam sesi yang sama
        self.visited_hashes = set()

        # Counter statistik
        self.total_discovered = 0
        self.total_crawled = 0
        self.total_failed = 0

    def log(self, message: str, level: str = 'INFO', page_url: str = None):
        """Mencatat log proses ke tabel crawl_logs dan konsol aplikasi."""
        try:
            log_entry = CrawlLog(
                session_id=self.session_id,
                page_url=page_url[:2048] if page_url else None,
                log_level=level,
                message=message,
                created_at=datetime.utcnow()
            )
            db.session.add(log_entry)
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            logger.error(f"Gagal mencatat crawl_log: {e}")

        log_fn = getattr(logger, level.lower(), logger.info)
        log_fn(f"[Session #{self.session_id}] {message}")

    def run(self) -> dict:
        """
        Menjalankan proses crawling rekursif BFS.
        
        Returns:
            dict: Ringkasan hasil crawling (session_id, crawled, failed, discovered, status).
        """
        # Perbarui status sesi menjadi 'running'
        session = db.session.get(CrawlSession, self.session_id)
        if not session:
            raise ValueError(f"CrawlSession dengan id={self.session_id} tidak ditemukan.")

        session.status = 'running'
        session.started_at = datetime.utcnow()
        db.session.commit()

        start_hash = get_url_hash(self.start_url)
        if not self.start_url or not start_hash:
            self.log(f"URL awal tidak valid: {self.start_url}", level='ERROR')
            session.status = 'failed'
            session.finished_at = datetime.utcnow()
            db.session.commit()
            return {'status': 'failed', 'error': 'Invalid start URL'}

        # Masukkan seed URL ke antrean BFS
        self.queue.append((self.start_url, 0))
        self.visited_hashes.add(start_hash)
        self.total_discovered = 1

        self.log(
            f"Memulai sesi crawling BFS: Target='{self.start_url}', Batas Maksimal={self.max_pages} halaman.",
            level='INFO',
            page_url=self.start_url
        )

        try:
            while self.queue and self.total_crawled < self.max_pages:
                current_url, depth = self.queue.popleft()
                current_hash = get_url_hash(current_url)

                self.log(
                    f"Mengambil halaman (depth={depth}, kuota={self.total_crawled}/{self.max_pages}): {current_url}",
                    level='INFO',
                    page_url=current_url
                )

                # Ambil halaman menggunakan Fetcher
                fetch_res = self.fetcher.fetch(current_url)

                if fetch_res.success:
                    # Ekstraksi konten (judul dan hyperlink)
                    content = self.extractor.extract(fetch_res.html, fetch_res.final_url or current_url)

                    # Simpan informasi halaman ke tabel `pages`
                    try:
                        page_record = Page(
                            session_id=self.session_id,
                            url=current_url[:2048],
                            url_hash=current_hash,
                            final_url=fetch_res.final_url[:2048] if fetch_res.final_url else None,
                            domain=get_domain(fetch_res.final_url or current_url)[:255],
                            title=content.title,
                            status_code=fetch_res.status_code,
                            content_type=fetch_res.content_type[:255] if fetch_res.content_type else None,
                            depth=depth,
                            crawl_status='success',
                            error_message=None,
                            crawled_at=datetime.utcnow()
                        )
                        db.session.add(page_record)
                        db.session.commit()
                        self.total_crawled += 1

                        self.log(
                            f"Sukses meng-crawl [{self.total_crawled}/{self.max_pages}]: '{content.title or current_url}' "
                            f"(Ditemukan {len(content.links)} hyperlink)",
                            level='INFO',
                            page_url=current_url
                        )

                        # Simpan seluruh hyperlink yang ditemukan
                        for link_item in content.links:
                            target_url = link_item.target_url
                            target_hash = link_item.target_url_hash

                            # Cari apakah target page sudah ada di sesi ini
                            existing_target = Page.query.filter_by(
                                session_id=self.session_id,
                                url_hash=target_hash,
                                crawl_status='success'
                            ).first()
                            target_page_id = existing_target.id if existing_target else None

                            # Simpan record ke tabel `links`
                            try:
                                link_record = Link(
                                    session_id=self.session_id,
                                    source_page_id=page_record.id,
                                    target_url=target_url[:2048],
                                    target_url_hash=target_hash,
                                    target_page_id=target_page_id,
                                    anchor_text=link_item.anchor_text,
                                    created_at=datetime.utcnow()
                                )
                                db.session.add(link_record)
                                db.session.commit()
                            except Exception as link_err:
                                db.session.rollback()
                                # Abaikan jika terjadi duplikasi link unik (unique_page_link constraint)

                            # Masukkan target URL baru ke antrean BFS jika belum pernah dikunjungi
                            if target_hash not in self.visited_hashes:
                                self.visited_hashes.add(target_hash)
                                self.total_discovered += 1
                                self.queue.append((target_url, depth + 1))

                    except Exception as page_err:
                        db.session.rollback()
                        self.log(f"Gagal menyimpan data halaman ke database: {page_err}", level='ERROR', page_url=current_url)

                else:
                    # Penanganan halaman gagal
                    self.total_failed += 1
                    status_type = 'skipped' if (fetch_res.content_type and 'html' not in fetch_res.content_type) else 'failed'

                    try:
                        failed_page = Page(
                            session_id=self.session_id,
                            url=current_url[:2048],
                            url_hash=current_hash,
                            final_url=fetch_res.final_url[:2048] if fetch_res.final_url else None,
                            domain=get_domain(current_url)[:255],
                            title=None,
                            status_code=fetch_res.status_code,
                            content_type=fetch_res.content_type[:255] if fetch_res.content_type else None,
                            depth=depth,
                            crawl_status=status_type,
                            error_message=fetch_res.error_message,
                            crawled_at=datetime.utcnow()
                        )
                        db.session.add(failed_page)
                        db.session.commit()
                    except Exception:
                        db.session.rollback()

                    self.log(
                        f"Gagal meng-crawl {current_url}: {fetch_res.error_message}",
                        level='WARNING',
                        page_url=current_url
                    )

                # Update statistik sementara pada sesi
                session.total_discovered = self.total_discovered
                session.total_crawled = self.total_crawled
                session.total_failed = self.total_failed
                db.session.commit()

            # Selesai: perbarui target_page_id untuk link yang targetnya baru ter-crawl belakangan
            self._resolve_remaining_links()

            # Perbarui status akhir sesi
            session.status = 'completed' if self.total_crawled > 0 else 'failed'
            session.finished_at = datetime.utcnow()
            session.total_discovered = self.total_discovered
            session.total_crawled = self.total_crawled
            session.total_failed = self.total_failed
            db.session.commit()

            self.log(
                f"Sesi crawling #{self.session_id} selesai. Berhasil: {self.total_crawled}, "
                f"Gagal: {self.total_failed}, Total Ditemukan: {self.total_discovered}",
                level='INFO'
            )

        except Exception as e:
            db.session.rollback()
            session.status = 'failed'
            session.finished_at = datetime.utcnow()
            db.session.commit()
            self.log(f"Sesi crawling #{self.session_id} terhenti akibat error sistem: {e}", level='ERROR')
            raise

        return {
            'session_id': self.session_id,
            'status': session.status,
            'total_crawled': self.total_crawled,
            'total_failed': self.total_failed,
            'total_discovered': self.total_discovered
        }

    def _resolve_remaining_links(self):
        """
        Menghubungkan target_page_id pada tabel `links` yang targetnya berhasil di-crawl
        setelah link tersebut disimpan.
        """
        try:
            update_sql = text("""
                UPDATE links l
                JOIN pages p ON l.session_id = p.session_id AND l.target_url_hash = p.url_hash
                SET l.target_page_id = p.id
                WHERE l.session_id = :session_id 
                  AND l.target_page_id IS NULL 
                  AND p.crawl_status = 'success'
            """)
            db.session.execute(update_sql, {'session_id': self.session_id})
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            logger.warning(f"Gagal menyelesaikan resolusi link: {e}")

