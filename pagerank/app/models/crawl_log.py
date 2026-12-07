"""
Model SQLAlchemy untuk tabel crawl_logs.
"""
from datetime import datetime
from app.extensions import db


class CrawlLog(db.Model):
    __tablename__ = 'crawl_logs'

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    session_id = db.Column(db.BigInteger, db.ForeignKey('crawl_sessions.id', ondelete='CASCADE'), nullable=False, index=True)
    page_url = db.Column(db.String(2048), nullable=True)
    log_level = db.Column(
        db.Enum('INFO', 'WARNING', 'ERROR', name='log_level_enum'),
        default='INFO'
    )
    message = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        """Konversi objek menjadi dictionary."""
        return {
            'id': self.id,
            'session_id': self.session_id,
            'page_url': self.page_url,
            'log_level': self.log_level,
            'message': self.message,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }

    def __repr__(self):
        return f"<CrawlLog id={self.id} level='{self.log_level}' msg='{self.message[:30]}'>"

