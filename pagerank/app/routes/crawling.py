"""
Route Blueprint untuk Konfigurasi dan Pemantauan Web Crawling.
Terintegrasi penuh dengan CrawlingService dan CrawlerEngine BFS.
"""
from urllib.parse import urlparse
from flask import Blueprint, render_template, request, flash, redirect, url_for
from app.models import CrawlSession
from app.services.crawling_service import CrawlingService

crawling_bp = Blueprint('crawling', __name__)


@crawling_bp.route('/crawling')
def index():
    """Halaman antarmuka konfigurasi web crawling dan pemantauan hasil riil."""
    session_id = request.args.get('session_id', type=int)
    sessions = CrawlSession.query.order_by(CrawlSession.id.desc()).all()

    session_data = None
    if session_id:
        session_data = CrawlingService.get_session_summary(session_id)
    if not session_data and sessions:
        session_data = CrawlingService.get_session_summary(sessions[0].id)

    active_session = session_data['session'] if session_data else None
    logs = session_data['logs'] if session_data else []
    total_links = session_data['total_links'] if session_data else 0

    return render_template(
        'crawling.html',
        sessions=sessions,
        active_session=active_session,
        logs=logs,
        total_links=total_links
    )


@crawling_bp.route('/crawling/start', methods=['POST'])
def start():
    """
    Menjalankan proses web crawling menggunakan algoritma Breadth-First Search (BFS).
    Menyimpan halaman, hyperlink, dan log aktivitas secara sinkron ke MySQL.
    """
    start_url = request.form.get('start_url', '').strip()
    max_pages_str = request.form.get('max_pages', '300').strip()

    # 1. Validasi URL
    if not start_url:
        flash('URL awal crawling tidak boleh kosong.', 'error')
        return redirect(url_for('crawling.index'))

    parsed_url = urlparse(start_url)
    if parsed_url.scheme not in ('http', 'https') or not parsed_url.netloc:
        flash('Format URL tidak valid. Harap gunakan protokol http:// atau https://', 'error')
        return redirect(url_for('crawling.index'))

    # 2. Validasi Batas Halaman (1 - 300)
    try:
        max_pages = int(max_pages_str)
        if max_pages < 1 or max_pages > 300:
            flash('Maksimal halaman unik harus berada di antara 1 hingga 300 halaman.', 'error')
            return redirect(url_for('crawling.index'))
    except ValueError:
        flash('Maksimal halaman harus berupa angka bulat positif.', 'error')
        return redirect(url_for('crawling.index'))

    # 3. Jalankan Crawling via CrawlingService
    try:
        result = CrawlingService.start_crawl(
            start_url=start_url,
            max_pages=max_pages
        )

        flash(
            f"Proses crawling Sesi #{result['session_id']} selesai! "
            f"Berhasil: {result['total_crawled']} halaman HTML, "
            f"Gagal: {result['total_failed']} halaman, "
            f"Total Ditemukan: {result['total_discovered']} URL.",
            'success' if result['total_crawled'] > 0 else 'warning'
        )
        return redirect(url_for('crawling.index', session_id=result['session_id']))

    except Exception as e:
        flash(f"Terjadi kesalahan saat menjalankan crawling: {str(e)}", 'error')
        return redirect(url_for('crawling.index'))
