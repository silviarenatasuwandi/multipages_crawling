"""
Modul Visualisasi Graf Interaktif untuk PPW-PageRank.
Menggunakan PyVis untuk menghasilkan visualisasi directed graph berarah,
dilengkapi tooltip HTML yang aman dari XSS, penyesuaian fisika node,
serta penyedia data interaksi klik (incoming & outgoing links).
"""
import html
import json
import logging
import networkx as nx
from pyvis.network import Network

logger = logging.getLogger(__name__)


class GraphVisualizer:
    """Pengelola visualisasi graf interaktif PyVis dan data interaksi node."""

    @staticmethod
    def generate_pyvis_html(G: nx.DiGraph, height: str = "550px") -> str:
        """
        Menghasilkan string HTML visualisasi graf interaktif PyVis.
        
        Args:
            G (nx.DiGraph): Directed graph NetworkX.
            height (str): Tinggi kanvas graf.
            
        Returns:
            str: String HTML dokumen visualisasi yang aman.
        """
        if G.number_of_nodes() == 0:
            return ""

        net = Network(
            height=height,
            width="100%",
            directed=True,
            notebook=False,
            bgcolor="#0b1120",
            font_color="#f8fafc"
        )

        in_degrees = dict(G.in_degree())
        out_degrees = dict(G.out_degree())

        # Tambahkan node dengan atribut visual dan tooltip aman XSS
        for node_id in G.nodes():
            attr = G.nodes[node_id]
            raw_title = attr.get('title', 'Tanpa Judul')
            raw_url = attr.get('url', f"Node #{node_id}")
            domain = attr.get('domain', '')
            depth = attr.get('depth', 0)

            # Sanitasi input string untuk mencegah XSS
            safe_title = html.escape(raw_title)
            safe_url = html.escape(raw_url)
            safe_domain = html.escape(domain)

            in_deg = in_degrees.get(node_id, 0)
            out_deg = out_degrees.get(node_id, 0)

            # Label pendek yang rapi pada kanvas
            display_label = safe_title
            if len(display_label) > 22:
                display_label = display_label[:19] + "..."

            # Tooltip HTML saat cursor melayang (hover)
            tooltip_html = (
                f"<div style='font-family: Inter, sans-serif; padding: 4px; font-size: 12px; color: #0f172a;'>"
                f"<strong>{safe_title}</strong><br>"
                f"<span style='color: #475569;'>{safe_url}</span><br>"
                f"<span style='color: #64748b;'>Domain: {safe_domain} | Depth: {depth}</span><br>"
                f"<hr style='margin: 4px 0;'>"
                f"<span style='color: #2563eb;'>Incoming Links: <strong>{in_deg}</strong></span> | "
                f"<span style='color: #16a34a;'>Outgoing Links: <strong>{out_deg}</strong></span>"
                f"</div>"
            )

            # Skala ukuran node berdasarkan in-degree (makin banyak tautan masuk, makin besar node)
            node_size = 14 + min(in_deg * 4, 30)

            # Pewarnaan node
            if depth == 0:
                node_color = "#f59e0b"  # Kuning / Emas untuk Seed URL
            elif in_deg > 2:
                node_color = "#38bdf8"  # Biru langit untuk node berbobot tinggi
            else:
                node_color = "#3b82f6"  # Biru standar

            net.add_node(
                node_id,
                label=display_label,
                title=tooltip_html,
                color=node_color,
                size=node_size,
                shape="dot",
                borderWidth=1,
                borderWidthSelected=3,
                font={'size': 11, 'color': '#e2e8f0', 'face': 'Inter'}
            )

        # Tambahkan directed edges
        for u, v in G.edges():
            net.add_edge(
                u,
                v,
                arrows='to',
                color={'color': '#475569', 'highlight': '#38bdf8', 'hover': '#60a5fa'},
                width=1.2,
                smooth={'type': 'continuous'}
            )

        # Konfigurasi simulasi fisika jaringan agar node menyebar rapi
        options = {
            "physics": {
                "barnesHut": {
                    "gravitationalConstant": -3000,
                    "centralGravity": 0.3,
                    "springLength": 95,
                    "springConstant": 0.04,
                    "damping": 0.09,
                    "avoidOverlap": 0.2
                },
                "maxVelocity": 50,
                "minVelocity": 0.1,
                "solver": "barnesHut",
                "stabilization": {
                    "enabled": True,
                    "iterations": 150
                }
            },
            "interaction": {
                "hover": True,
                "dragNodes": True,
                "dragView": True,
                "zoomView": True,
                "navigationButtons": True,
                "keyboard": False
            }
        }
        net.set_options(json.dumps(options))

        # Hasilkan string HTML dokumen
        try:
            html_content = net.generate_html()
            return html_content
        except Exception as e:
            logger.error(f"Gagal generate HTML PyVis: {e}")
            return ""

    @staticmethod
    def get_nodes_detail_map(G: nx.DiGraph) -> dict:
        """
        Menyusun pemetaan detail setiap node beserta daftar tautan masuk (incoming)
        dan tautan keluar (outgoing) untuk interaksi klik pada UI.
        
        Returns:
            dict: node_id -> {id, url, title, domain, in_degree, out_degree, incoming, outgoing}
        """
        details = {}

        for node_id in G.nodes():
            attr = G.nodes[node_id]

            # Kumpulkan incoming edges (pendahulu / predecessors)
            incoming_nodes = []
            for pred_id in G.predecessors(node_id):
                pred_attr = G.nodes[pred_id]
                incoming_nodes.append({
                    'id': pred_id,
                    'url': pred_attr.get('url', ''),
                    'title': pred_attr.get('title', 'Tanpa Judul'),
                    'domain': pred_attr.get('domain', '')
                })

            # Kumpulkan outgoing edges (penerus / successors)
            outgoing_nodes = []
            for succ_id in G.successors(node_id):
                succ_attr = G.nodes[succ_id]
                outgoing_nodes.append({
                    'id': succ_id,
                    'url': succ_attr.get('url', ''),
                    'title': succ_attr.get('title', 'Tanpa Judul'),
                    'domain': succ_attr.get('domain', '')
                })

            details[str(node_id)] = {
                'id': node_id,
                'url': attr.get('url', ''),
                'title': attr.get('title', 'Tanpa Judul'),
                'domain': attr.get('domain', ''),
                'depth': attr.get('depth', 0),
                'in_degree': len(incoming_nodes),
                'out_degree': len(outgoing_nodes),
                'incoming': incoming_nodes,
                'outgoing': outgoing_nodes
            }

        return details

