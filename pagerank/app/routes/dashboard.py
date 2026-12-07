"""
Route Blueprint untuk Dashboard Utama PPW-PageRank.
"""
from flask import Blueprint, render_template
from sqlalchemy import func
from app.extensions import db
from app.models import CrawlSession, Page, Link, PageRankResult

dashboard_bp = Blueprint('dashboard', __name__)


@dashboard_bp.route('/')
@dashboard_bp.route('/dashboard')
def index():
    """Halaman dashboard utama yang menampilkan statistik global dan ringkasan sesi."""
    # 1. Hitung statistik utama dari database MySQL
    total_sessions = CrawlSession.query.count()

    # Total halaman ditemukan (akumulasi dari sesi atau count)
    total_discovered_sum = db.session.query(
        func.coalesce(func.sum(CrawlSession.total_discovered), 0)
    ).scalar() or 0

    total_crawled = Page.query.filter_by(crawl_status='success').count()
    total_failed = Page.query.filter_by(crawl_status='failed').count()
    total_links = Link.query.count()
    total_pagerank = PageRankResult.query.count()

    stats = {
        'total_sessions': total_sessions,
        'total_discovered': int(total_discovered_sum),
        'total_crawled': total_crawled,
        'total_failed': total_failed,
        'total_links': total_links,
        'total_pagerank': total_pagerank
    }

    # 2. Informasi sesi terakhir
    latest_session = CrawlSession.query.order_by(CrawlSession.id.desc()).first()

    # 3. Ringkasan Top 5 PageRank
    top5_pagerank = []
    if latest_session:
        top5_pagerank = PageRankResult.query.filter_by(session_id=latest_session.id)\
            .order_by(PageRankResult.ranking_position.asc())\
            .limit(5).all()
    if not top5_pagerank:
        top5_pagerank = PageRankResult.query.order_by(PageRankResult.ranking_position.asc()).limit(5).all()

    return render_template(
        'dashboard.html',
        stats=stats,
        latest_session=latest_session,
        top5_pagerank=top5_pagerank
    )

