"""
Model SQLAlchemy untuk tabel pagerank_results.
"""
from datetime import datetime
from app.extensions import db


class PageRankResult(db.Model):
    __tablename__ = 'pagerank_results'
    __table_args__ = (
        db.UniqueConstraint('session_id', 'page_id', name='unique_session_page'),
        db.Index('idx_pagerank_ranking', 'session_id', 'ranking_position'),
    )

    id = db.Column(db.BigInteger, primary_key=True, autoincrement=True)
    session_id = db.Column(db.BigInteger, db.ForeignKey('crawl_sessions.id', ondelete='CASCADE'), nullable=False)
    page_id = db.Column(db.BigInteger, db.ForeignKey('pages.id', ondelete='CASCADE'), nullable=False, index=True)
    pagerank_score = db.Column(db.Float, nullable=False, default=0.0)
    ranking_position = db.Column(db.Integer, nullable=True)
    damping_factor = db.Column(db.Float, default=0.85)
    iterations = db.Column(db.Integer, nullable=True)
    calculated_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self):
        """Konversi objek menjadi dictionary."""
        return {
            'id': self.id,
            'session_id': self.session_id,
            'page_id': self.page_id,
            'pagerank_score': self.pagerank_score,
            'ranking_position': self.ranking_position,
            'damping_factor': self.damping_factor,
            'iterations': self.iterations,
            'calculated_at': self.calculated_at.strftime('%Y-%m-%d %H:%M:%S') if self.calculated_at else None
        }

    def __repr__(self):
        return f"<PageRankResult id={self.id} rank={self.ranking_position} score={self.pagerank_score:.6f}>"

