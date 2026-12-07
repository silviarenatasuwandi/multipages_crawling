"""
Model SQLAlchemy untuk tabel crawl_sessions.
"""
from datetime import datetime
from app.extensions import db


class CrawlSession(db.Model):
    __tablename__ = 'crawl_sessions'

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    start_url = db.Column(db.String(2048), nullable=False)
    max_pages = db.Column(db.Integer, nullable=False, default=300)
    total_discovered = db.Column(db.Integer, default=0)
    total_crawled = db.Column(db.Integer, default=0)
    total_failed = db.Column(db.Integer, default=0)
    status = db.Column(
        db.Enum('pending', 'running', 'completed', 'failed', 'cancelled', name='session_status_enum'),
        default='pending'
    )
    started_at = db.Column(db.DateTime, nullable=True)
    finished_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relasi dengan tabel lain
    pages = db.relationship('Page', backref='session', lazy='dynamic', cascade='all, delete-orphan')
    links = db.relationship('Link', backref='session', lazy='dynamic', cascade='all, delete-orphan')
    pagerank_results = db.relationship('PageRankResult', backref='session', lazy='dynamic', cascade='all, delete-orphan')
    logs = db.relationship('CrawlLog', backref='session', lazy='dynamic', cascade='all, delete-orphan')

    @property
    def duration_display(self):
        """Format durasi eksekusi sesi (misal: 15 detik, 2m 30s)."""
        if not self.started_at or not self.finished_at:
            return "-"
        total_sec = max(0, int((self.finished_at - self.started_at).total_seconds()))
        if total_sec < 60:
            return f"{total_sec} detik"
        mins = total_sec // 60
        secs = total_sec % 60
        return f"{mins} m {secs} d"

    def to_dict(self):
        """Konversi objek menjadi dictionary."""
        return {
            'id': self.id,
            'start_url': self.start_url,
            'max_pages': self.max_pages,
            'total_discovered': self.total_discovered,
            'total_crawled': self.total_crawled,
            'total_failed': self.total_failed,
            'status': self.status,
            'started_at': self.started_at.strftime('%Y-%m-%d %H:%M:%S') if self.started_at else None,
            'finished_at': self.finished_at.strftime('%Y-%m-%d %H:%M:%S') if self.finished_at else None,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None,
            'duration_seconds': (
                (self.finished_at - self.started_at).total_seconds()
                if self.finished_at and self.started_at else None
            )
        }

    def __repr__(self):
        return f"<CrawlSession id={self.id} status='{self.status}' crawled={self.total_crawled}/{self.max_pages}>"

