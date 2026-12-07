"""
Modul Analisis Properti Graf Berarah untuk PPW-PageRank.
Menghitung metrik jaringan menggunakan NetworkX:
- In-degree, Out-degree, dan Total-degree distribution
- Average degree (In, Out, Total)
- Network Density
- Clustering Coefficient (per-node dan rata-rata)
- Strongly Connected Components (SCC) dan Largest SCC
- Average Shortest Path Length (pada graf utuh atau Largest SCC)
- Tabel analisis metrik per-node
"""
import logging
from collections import Counter
import networkx as nx

logger = logging.getLogger(__name__)


class GraphAnalysis:
    """Kelas komprehensif untuk analisis properti graf berarah (nx.DiGraph)."""

    def __init__(self, G: nx.DiGraph):
        self.G = G if G is not None else nx.DiGraph()
        self.N = self.G.number_of_nodes()
        self.E = self.G.number_of_edges()

    def get_basic_metrics(self) -> dict:
        """Menghitung metrik dasar node, edge, dan isolated nodes."""
        if self.N == 0:
            return {
                'total_nodes': 0,
                'total_edges': 0,
                'isolated_nodes': 0,
                'in_degree_zero_nodes': 0,
                'out_degree_zero_nodes': 0
            }

        in_deg = dict(self.G.in_degree())
        out_deg = dict(self.G.out_degree())

        isolated = sum(1 for n in self.G.nodes() if in_deg[n] == 0 and out_deg[n] == 0)
        in_zero = sum(1 for d in in_deg.values() if d == 0)
        out_zero = sum(1 for d in out_deg.values() if d == 0)

        return {
            'total_nodes': self.N,
            'total_edges': self.E,
            'isolated_nodes': isolated,
            'in_degree_zero_nodes': in_zero,
            'out_degree_zero_nodes': out_zero
        }

    def get_average_degrees(self) -> dict:
        """
        Menghitung rata-rata derajat:
        - Average In-Degree = E / N
        - Average Out-Degree = E / N
        - Average Total Degree = 2E / N
        """
        if self.N == 0:
            return {
                'avg_in_degree': 0.0,
                'avg_out_degree': 0.0,
                'avg_total_degree': 0.0
            }

        avg_in = self.E / self.N
        avg_out = self.E / self.N
        avg_total = (2.0 * self.E) / self.N

        return {
            'avg_in_degree': round(avg_in, 4),
            'avg_out_degree': round(avg_out, 4),
            'avg_total_degree': round(avg_total, 4)
        }

    def get_density(self) -> dict:
        """
        Menghitung network density untuk directed graph.
        Rumus simple directed graph tanpa self-loop:
        Density = E / (N * (N - 1))
        Untuk N <= 1, density = 0.0.
        Jika terdapat self-loop, NetworkX memperhitungkan self-loop dalam density.
        """
        if self.N <= 1:
            return {'density_decimal': 0.0, 'density_percent': 0.0, 'has_self_loops': False}

        has_loops = any(u == v for u, v in self.G.edges())
        d = nx.density(self.G)

        return {
            'density_decimal': round(d, 6),
            'density_percent': round(d * 100, 4),
            'has_self_loops': has_loops
        }

    def get_degree_distributions(self) -> dict:
        """
        Menghitung distribusi derajat (In-Degree, Out-Degree, Total-Degree).
        Menghasilkan frekuensi, persentase, dan format data untuk Chart.js.
        """
        if self.N == 0:
            empty_chart = {'labels': [], 'data': [], 'percentages': []}
            return {
                'in_degree': [],
                'out_degree': [],
                'total_degree': [],
                'in_chart': empty_chart,
                'out_chart': empty_chart,
                'total_chart': empty_chart
            }

        in_degs = [d for _, d in self.G.in_degree()]
        out_degs = [d for _, d in self.G.out_degree()]
        total_degs = [in_d + out_d for in_d, out_d in zip(in_degs, out_degs)]

        def build_dist(values_list):
            counts = Counter(values_list)
            sorted_degrees = sorted(counts.keys())
            table_data = []
            labels = []
            data = []
            percentages = []

            for deg in sorted_degrees:
                cnt = counts[deg]
                pct = round((cnt / self.N) * 100, 2)
                table_data.append({
                    'degree': deg,
                    'frequency': cnt,
                    'percentage': pct
                })
                labels.append(str(deg))
                data.append(cnt)
                percentages.append(pct)

            return table_data, {'labels': labels, 'data': data, 'percentages': percentages}

        in_table, in_chart = build_dist(in_degs)
        out_table, out_chart = build_dist(out_degs)
        total_table, total_chart = build_dist(total_degs)

        return {
            'in_degree': in_table,
            'out_degree': out_table,
            'total_degree': total_table,
            'in_chart': in_chart,
            'out_chart': out_chart,
            'total_chart': total_chart
        }

    def get_clustering_metrics(self) -> dict:
        """
        Menghitung Clustering Coefficient untuk directed graph menggunakan NetworkX.
        - Nilai per node
        - Rata-rata clustering coefficient
        - Node dengan clustering tertinggi
        """
        if self.N < 3:
            return {
                'avg_clustering': 0.0,
                'node_clustering': {},
                'top_clustering_nodes': []
            }

        try:
            clustering_dict = nx.clustering(self.G)
            avg_clustering = nx.average_clustering(self.G)
        except Exception as e:
            logger.warning(f"Gagal menghitung clustering coefficient: {e}")
            clustering_dict = {n: 0.0 for n in self.G.nodes()}
            avg_clustering = 0.0

        # Susun daftar node terurut dari clustering coefficient tertinggi
        top_nodes = []
        for node_id, cc in sorted(clustering_dict.items(), key=lambda x: x[1], reverse=True):
            attr = self.G.nodes[node_id] if self.G.has_node(node_id) else {}
            top_nodes.append({
                'node_id': node_id,
                'title': attr.get('title', 'Tanpa Judul'),
                'url': attr.get('url', ''),
                'domain': attr.get('domain', ''),
                'clustering': round(cc, 6)
            })

        return {
            'avg_clustering': round(avg_clustering, 6),
            'node_clustering': {k: round(v, 6) for k, v in clustering_dict.items()},
            'top_clustering_nodes': top_nodes[:10]
        }

    def get_shortest_path_and_scc(self) -> dict:
        """
        Menghitung Strongly Connected Components (SCC) dan Average Shortest Path Length:
        - Memeriksa apakah graf strongly connected
        - Menghitung jumlah SCC
        - Menemukan Largest SCC
        - Menghitung Average Shortest Path Length pada largest SCC jika tidak strongly connected
        """
        if self.N == 0:
            return {
                'is_strongly_connected': False,
                'scc_count': 0,
                'largest_scc_size': 0,
                'largest_scc_percentage': 0.0,
                'avg_shortest_path': None,
                'shortest_path_scope': "Graf Kosong",
                'is_calculated': False,
                'notes': "Graf tidak memiliki node."
            }

        scc_components = list(nx.strongly_connected_components(self.G))
        scc_count = len(scc_components)
        is_strongly = (scc_count == 1 and self.N > 1) if self.N > 1 else False

        largest_scc = max(scc_components, key=len) if scc_components else set()
        largest_scc_size = len(largest_scc)
        largest_scc_pct = round((largest_scc_size / self.N) * 100, 2)

        avg_path = None
        scope = "Tidak Memenuhi Syarat Keterhubungan"
        notes = ""

        if is_strongly and self.N > 1:
            try:
                avg_path = round(nx.average_shortest_path_length(self.G), 4)
                scope = "Seluruh Graf (Strongly Connected)"
                notes = "Graf terhubung kuat penuh sehingga jarak terpendek dihitung untuk seluruh pasangan node."
            except Exception as e:
                notes = f"Perhitungan path length gagal: {str(e)}"
        elif largest_scc_size > 1:
            # Hitung pada Largest SCC
            try:
                subgraph = self.G.subgraph(largest_scc)
                avg_path = round(nx.average_shortest_path_length(subgraph), 4)
                scope = f"Largest SCC ({largest_scc_size} node / {largest_scc_pct}%)"
                notes = (
                    f"Graf tidak terhubung kuat penuh (terbagi ke dalam {scc_count} SCC). "
                    f"Average Shortest Path dihitung pada komponen terhubung kuat terbesar (Largest SCC)."
                )
            except Exception as e:
                notes = f"Perhitungan path length pada Largest SCC gagal: {str(e)}"
        else:
            notes = "Tidak ada komponen dengan lebih dari satu node yang terhubung kuat secara timbal-balik."

        return {
            'is_strongly_connected': is_strongly,
            'scc_count': scc_count,
            'largest_scc_size': largest_scc_size,
            'largest_scc_percentage': largest_scc_pct,
            'avg_shortest_path': avg_path,
            'shortest_path_scope': scope,
            'is_calculated': avg_path is not None,
            'notes': notes
        }

    def get_per_node_analysis(self, sort_by: str = 'in_degree', limit: int = None) -> list:
        """
        Menyusun tabel analisis per-node untuk visualisasi data tabular:
        - No, Page ID, URL, Domain, Title, In-Degree, Out-Degree, Total-Degree, Clustering Coefficient
        
        Args:
            sort_by (str): Kunci pengurutan ('in_degree', 'out_degree', 'total_degree', 'clustering')
            limit (int, optional): Batas jumlah baris yang dikembalikan.
        """
        if self.N == 0:
            return []

        in_degrees = dict(self.G.in_degree())
        out_degrees = dict(self.G.out_degree())

        try:
            clustering_dict = nx.clustering(self.G) if self.N >= 3 else {n: 0.0 for n in self.G.nodes()}
        except Exception:
            clustering_dict = {n: 0.0 for n in self.G.nodes()}

        nodes_list = []
        for nid in self.G.nodes():
            attr = self.G.nodes[nid]
            in_d = in_degrees.get(nid, 0)
            out_d = out_degrees.get(nid, 0)
            cc = round(clustering_dict.get(nid, 0.0), 6)

            nodes_list.append({
                'node_id': nid,
                'url': attr.get('url', ''),
                'domain': attr.get('domain', ''),
                'title': attr.get('title', 'Tanpa Judul'),
                'depth': attr.get('depth', 0),
                'in_degree': in_d,
                'out_degree': out_d,
                'total_degree': in_d + out_d,
                'clustering': cc
            })

        # Urutkan berdasarkan kunci yang diminta
        sort_keys = {
            'in_degree': lambda x: x['in_degree'],
            'out_degree': lambda x: x['out_degree'],
            'total_degree': lambda x: x['total_degree'],
            'clustering': lambda x: x['clustering']
        }
        key_fn = sort_keys.get(sort_by, sort_keys['in_degree'])
        nodes_list.sort(key=key_fn, reverse=True)

        # Beri nomor urut
        for idx, item in enumerate(nodes_list, 1):
            item['no'] = idx

        if limit:
            return nodes_list[:limit]
        return nodes_list

    def get_full_analysis(self) -> dict:
        """Mengumpulkan seluruh hasil analisis dalam satu objek dictionary komprehensif."""
        return {
            'basic': self.get_basic_metrics(),
            'average_degrees': self.get_average_degrees(),
            'density': self.get_density(),
            'distributions': self.get_degree_distributions(),
            'clustering': self.get_clustering_metrics(),
            'shortest_path_scc': self.get_shortest_path_and_scc(),
            'nodes_table': self.get_per_node_analysis(sort_by='in_degree')
        }

