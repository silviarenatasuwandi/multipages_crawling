"""
Modul Adjacency Matrix untuk PPW-PageRank.
Membentuk matriks ketetanggaan graf berarah (N x N) menggunakan NetworkX, NumPy, dan Pandas.
"""
import logging
import numpy as np
import pandas as pd
import networkx as nx

logger = logging.getLogger(__name__)


class AdjacencyMatrixBuilder:
    """Membangun matriks ketetanggaan biner dari graf berarah NetworkX."""

    def __init__(self, G: nx.DiGraph):
        self.G = G
        # Urutkan node secara konsisten berdasarkan ID node (integer)
        self.nodes = sorted(list(G.nodes()))
        self.N = len(self.nodes)

        # Pemetaan antara node_id dan indeks matriks 0 .. N-1
        self.node_to_idx = {node_id: idx for idx, node_id in enumerate(self.nodes)}
        self.idx_to_node = {idx: node_id for idx, node_id in enumerate(self.nodes)}

        # Metadata node untuk pelabelan baris dan kolom
        self.nodes_metadata = []
        for idx in range(self.N):
            node_id = self.idx_to_node[idx]
            attr = G.nodes[node_id] if G.has_node(node_id) else {}
            self.nodes_metadata.append({
                'idx': idx,
                'node_id': node_id,
                'url': attr.get('url', f"node_{node_id}"),
                'title': attr.get('title', 'Tanpa Judul'),
                'domain': attr.get('domain', '')
            })

        # Bentuk matriks biner
        self.matrix = self._build_matrix()

    def _build_matrix(self) -> np.ndarray:
        """
        Membentuk numpy array 2D berukuran N x N berisi nilai biner 0 dan 1.
        M[i, j] = 1 jika terdapat directed edge dari node_i menuju node_j.
        """
        if self.N == 0:
            return np.zeros((0, 0), dtype=int)

        # Inisialisasi matriks N x N dengan nilai 0
        mat = np.zeros((self.N, self.N), dtype=int)

        # Isi nilai 1 untuk setiap directed edge u -> v
        for u, v in self.G.edges():
            if u in self.node_to_idx and v in self.node_to_idx:
                i = self.node_to_idx[u]
                j = self.node_to_idx[v]
                mat[i, j] = 1

        return mat

    def to_dataframe(self, use_url_labels: bool = False, max_label_len: int = 40) -> pd.DataFrame:
        """
        Mengonversi matriks menjadi Pandas DataFrame dengan label baris dan kolom yang konsisten.
        
        Args:
            use_url_labels (bool): Jika True, gunakan potongan URL sebagai label; jika False, gunakan format [#ID].
            max_label_len (int): Batas panjang teks label.
            
        Returns:
            pd.DataFrame: DataFrame matriks ketetanggaan N x N.
        """
        if self.N == 0:
            return pd.DataFrame()

        labels = []
        for meta in self.nodes_metadata:
            nid = meta['node_id']
            url = meta['url']
            if use_url_labels:
                short_url = url.replace('https://', '').replace('http://', '').rstrip('/')
                if len(short_url) > max_label_len:
                    short_url = short_url[:max_label_len - 3] + "..."
                labels.append(f"[#{nid}] {short_url}")
            else:
                labels.append(f"Node #{nid}")

        df = pd.DataFrame(self.matrix, index=labels, columns=labels)
        return df

    def to_csv_string(self) -> str:
        """
        Menghasilkan representasi string CSV dari matriks ketetanggaan dengan header URL lengkap.
        """
        if self.N == 0:
            return "empty_matrix\n"

        # Gunakan label [ID] URL untuk keterbacaan CSV yang jelas
        labels = [f"[#{m['node_id']}] {m['url']}" for m in self.nodes_metadata]
        df = pd.DataFrame(self.matrix, index=labels, columns=labels)
        return df.to_csv(index=True)

    def to_csv(self) -> str:
        """Alias untuk to_csv_string()."""
        return self.to_csv_string()

    def get_preview_data(self, max_display: int = 30) -> dict:
        """
        Menyediakan data matriks yang aman untuk dirender pada tabel HTML:
        - Membatasi ukuran maksimal tampilan (default 30x30) agar DOM browser tidak lambat.
        - Menyediakan metadata baris dan kolom.
        """
        display_n = min(self.N, max_display)
        sub_matrix = self.matrix[:display_n, :display_n].tolist() if self.N > 0 else []
        sub_metadata = self.nodes_metadata[:display_n]

        total_ones = int(np.sum(self.matrix)) if self.N > 0 else 0
        total_zeros = (self.N * self.N) - total_ones if self.N > 0 else 0
        sparsity = (total_zeros / (self.N * self.N)) if self.N > 0 else 0.0

        return {
            'matrix': sub_matrix,
            'metadata': sub_metadata,
            'total_size': self.N,
            'displayed_size': display_n,
            'is_truncated': self.N > max_display,
            'total_ones': total_ones,
            'total_zeros': total_zeros,
            'sparsity_percent': round(sparsity * 100, 2)
        }

