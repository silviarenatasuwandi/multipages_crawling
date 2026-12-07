"""
Model SQLAlchemy untuk tabel links.
"""
from datetime import datetime
from app.extensions import db


class Link(db.Model):
    __tablename__ = 'links'
    __table_args__ = (
        db.UniqueConstraint('session_id', 'source_page_id', 'target_url_hash', name='unique_page_link'),
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    session_id = db.Column(db.BigInteger, db.ForeignKey('crawl_sessions.id', ondelete='CASCADE'), nullable=False, index=True)
    source_page_id = db.Column(db.BigInteger, db.ForeignKey('pages.id', ondelete='CASCADE'), nullable=False, index=True)
    target_url = db.Column(db.String(2048), nullable=False)
    target_url_hash = db.Column(db.String(64), nullable=False)
    target_page_id = db.Column(db.BigInteger, db.ForeignKey('pages.id', ondelete='SET NULL'), nullable=True, index=True)
    anchor_text = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        """Konversi objek menjadi dictionary."""
        return {
            'id': self.id,
            'session_id': self.session_id,
            'source_page_id': self.source_page_id,
            'target_url': self.target_url,
            'target_url_hash': self.target_url_hash,
            'target_page_id': self.target_page_id,
            'anchor_text': self.anchor_text,
            'created_at': self.created_at.strftime('%Y-%m-%d %H:%M:%S') if self.created_at else None
        }

    def __repr__(self):
        return f"<Link id={self.id} source_page_id={self.source_page_id} target_page_id={self.target_page_id}>"

