"""
Route Blueprint untuk Menampilkan dan Mencari Data Halaman Website.
"""
from flask import Blueprint, render_template, request
from sqlalchemy import or_
from app.models import Page, CrawlSession

pages_bp = Blueprint('pages', __name__)


@pages_bp.route('/pages')
def index():
    """Daftar halaman yang berhasil di-crawl dengan pencarian, filter, dan pagination."""
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 15, type=int)
    search_query = request.args.get('q', '').strip()
    status_filter = request.args.get('status', '').strip()
    session_id = request.args.get('session_id', type=int)

    # Buat query dasar
    query = Page.query

    # Filter berdasarkan Sesi
    if session_id:
        query = query.filter(Page.session_id == session_id)

    # Filter berdasarkan Status Crawling
    if status_filter:
        query = query.filter(Page.crawl_status == status_filter)

    # Filter Pencarian (URL, Judul, Domain)
    if search_query:
        query = query.filter(
            or_(
                Page.url.ilike(f"%{search_query}%"),
                Page.title.ilike(f"%{search_query}%"),
                Page.domain.ilike(f"%{search_query}%")
            )
        )

    # Urutkan berdasarkan ID
    query = query.order_by(Page.id.asc())

    # Eksekusi pagination
    total_count = query.count()
    pagination = query.paginate(page=page, per_page=per_page, error_out=False)
    pages = pagination.items

    # Ambil seluruh sesi untuk dropdown filter
    sessions = CrawlSession.query.order_by(CrawlSession.id.desc()).all()

    return render_template(
        'pages.html',
        pages=pages,
        pagination=pagination,
        total_count=total_count,
        sessions=sessions,
        search_query=search_query,
        current_status=status_filter,
        current_session_id=session_id
    )

