"""
Rank fusion module for AML Agentic RAG.
Combines rankings from multiple retrieval methods using advanced fusion techniques.
"""

import logging
from typing import Optional, Dict, List, Tuple
from dataclasses import dataclass, field

from src.core.models import DocumentChunk

logger = logging.getLogger(__name__)


@dataclass
class RankedResult:
    """Result with multiple ranking scores."""

    chunk: DocumentChunk
    semantic_score: float = 0.0
    lexical_score: float = 0.0
    bm25_score: float = 0.0
    combined_score: float = 0.0
    rrf_score: float = 0.0
    final_score: float = 0.0
    rank: int = -1
    source_ranks: Dict[str, int] = field(default_factory=dict)


class RankFusion:
    """Combine rankings from multiple retrieval methods."""

    def __init__(
        self,
        semantic_weight: float = 0.4,
        lexical_weight: float = 0.3,
        bm25_weight: float = 0.3,
        use_rrf: bool = True,
        rrf_k: int = 60,
    ):
        """
        Initialize RankFusion.

        Args:
            semantic_weight: Weight for semantic search (0-1)
            lexical_weight: Weight for lexical search (0-1)
            bm25_weight: Weight for BM25 ranking (0-1)
            use_rrf: Whether to use reciprocal rank fusion
            rrf_k: K parameter for RRF (default 60)
        """
        self.semantic_weight = semantic_weight
        self.lexical_weight = lexical_weight
        self.bm25_weight = bm25_weight
        self.use_rrf = use_rrf
        self.rrf_k = rrf_k

        # Validate and normalize weights
        total_weight = semantic_weight + lexical_weight + bm25_weight
        if abs(total_weight - 1.0) > 0.01:
            logger.warning(f"Weights sum to {total_weight}, normalizing to 1.0")
            self.semantic_weight = semantic_weight / total_weight
            self.lexical_weight = lexical_weight / total_weight
            self.bm25_weight = bm25_weight / total_weight

    def normalize_scores(self, scores: List[float]) -> List[float]:
        """
        Normalize scores to 0-1 range using min-max normalization.

        Args:
            scores: List of scores

        Returns:
            Normalized scores
        """
        if not scores or len(scores) == 0:
            return scores

        min_score = min(scores)
        max_score = max(scores)
        range_score = max_score - min_score

        if range_score == 0:
            return [0.5] * len(scores)

        return [(s - min_score) / range_score for s in scores]

    def reciprocal_rank_fusion(
        self, rankings: Dict[str, List[int]]
    ) -> Dict[int, float]:
        """
        Calculate RRF scores from multiple rankings.

        Args:
            rankings: Dict mapping source name to list of chunk IDs in ranked order

        Returns:
            Dict mapping chunk ID to RRF score

        Example:
            rankings = {
                'semantic': [chunk_id1, chunk_id2, chunk_id3],
                'lexical': [chunk_id2, chunk_id1, chunk_id4]
            }
        """
        rrf_scores = {}

        for source, ranked_ids in rankings.items():
            for rank, chunk_id in enumerate(ranked_ids, 1):
                if chunk_id not in rrf_scores:
                    rrf_scores[chunk_id] = 0.0

                # RRF formula: 1 / (k + rank)
                rrf_scores[chunk_id] += 1.0 / (self.rrf_k + rank)

        return rrf_scores

    def fuse_results(
        self,
        results: List[Dict],
        apply_normalization: bool = True,
    ) -> List[RankedResult]:
        """
        Fuse multiple result sources into single ranked list.

        Args:
            results: List of result dicts from hybrid search
                Expected keys: 'chunk', 'semantic_score', 'lexical_score'
            apply_normalization: Whether to normalize scores before fusion

        Returns:
            List of RankedResult objects sorted by final score
        """
        logger.info(f"Fusing {len(results)} results from multiple sources")

        if not results:
            return []

        # Convert to RankedResult objects
        ranked_results = {}

        for result in results:
            chunk = result["chunk"]
            chunk_id = chunk.id

            if chunk_id not in ranked_results:
                ranked_results[chunk_id] = RankedResult(chunk=chunk)

            ranked_results[chunk_id].semantic_score = result.get("semantic_score", 0.0)
            ranked_results[chunk_id].lexical_score = result.get("lexical_score", 0.0)
            ranked_results[chunk_id].bm25_score = result.get("bm25_score", 0.0)

        # Normalize scores if requested
        if apply_normalization:
            semantic_scores = [r.semantic_score for r in ranked_results.values()]
            lexical_scores = [r.lexical_score for r in ranked_results.values()]
            bm25_scores = [r.bm25_score for r in ranked_results.values()]

            normalized_semantic = self.normalize_scores(semantic_scores)
            normalized_lexical = self.normalize_scores(lexical_scores)
            normalized_bm25 = self.normalize_scores(bm25_scores)

            for idx, (chunk_id, result) in enumerate(ranked_results.items()):
                result.semantic_score = normalized_semantic[idx]
                result.lexical_score = normalized_lexical[idx]
                result.bm25_score = normalized_bm25[idx]

        # Calculate combined scores using weighted average
        for result in ranked_results.values():
            result.combined_score = (
                self.semantic_weight * result.semantic_score
                + self.lexical_weight * result.lexical_score
                + self.bm25_weight * result.bm25_score
            )

        # Apply RRF if enabled
        if self.use_rrf:
            # Build rankings for RRF
            rankings = {
                "combined": sorted(
                    ranked_results.keys(),
                    key=lambda cid: ranked_results[cid].combined_score,
                    reverse=True,
                ),
            }

            rrf_scores = self.reciprocal_rank_fusion(rankings)

            for chunk_id, rrf_score in rrf_scores.items():
                ranked_results[chunk_id].rrf_score = rrf_score
                ranked_results[chunk_id].final_score = rrf_score
        else:
            # Use combined score as final score
            for result in ranked_results.values():
                result.final_score = result.combined_score

        # Sort by final score
        sorted_results = sorted(
            ranked_results.values(),
            key=lambda r: r.final_score,
            reverse=True,
        )

        # Assign ranks
        for rank, result in enumerate(sorted_results, 1):
            result.rank = rank

        logger.info(
            f"Fusion complete: {len(sorted_results)} results ranked, "
            f"top score: {sorted_results[0].final_score:.4f}"
        )

        return sorted_results

    def filter_by_threshold(
        self,
        ranked_results: List[RankedResult],
        threshold: float = 0.0,
    ) -> List[RankedResult]:
        """
        Filter results by confidence threshold.

        Args:
            ranked_results: List of RankedResult objects
            threshold: Minimum confidence score

        Returns:
            Filtered results
        """
        filtered = [r for r in ranked_results if r.final_score >= threshold]
        logger.debug(
            f"Filtered {len(ranked_results)} results by threshold {threshold}: "
            f"{len(filtered)} remain"
        )
        return filtered

    def get_top_k(
        self,
        ranked_results: List[RankedResult],
        k: int = 5,
    ) -> List[RankedResult]:
        """
        Get top K results.

        Args:
            ranked_results: List of RankedResult objects
            k: Number of top results to return

        Returns:
            Top K results
        """
        top_results = ranked_results[:k]
        logger.debug(f"Returning top {len(top_results)} results")
        return top_results

    def rerank_by_diversity(
        self,
        ranked_results: List[RankedResult],
        diversity_factor: float = 0.2,
        max_results: int = None,
    ) -> List[RankedResult]:
        """
        Re-rank results to improve diversity (avoid redundant chunks).

        Args:
            ranked_results: List of RankedResult objects
            diversity_factor: How much to penalize similar results (0-1)
            max_results: Maximum results to return

        Returns:
            Diversity-reranked results
        """
        if not ranked_results:
            return []

        reranked = []
        seen_docs = set()
        diversity_penalty = 1.0

        for result in ranked_results:
            doc_id = result.chunk.document_id

            if doc_id in seen_docs:
                # Penalize score for duplicate documents
                result.final_score *= (1.0 - diversity_factor * diversity_penalty)
                diversity_penalty = min(diversity_penalty + 0.1, 1.0)

            reranked.append(result)
            seen_docs.add(doc_id)

            if max_results and len(reranked) >= max_results:
                break

        # Re-sort by penalized scores
        reranked.sort(key=lambda r: r.final_score, reverse=True)

        logger.debug(
            f"Diversity re-ranking applied: {len(reranked)} results, "
            f"{len(seen_docs)} unique documents"
        )

        return reranked

    def to_dict(self, ranked_result: RankedResult) -> Dict:
        """Convert RankedResult to dictionary for JSON serialization."""
        return {
            "chunk_id": ranked_result.chunk.id,
            "chunk_text": ranked_result.chunk.chunk_text[:200],
            "document_id": ranked_result.chunk.document_id,
            "semantic_score": round(ranked_result.semantic_score, 4),
            "lexical_score": round(ranked_result.lexical_score, 4),
            "bm25_score": round(ranked_result.bm25_score, 4),
            "combined_score": round(ranked_result.combined_score, 4),
            "rrf_score": round(ranked_result.rrf_score, 4),
            "final_score": round(ranked_result.final_score, 4),
            "rank": ranked_result.rank,
        }
