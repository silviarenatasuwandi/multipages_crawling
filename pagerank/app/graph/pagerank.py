"""
Modul Perhitungan Algoritma PageRank untuk PPW-PageRank.
Menggunakan NetworkX dan Power Iteration Algorithm standar:
- Damping factor (default: 0.85)
- Maximum iterations (default: 100)
- Tolerance convergence (default: 1e-6)
- Penanganan graf kosong, 1 node, dangling nodes, isolated nodes, dan disconnected components.
- Pencatatan riwayat iterasi aktual dan status konvergensi.
"""
import logging
from typing import Dict, List, Tuple, Any, Optional
import networkx as nx

logger = logging.getLogger(__name__)


class PageRankCalculator:
    """Kelas penghitung skor PageRank berbasis Directed Graph (nx.DiGraph)."""

    def __init__(self, G: nx.DiGraph):
        self.G = G if G is not None else nx.DiGraph()
        self.N = self.G.number_of_nodes()
        self.E = self.G.number_of_edges()

    def compute(
        self,
        alpha: float = 0.85,
        max_iter: int = 100,
        tol: float = 1e-6
    ) -> Dict[str, Any]:
        """
        Menghitung PageRank menggunakan metode Power Iteration standar.
        
        Formula umum per-node:
            PR(v) = (1 - alpha)/N + alpha * sum_{u in In(v)} (PR(u) / Out(u)) + alpha * (sum_{d in Dangling} PR(d)) / N
            
        Args:
            alpha (float): Damping factor (probabilitas mengikuti hyperlink), 0 < alpha < 1.
            max_iter (int): Batas maksimum iterasi power iteration.
            tol (float): Batas toleransi konvergensi error (norm L1).
            
        Returns:
            dict: Ringkasan komputasi, status konvergensi, riwayat iterasi, dan ranked nodes.
        """
        # 1. Penanganan Graf Kosong
        if self.N == 0:
            return {
                'total_nodes': 0,
                'total_edges': 0,
                'damping_factor': alpha,
                'max_iterations': max_iter,
                'tolerance': tol,
                'actual_iterations': 0,
                'converged': True,
                'final_error': 0.0,
                'sum_scores': 0.0,
                'scores': {},
                'ranked_nodes': [],
                'history': []
            }

        # 2. Penanganan Graf Satu Node
        if self.N == 1:
            only_node = list(self.G.nodes())[0]
            attr = self.G.nodes.get(only_node, {})
            single_score = 1.0
            ranked = [{
                'ranking': 1,
                'page_id': only_node,
                'pagerank_score': single_score,
                'title': attr.get('title', 'Tanpa Judul'),
                'url': attr.get('url', ''),
                'domain': attr.get('domain', ''),
                'in_degree': 0,
                'out_degree': 0
            }]
            return {
                'total_nodes': 1,
                'total_edges': 0,
                'damping_factor': alpha,
                'max_iterations': max_iter,
                'tolerance': tol,
                'actual_iterations': 1,
                'converged': True,
                'final_error': 0.0,
                'sum_scores': 1.0,
                'scores': {only_node: single_score},
                'ranked_nodes': ranked,
                'history': [{'iteration': 1, 'error': 0.0, 'max_score': 1.0, 'min_score': 1.0}]
            }

        # 3. Power Iteration untuk N > 1 Node
        nodes = list(self.G.nodes())
        x = {n: 1.0 / self.N for n in nodes}
        dangling_nodes = [n for n in nodes if self.G.out_degree(n) == 0]

        history = []
        converged = False
        last_error = 0.0
        iterations = 0

        for it in range(1, max_iter + 1):
            xlast = x
            x = {n: 0.0 for n in nodes}
            # Distribusi probabilitas dari dangling nodes (out_degree = 0)
            danglesum = alpha * sum(xlast[n] for n in dangling_nodes)

            # Transisi probabilitas melalui directed edges
            for n in nodes:
                out_deg = self.G.out_degree(n)
                if out_deg > 0:
                    out_weight = alpha * xlast[n] / out_deg
                    for nbr in self.G[n]:
                        x[nbr] += out_weight

            # Tambahkan teleportation probability dan dangling redistribution
            base_share = (danglesum + (1.0 - alpha)) / self.N
            for n in nodes:
                x[n] += base_share

            # Hitung error konvergensi menggunakan L1-norm
            err = sum(abs(x[n] - xlast[n]) for n in nodes)
            last_error = err
            iterations = it

            history.append({
                'iteration': it,
                'error': round(float(err), 8),
                'max_score': round(float(max(x.values())), 8),
                'min_score': round(float(min(x.values())), 8)
            })

            # Kriteria konvergensi standar (NetworkX style: sum(|x - xlast|) < N * tol)
            if err < self.N * tol:
                converged = True
                break

        # 4. Susun Pemeringkatan Node (Ranked Nodes)
        ranked = []
        sorted_nodes = sorted(x.items(), key=lambda item: item[1], reverse=True)

        for rank, (node_id, score) in enumerate(sorted_nodes, start=1):
            attr = self.G.nodes.get(node_id, {})
            ranked.append({
                'ranking': rank,
                'page_id': node_id,
                'pagerank_score': float(score),
                'title': attr.get('title', 'Tanpa Judul'),
                'url': attr.get('url', ''),
                'domain': attr.get('domain', ''),
                'in_degree': self.G.in_degree(node_id),
                'out_degree': self.G.out_degree(node_id)
            })

        total_score_sum = sum(x.values())

        return {
            'total_nodes': self.N,
            'total_edges': self.E,
            'damping_factor': alpha,
            'max_iterations': max_iter,
            'tolerance': tol,
            'actual_iterations': iterations,
            'converged': converged,
            'final_error': round(float(last_error), 8),
            'sum_scores': round(float(total_score_sum), 6),
            'scores': x,
            'ranked_nodes': ranked,
            'history': history
        }

