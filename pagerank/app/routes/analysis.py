"""
Route Blueprint untuk Analisis Properti Graf dan Unduhan Dataset.
Terintegrasi penuh dengan GraphBuilder dan GraphAnalysis NetworkX.
"""
import io
import csv
from flask import Blueprint, render_template, request, flash, redirect, url_for, Response
from app.extensions import db
from app.models import CrawlSession, Page, Link, PageRankResult
from app.graph.graph_builder import GraphBuilder
from app.graph.adjacency_matrix import AdjacencyMatrixBuilder
from app.graph.graph_analysis import GraphAnalysis
from app.services.pagerank_service import PageRankService

analysis_bp = Blueprint('analysis', __name__)


@analysis_bp.route('/analysis')
@analysis_bp.route('/analysis/graph')
def graph():
    """Halaman metrik analisis properti graf jaringan, distribusi derajat, dan per-node table."""
    session_id = request.args.get('session_id', type=int)
    sort_by = request.args.get('sort_by', 'in_degree').strip()

    sessions = CrawlSession.query.order_by(CrawlSession.id.desc()).all()

    current_session = None
    if session_id:
        current_session = db.session.get(CrawlSession, session_id)
    if not current_session and sessions:
        current_session = sessions[0]

    analysis = None
    has_analysis = False

    if current_session and current_session.total_crawled > 0:
        G = GraphBuilder.build_from_session(current_session.id)
        if G.number_of_nodes() > 0:
            analyzer = GraphAnalysis(G)
            analysis = analyzer.get_full_analysis()
            # Terapkan pengurutan tabel per-node
            analysis['nodes_table'] = analyzer.get_per_node_analysis(sort_by=sort_by)
            has_analysis = True

    return render_template(
        'analysis.html',
        sessions=sessions,
        current_session=current_session,
        analysis=analysis,
        has_analysis=has_analysis,
        current_sort=sort_by
    )


@analysis_bp.route('/download')
@analysis_bp.route('/analysis/download')
def download():
    """Halaman pusat pengunduhan dataset CSV."""
    session_id = request.args.get('session_id', type=int)
    sessions = CrawlSession.query.order_by(CrawlSession.id.desc()).all()

    current_session = None
    if session_id:
        current_session = db.session.get(CrawlSession, session_id)
    if not current_session and sessions:
        current_session = sessions[0]

    pagerank_available = False
    if current_session:
        pagerank_available = PageRankResult.query.filter_by(session_id=current_session.id).count() > 0

    return render_template(
        'download.html',
        sessions=sessions,
        current_session=current_session,
        pagerank_available=pagerank_available
    )


@analysis_bp.route('/download/<file_type>')
def download_file(file_type):
    """Handler unduhan file dataset CSV untuk sesi tertentu."""
    session_id = request.args.get('session_id', type=int)
    if not session_id:
        flash('Parameter session_id diperlukan untuk mengunduh dataset.', 'warning')
        return redirect(url_for('analysis.download'))

    session = db.session.get(CrawlSession, session_id)
    if not session:
        flash(f'Sesi crawling #{session_id} tidak ditemukan.', 'error')
        return redirect(url_for('analysis.download'))

    if file_type == 'pagerank':
        # Ekspor seluruh hasil PageRank sesi
        csv_data = PageRankService.export_csv(session_id, top_only=False)
        filename = f"pagerank_session_{session_id}.csv"
        return Response(
            csv_data,
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )

    elif file_type == 'top10':
        # Ekspor Top 10 Ranking sesi
        csv_data = PageRankService.export_csv(session_id, top_only=True)
        filename = f"top10_pagerank_session_{session_id}.csv"
        return Response(
            csv_data,
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )

    elif file_type == 'matrix':
        # Ekspor Adjacency Matrix
        G = GraphBuilder.build_from_session(session_id)
        matrix_builder = AdjacencyMatrixBuilder(G)
        csv_data = matrix_builder.to_csv()
        filename = f"adjacency_matrix_session_{session_id}.csv"
        return Response(
            csv_data,
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )

    elif file_type in ('crawling', 'pages'):
        # Ekspor Data Halaman
        pages = Page.query.filter_by(session_id=session_id).order_by(Page.id.asc()).all()
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(['ID', 'URL', 'Final URL', 'Domain', 'Title', 'Status Code', 'Depth', 'Crawl Status', 'Crawled At'])
        for p in pages:
            writer.writerow([
                p.id, p.url, p.final_url, p.domain, p.title, p.status_code, p.depth, p.crawl_status,
                p.crawled_at.strftime('%Y-%m-%d %H:%M:%S') if p.crawled_at else ''
            ])
        filename = f"pages_session_{session_id}.csv"
        return Response(
            out.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )

    elif file_type == 'links':
        # Ekspor Data Hyperlink
        links = Link.query.filter_by(session_id=session_id).order_by(Link.id.asc()).all()
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(['ID', 'Session ID', 'Source Page ID', 'Target Page ID', 'Target URL', 'Anchor Text', 'Created At'])
        for l in links:
            writer.writerow([
                l.id, l.session_id, l.source_page_id, l.target_page_id, l.target_url, l.anchor_text,
                l.created_at.strftime('%Y-%m-%d %H:%M:%S') if l.created_at else ''
            ])
        filename = f"links_session_{session_id}.csv"
        return Response(
            out.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )

    else:
        flash(f"Jenis file '{file_type}' tidak dikenali.", 'error')
        return redirect(url_for('analysis.download', session_id=session_id))
