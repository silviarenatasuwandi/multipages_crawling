"""
Route Blueprint untuk Visualisasi Graf Interaktif dan Adjacency Matrix.
Terintegrasi dengan NetworkX, NumPy, Pandas, dan PyVis.
"""
from flask import Blueprint, render_template, request, flash, redirect, url_for, Response
from app.extensions import db
from app.models import CrawlSession
from app.graph.graph_builder import GraphBuilder
from app.graph.adjacency_matrix import AdjacencyMatrixBuilder
from app.graph.graph_visualization import GraphVisualizer

graph_bp = Blueprint('graph', __name__)


@graph_bp.route('/graph')
def index():
    """Halaman visualisasi graf berarah interaktif PyVis dengan pencarian dan inspeksi node."""
    session_id = request.args.get('session_id', type=int)
    sessions = CrawlSession.query.order_by(CrawlSession.id.desc()).all()

    current_session = None
    if session_id:
        current_session = db.session.get(CrawlSession, session_id)
    if not current_session and sessions:
        current_session = sessions[0]

    stats = None
    nodes_detail = {}
    has_graph = False

    if current_session and current_session.total_crawled > 0:
        G = GraphBuilder.build_from_session(current_session.id)
        if G.number_of_nodes() > 0:
            stats = GraphBuilder.get_graph_statistics(G)
            nodes_detail = GraphVisualizer.get_nodes_detail_map(G)
            has_graph = True

    return render_template(
        'graph.html',
        sessions=sessions,
        current_session=current_session,
        stats=stats,
        nodes_detail=nodes_detail,
        has_graph=has_graph
    )


@graph_bp.route('/graph/frame/<int:session_id>')
def pyvis_frame(session_id: int):
    """Menyajikan dokumen HTML PyVis murni di dalam iframe agar skrip vis.js berjalan optimal."""
    session = db.session.get(CrawlSession, session_id)
    if not session:
        return "Sesi tidak ditemukan.", 404

    G = GraphBuilder.build_from_session(session_id)
    html_content = GraphVisualizer.generate_pyvis_html(G, height="520px")
    return Response(html_content, mimetype='text/html')


@graph_bp.route('/adjacency-matrix')
@graph_bp.route('/graph/matrix')
@graph_bp.route('/graph/adjacency-matrix')
def matrix():
    """Halaman penampil Adjacency Matrix (Matriks Ketetanggaan) N x N."""
    session_id = request.args.get('session_id', type=int)
    sessions = CrawlSession.query.order_by(CrawlSession.id.desc()).all()

    current_session = None
    if session_id:
        current_session = db.session.get(CrawlSession, session_id)
    if not current_session and sessions:
        current_session = sessions[0]

    matrix_data = None
    has_matrix = False

    if current_session and current_session.total_crawled > 0:
        G = GraphBuilder.build_from_session(current_session.id)
        if G.number_of_nodes() > 0:
            builder = AdjacencyMatrixBuilder(G)
            matrix_data = builder.get_preview_data(max_display=30)
            has_matrix = True

    return render_template(
        'adjacency_matrix.html',
        sessions=sessions,
        current_session=current_session,
        matrix_data=matrix_data,
        has_matrix=has_matrix
    )


@graph_bp.route('/graph/adjacency-matrix/export')
@graph_bp.route('/graph/matrix/export')
def export_matrix():
    """Ekspor dataset matriks ketetanggaan lengkap dalam format CSV standar."""
    session_id = request.args.get('session_id', type=int)
    if not session_id:
        flash("Parameter session_id diperlukan untuk ekspor matriks.", "error")
        return redirect(url_for('graph.matrix'))

    session = db.session.get(CrawlSession, session_id)
    if not session:
        flash(f"Sesi crawling #{session_id} tidak ditemukan.", "error")
        return redirect(url_for('graph.matrix'))

    G = GraphBuilder.build_from_session(session_id)
    if G.number_of_nodes() == 0:
        flash(f"Sesi #{session_id} tidak memiliki halaman sukses untuk membentuk matriks.", "warning")
        return redirect(url_for('graph.matrix', session_id=session_id))

    builder = AdjacencyMatrixBuilder(G)
    csv_string = builder.to_csv_string()

    filename = f"adjacency_matrix_session_{session_id}.csv"
    return Response(
        csv_string,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )
