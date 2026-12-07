"""
Model SQLAlchemy untuk tabel pages.
"""
from datetime import datetime
from app.extensions import db


class Page(db.Model):
    __tablename__ = 'pages'
    __table_args__ = (
        db.UniqueConstraint('session_id', 'url_hash', name='unique_session_url'),
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    session_id = db.Column(db.BigInteger, db.ForeignKey('crawl_sessions.id', ondelete='CASCADE'), nullable=False)
    url = db.Column(db.String(2048), nullable=False)
    url_hash = db.Column(db.String(64), nullable=False)
    final_url = db.Column(db.String(2048), nullable=True)
    domain = db.Column(db.String(255), nullable=False, index=True)
    title = db.Column(db.Text, nullable=True)
    status_code = db.Column(db.Integer, nullable=True)
    content_type = db.Column(db.String(255), nullable=True)
    depth = db.Column(db.Integer, default=0)
    crawl_status = db.Column(
        db.Enum('pending', 'success', 'failed', 'skipped', name='page_status_enum'),
        default='pending',
        index=True
    )
    error_message = db.Column(db.Text, nullable=True)
    crawled_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    # Relasi dengan tabel links
    # outgoing_links: link yang berasal dari halaman ini (source_page_id = page.id)
    outgoing_links = db.relationship(
        'Link',
        foreign_keys='Link.source_page_id',
        backref='source_page',
        lazy='dynamic',
        cascade='all, delete-orphan'
    )

    # incoming_links: link yang mengarah ke halaman ini (target_page_id = page.id)
    incoming_links = db.relationship(
        'Link',
        foreign_keys='Link.target_page_id',
        backref='target_page',
        lazy='dynamic'
    )

    # Relasi dengan pagerank_results (1 halaman memiliki 1 pagerank result per sesi)
    pagerank_result = db.relationship(
        'PageRankResult',
        backref='page',
        uselist=False,
        cascade='all, delete-orphan'
    )

    def to_dict(self):
        """Konversi objek menjadi dictionary."""
        return {
            'id': self.id,
            'session_id': self.session_id,
            'url': self.url,
            'url_hash': self.url_hash,
            'final_url': self.final_url,
            'domain': self.domain,
            'title': self.title,
            'status_code': self.status_code,
            'content_type': self.content_type,
            'depth': self.depth,
            'crawl_status': self.crawl_status,
            'error_message': self.error_message,
            'crawled_at': self.crawled_at.strftime('%Y-%m-%d %H:%M:%S') if self.crawled_at else None,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }

    def __repr__(self):
        return f"<Page id={self.id} url='{self.url[:50]}' status='{self.crawl_status}'>"

