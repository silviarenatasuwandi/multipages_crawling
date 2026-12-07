"""
Route Blueprint untuk Analisis PageRank dan Top 10 Ranking.
Terintegrasi penuh dengan GraphBuilder dan PageRankService.
"""
import logging
from flask import Blueprint, render_template, request, flash, redirect, url_for
from app.extensions import db
from app.models import CrawlSession, Page, PageRankResult
from app.services.pagerank_service import PageRankService

logger = logging.getLogger(__name__)

pagerank_bp = Blueprint('pagerank', __name__)


@pagerank_bp.route('/pagerank')
def index():
    """Halaman konfigurasi PageRank, ringkasan statistik, chart visualisasi, dan tabel ranking."""
    session_id = request.args.get('session_id', type=int)
    sort_by = request.args.get('sort_by', 'ranking').strip()

    sessions = CrawlSession.query.order_by(CrawlSession.id.desc()).all()

    current_session = None
    if session_id:
        current_session = db.session.get(CrawlSession, session_id)
    if not current_session and sessions:
        current_session = sessions[0]

    stats = None
    pagerank_results = []

    if current_session:
        stats = PageRankService.get_statistics(current_session.id)

        # Query hasil ranking dengan opsi pengurutan
        query = PageRankResult.query.filter_by(session_id=current_session.id)\
            .join(Page, PageRankResult.page_id == Page.id)

        if sort_by == 'score_desc' or sort_by == 'ranking':
            query = query.order_by(PageRankResult.ranking_position.asc())
        elif sort_by == 'score_asc':
            query = query.order_by(PageRankResult.pagerank_score.asc())
        elif sort_by == 'url':
            query = query.order_by(Page.url.asc())
        elif sort_by == 'title':
            query = query.order_by(Page.title.asc())
        else:
            query = query.order_by(PageRankResult.ranking_position.asc())

        pagerank_results = query.all()

    return render_template(
        'pagerank.html',
        sessions=sessions,
        current_session=current_session,
        pagerank_results=pagerank_results,
        stats=stats,
        current_sort=sort_by
    )


@pagerank_bp.route('/pagerank/calculate', methods=['POST'])
def calculate():
    """
    Menjalankan komputasi algoritma PageRank menggunakan PageRankService
    dan menyimpan hasilnya secara persisten ke database MySQL.
    """
    session_id = request.form.get('session_id', type=int)
    damping_factor_str = request.form.get('damping_factor', '0.85').strip()
    max_iter_str = request.form.get('max_iterations', '100').strip()
    tolerance_str = request.form.get('tolerance', '0.000001').strip()

    if not session_id:
        flash('Silakan pilih sesi crawling yang valid terlebih dahulu.', 'error')
        return redirect(url_for('pagerank.index'))

    # Validasi Damping Factor
    try:
        damping = float(damping_factor_str)
        if damping <= 0.0 or damping >= 1.0:
            flash('Damping factor harus bernilai pecahan antara 0 dan 1 (contoh: 0.85).', 'error')
            return redirect(url_for('pagerank.index', session_id=session_id))
    except ValueError:
        flash('Damping factor harus berupa angka desimal valid.', 'error')
        return redirect(url_for('pagerank.index', session_id=session_id))

    # Validasi Max Iterations
    try:
        max_iter = int(max_iter_str)
        if max_iter < 1:
            flash('Maksimal iterasi harus bernilai minimal 1.', 'error')
            return redirect(url_for('pagerank.index', session_id=session_id))
    except ValueError:
        flash('Maksimal iterasi harus berupa angka bulat positif.', 'error')
        return redirect(url_for('pagerank.index', session_id=session_id))

    # Validasi Tolerance
    try:
        tolerance = float(tolerance_str)
        if tolerance <= 0.0:
            flash('Toleransi konvergensi harus bernilai lebih besar dari 0.', 'error')
            return redirect(url_for('pagerank.index', session_id=session_id))
    except ValueError:
        flash('Toleransi konvergensi harus berupa angka desimal valid (contoh: 0.000001).', 'error')
        return redirect(url_for('pagerank.index', session_id=session_id))

    # Eksekusi Algoritma PageRank dan Penyimpanan Database
    try:
        res = PageRankService.calculate_and_save(
            session_id=session_id,
            alpha=damping,
            max_iter=max_iter,
            tol=tolerance
        )

        status_conv = "Konvergen" if res['converged'] else "Batas Maksimal Iterasi Tercapai"
        flash(
            f"Perhitungan PageRank Sesi #{session_id} berhasil diselesaikan! "
            f"Total {res['total_saved']} halaman diranking dalam {res['actual_iterations']} iterasi "
            f"(Status: {status_conv}, Error Akhir: {res['final_error']:.2e}, Sum PR: {res['sum_scores']:.4f}).",
            'success'
        )

    except ValueError as ve:
        flash(f"Peringatan: {str(ve)}", 'warning')
    except Exception as e:
        logger.error(f"Kesalahan saat menjalankan PageRank untuk Sesi #{session_id}: {e}", exc_info=True)
        flash(f"Gagal menghitung PageRank: {str(e)}", 'error')

    return redirect(url_for('pagerank.index', session_id=session_id))


@pagerank_bp.route('/pagerank/top10')
@pagerank_bp.route('/top10')
def top10():
    """Halaman Leaderboard Top 10 Halaman dengan PageRank Tertinggi."""
    session_id = request.args.get('session_id', type=int)
    sessions = CrawlSession.query.order_by(CrawlSession.id.desc()).all()

    current_session = None
    if session_id:
        current_session = db.session.get(CrawlSession, session_id)
    if not current_session and sessions:
        current_session = sessions[0]

    top10_results = []
    if current_session:
        top10_results = PageRankService.get_top10(current_session.id)

    return render_template(
        'top10.html',
        sessions=sessions,
        current_session=current_session,
        top10_results=top10_results
    )
