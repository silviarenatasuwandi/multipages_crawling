"""
Service Layer untuk Pengelolaan dan Orkestrasi Algoritma PageRank.
Menghubungkan GraphBuilder, PageRankCalculator, dan Penyimpanan Tabel MySQL pagerank_results.
"""
import io
import csv
import logging
from datetime import datetime
from typing import Dict, List, Any, Optional

from app.extensions import db
from app.models import CrawlSession, Page, PageRankResult
from app.graph.graph_builder import GraphBuilder
from app.graph.pagerank import PageRankCalculator

logger = logging.getLogger(__name__)


class PageRankService:
    """Service untuk eksekusi, penyimpanan, dan analisis hasil PageRank."""

    # Simpan riwayat iterasi terakhir per sesi di memori untuk visualisasi/ekspor
    _iteration_cache: Dict[int, List[Dict[str, Any]]] = {}

    @classmethod
    def calculate_and_save(
        cls,
        session_id: int,
        alpha: float = 0.85,
        max_iter: int = 100,
        tol: float = 1e-6
    ) -> Dict[str, Any]:
        """
        Menghitung PageRank dari directed graph sesi tertentu dan menyimpan hasil ke MySQL.
        Menggunakan transaksi database yang aman (rollback jika gagal).
        
        Args:
            session_id (int): ID Sesi crawling.
            alpha (float): Damping factor (0.01 - 0.99).
            max_iter (int): Maksimum iterasi (>= 1).
            tol (float): Toleransi konvergensi (> 0).
            
        Returns:
            dict: Ringkasan hasil komputasi dan status penyimpanan.
        """
        session = db.session.get(CrawlSession, session_id)
        if not session:
            raise ValueError(f"Sesi crawling #{session_id} tidak ditemukan di database.")

        # 1. Bangun Directed Graph dari session
        G = GraphBuilder.build_from_session(session_id)
        total_nodes = G.number_of_nodes()
        total_edges = G.number_of_edges()

        if total_nodes == 0:
            raise ValueError(
                f"Sesi #{session_id} tidak memiliki halaman sukses (crawl_status='success') untuk dihitung PageRank-nya."
            )

        # 2. Hitung PageRank menggunakan PageRankCalculator
        calculator = PageRankCalculator(G)
        calc_result = calculator.compute(alpha=alpha, max_iter=max_iter, tol=tol)

        # Simpan riwayat iterasi di cache service
        cls._iteration_cache[session_id] = calc_result.get('history', [])

        # 3. Simpan Hasil ke MySQL dalam Transaksi Database
        try:
            # Hapus hasil kalkulasi sebelumnya untuk sesi ini jika ada (idempotent recalculation)
            PageRankResult.query.filter_by(session_id=session_id).delete()

            # Buat entri baru untuk setiap node yang diranking
            now = datetime.utcnow()
            results_to_insert = []
            for item in calc_result['ranked_nodes']:
                pr_entry = PageRankResult(
                    session_id=session_id,
                    page_id=item['page_id'],
                    pagerank_score=item['pagerank_score'],
                    ranking_position=item['ranking'],
                    damping_factor=alpha,
                    iterations=calc_result['actual_iterations'],
                    calculated_at=now
                )
                results_to_insert.append(pr_entry)

            db.session.bulk_save_objects(results_to_insert)
            db.session.commit()
            logger.info(
                f"Berhasil menyimpan {len(results_to_insert)} hasil PageRank untuk Sesi #{session_id} "
                f"({calc_result['actual_iterations']} iterasi, konvergen={calc_result['converged']})."
            )

        except Exception as e:
            db.session.rollback()
            logger.error(f"Gagal menyimpan hasil PageRank ke database untuk Sesi #{session_id}: {e}")
            raise RuntimeError(f"Gagal menyimpan hasil PageRank ke database: {str(e)}")

        return {
            'session_id': session_id,
            'total_nodes': total_nodes,
            'total_edges': total_edges,
            'damping_factor': alpha,
            'max_iterations': max_iter,
            'tolerance': tol,
            'actual_iterations': calc_result['actual_iterations'],
            'converged': calc_result['converged'],
            'final_error': calc_result['final_error'],
            'sum_scores': calc_result['sum_scores'],
            'total_saved': len(results_to_insert)
        }

    @staticmethod
    def get_results_query(session_id: int):
        """Mengambil query hasil PageRank untuk sesi tertentu."""
        return PageRankResult.query.filter_by(session_id=session_id)\
            .join(Page, PageRankResult.page_id == Page.id)\
            .order_by(PageRankResult.ranking_position.asc())

    @staticmethod
    def get_top10(session_id: int) -> List[PageRankResult]:
        """Mengambil maksimal 10 hasil PageRank tertinggi untuk sesi tertentu."""
        return PageRankResult.query.filter_by(session_id=session_id)\
            .join(Page, PageRankResult.page_id == Page.id)\
            .order_by(PageRankResult.ranking_position.asc())\
            .limit(10).all()

    @classmethod
    def get_statistics(cls, session_id: int) -> Dict[str, Any]:
        """
        Menyiapkan data ringkasan dan data visualisasi Chart.js untuk hasil PageRank sesi tertentu.
        """
        results = PageRankResult.query.filter_by(session_id=session_id)\
            .join(Page, PageRankResult.page_id == Page.id)\
            .order_by(PageRankResult.ranking_position.asc()).all()

        if not results:
            return {
                'has_results': False,
                'total_nodes': 0,
                'damping_factor': 0.85,
                'iterations': 0,
                'min_score': 0.0,
                'max_score': 0.0,
                'avg_score': 0.0,
                'sum_scores': 0.0,
                'distribution_chart': {'labels': [], 'data': []},
                'top10_chart': {'labels': [], 'data': []},
                'history': []
            }

        scores = [r.pagerank_score for r in results]
        total_nodes = len(results)
        damping = results[0].damping_factor if results else 0.85
        iterations = results[0].iterations if results else 0
        min_score = min(scores)
        max_score = max(scores)
        avg_score = sum(scores) / total_nodes if total_nodes > 0 else 0.0
        sum_scores = sum(scores)

        # 1. Histogram Distribusi Skor PageRank (5-10 interval / bin)
        bin_count = min(10, max(5, total_nodes // 2)) if total_nodes >= 5 else max(1, total_nodes)
        labels = []
        bin_frequencies = [0] * bin_count

        if max_score > min_score and bin_count > 1:
            step = (max_score - min_score) / bin_count
            for i in range(bin_count):
                bin_start = min_score + (i * step)
                bin_end = min_score + ((i + 1) * step)
                labels.append(f"{bin_start:.4f} - {bin_end:.4f}")

            for s in scores:
                idx = int((s - min_score) / step)
                if idx >= bin_count:
                    idx = bin_count - 1
                bin_frequencies[idx] += 1
        else:
            labels = [f"{min_score:.6f}"]
            bin_frequencies = [total_nodes]

        distribution_chart = {
            'labels': labels,
            'data': bin_frequencies
        }

        # 2. Grafik Perbandingan Skor Top 10 Halaman (Horizontal Bar Chart)
        top10_results = results[:10]
        top10_labels = []
        top10_data = []

        for r in top10_results:
            title = r.page.title if r.page and r.page.title else (r.page.url if r.page else f"Node #{r.page_id}")
            if len(title) > 28:
                title = title[:25] + "..."
            top10_labels.append(f"#{r.ranking_position} {title}")
            top10_data.append(round(r.pagerank_score, 6))

        top10_chart = {
            'labels': top10_labels,
            'data': top10_data
        }

        history = cls._iteration_cache.get(session_id, [])

        return {
            'has_results': True,
            'total_nodes': total_nodes,
            'damping_factor': damping,
            'iterations': iterations,
            'min_score': round(min_score, 8),
            'max_score': round(max_score, 8),
            'avg_score': round(avg_score, 8),
            'sum_scores': round(sum_scores, 6),
            'distribution_chart': distribution_chart,
            'top10_chart': top10_chart,
            'history': history
        }

    @staticmethod
    def export_csv(session_id: int, top_only: bool = False) -> str:
        """
        Menghasilkan string format CSV dari hasil PageRank untuk sesi tertentu.
        
        Args:
            session_id (int): ID Sesi crawling.
            top_only (bool): True untuk mengekspor hanya Top 10.
        """
        query = PageRankResult.query.filter_by(session_id=session_id)\
            .join(Page, PageRankResult.page_id == Page.id)\
            .order_by(PageRankResult.ranking_position.asc())

        if top_only:
            query = query.limit(10)

        results = query.all()

        output = io.StringIO()
        writer = csv.writer(output)

        # Header CSV
        writer.writerow([
            'Ranking',
            'Page ID',
            'PageRank Score',
            'URL',
            'Domain',
            'Title',
            'HTTP Status',
            'Damping Factor',
            'Iterations',
            'Calculated At'
        ])

        for r in results:
            page = r.page
            writer.writerow([
                r.ranking_position,
                r.page_id,
                f"{r.pagerank_score:.8f}",
                page.url if page else '',
                page.domain if page else '',
                page.title if page else '',
                page.status_code if page else '',
                r.damping_factor,
                r.iterations,
                r.calculated_at.strftime('%Y-%m-%d %H:%M:%S') if r.calculated_at else ''
            ])

        return output.getvalue()

