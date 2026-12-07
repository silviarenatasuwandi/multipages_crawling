"""
Modul Graph Builder untuk PPW-PageRank.
Membangun graf berarah (Directed Graph / DiGraph) menggunakan NetworkX
dari data tabel pages dan links pada database MySQL berdasarkan session_id.
"""
import logging
import networkx as nx
from app.extensions import db
from app.models import Page, Link

logger = logging.getLogger(__name__)


class GraphBuilder:
    """Membangun dan menganalisis struktur dasar graf berarah (DiGraph) NetworkX."""

    @staticmethod
    def build_from_session(session_id: int) -> nx.DiGraph:
        """
        Membangun objek nx.DiGraph dari halaman sukses dan hyperlink pada sesi tertentu.
        
        Aturan:
        - Node: Halaman di tabel `pages` dengan crawl_status = 'success' pada session_id.
        - Node ID: page.id (integer) untuk mencegah benturan identitas.
        - Edge: Hyperlink di tabel `links` pada session_id di mana source_page_id dan
          target_page_id sama-sama merupakan halaman sukses yang ada di dalam graf.
        - Node terisolasi tetap dipertahankan.
        
        Args:
            session_id (int): ID sesi crawling.
            
        Returns:
            nx.DiGraph: Graf berarah NetworkX.
        """
        G = nx.DiGraph()

        if not session_id:
            return G

        # 1. Ambil seluruh halaman sukses pada sesi ini
        pages = Page.query.filter_by(
            session_id=session_id,
            crawl_status='success'
        ).order_by(Page.id.asc()).all()

        if not pages:
            logger.info(f"Sesi #{session_id} tidak memiliki halaman sukses untuk graf.")
            return G

        # 2. Tambahkan node ke dalam graf
        for page in pages:
            G.add_node(
                page.id,
                page_id=page.id,
                url=page.url,
                final_url=page.final_url or page.url,
                title=page.title or "Tanpa Judul",
                domain=page.domain or "",
                depth=page.depth or 0,
                status_code=page.status_code or 200
            )

        # 3. Ambil seluruh link yang valid pada sesi ini
        # Hanya gunakan link yang target_page_id nya TIDAK NULL
        links = Link.query.filter(
            Link.session_id == session_id,
            Link.target_page_id.isnot(None)
        ).all()

        # 4. Tambahkan directed edge (source -> target)
        for link in links:
            # Pastikan source dan target node keduanya ada di graf
            if G.has_node(link.source_page_id) and G.has_node(link.target_page_id):
                # NetworkX DiGraph otomatis menangani multiple edges menjadi 1 directed edge
                G.add_edge(link.source_page_id, link.target_page_id)

        logger.info(
            f"Graf Sesi #{session_id} berhasil dibangun: {G.number_of_nodes()} node, "
            f"{G.number_of_edges()} directed edge."
        )
        return G

    @staticmethod
    def get_graph_statistics(G: nx.DiGraph) -> dict:
        """
        Menghitung metrik statistik dasar graf berarah:
        - Jumlah node dan directed edge
        - Node dengan incoming/outgoing edge
        - Node terisolasi (in-degree = 0 dan out-degree = 0)
        - In-degree nol dan Out-degree nol
        - Average In-degree, Average Out-degree, dan Average Degree:
          degree(v) = in_degree(v) + out_degree(v)
          avg_degree = sum(degree(v)) / N = 2*E / N
        
        Args:
            G (nx.DiGraph): Graf berarah input.
            
        Returns:
            dict: Dictionary metrik statistik graf.
        """
        N = G.number_of_nodes()
        E = G.number_of_edges()

        if N == 0:
            return {
                'total_nodes': 0,
                'total_edges': 0,
                'nodes_with_incoming': 0,
                'nodes_with_outgoing': 0,
                'isolated_nodes': 0,
                'in_degree_zero_nodes': 0,
                'out_degree_zero_nodes': 0,
                'avg_in_degree': 0.0,
                'avg_out_degree': 0.0,
                'avg_degree': 0.0,
                'density': 0.0,
                'node_degrees': {}
            }

        in_degrees = dict(G.in_degree())
        out_degrees = dict(G.out_degree())

        nodes_with_incoming = sum(1 for d in in_degrees.values() if d > 0)
        nodes_with_outgoing = sum(1 for d in out_degrees.values() if d > 0)

        # Isolated node: tidak memiliki link masuk maupun link keluar
        isolated_nodes = sum(1 for n in G.nodes() if in_degrees[n] == 0 and out_degrees[n] == 0)

        in_degree_zero_nodes = sum(1 for d in in_degrees.values() if d == 0)
        out_degree_zero_nodes = sum(1 for d in out_degrees.values() if d == 0)

        # Rata-rata derajat
        avg_in_degree = E / N
        avg_out_degree = E / N
        # Untuk directed graph: Total degree = in_degree + out_degree
        avg_degree = (2.0 * E) / N

        # Kerapatan jaringan (density) directed graph = E / (N * (N - 1))
        density = nx.density(G) if N > 1 else 0.0

        # Rangkuman per-node
        node_degrees = {}
        for n in G.nodes():
            in_d = in_degrees[n]
            out_d = out_degrees[n]
            node_degrees[n] = {
                'in_degree': in_d,
                'out_degree': out_d,
                'total_degree': in_d + out_d
            }

        return {
            'total_nodes': N,
            'total_edges': E,
            'nodes_with_incoming': nodes_with_incoming,
            'nodes_with_outgoing': nodes_with_outgoing,
            'isolated_nodes': isolated_nodes,
            'in_degree_zero_nodes': in_degree_zero_nodes,
            'out_degree_zero_nodes': out_degree_zero_nodes,
            'avg_in_degree': round(avg_in_degree, 4),
            'avg_out_degree': round(avg_out_degree, 4),
            'avg_degree': round(avg_degree, 4),
            'density': round(density, 6),
            'node_degrees': node_degrees
        }

