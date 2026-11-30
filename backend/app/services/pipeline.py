"""Minimal Phase 4 pipeline service: select -> embed -> cluster -> persist -> audit."""

from __future__ import annotations

import hashlib
import logging
import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib.metadata import PackageNotFoundError, version

import numpy as np
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.models.enums import EmbeddingMethod, PipelineRunStatus
from app.models.orm.clusters import Cluster
from app.models.orm.complaints import Complaint
from app.models.orm.ops import AuditLog, PipelineRun
from app.services.clustering import cluster_complaints
from app.services.embedding import embed_texts, embed_tfidf

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PipelineExecutionSummary:
    """Result of a single pipeline execution."""

    run: PipelineRun
    block_count: int
    largest_block_size: int
    cache_hits: int
    cache_misses: int


def _pkg_version(name: str) -> str:
    try:
        return version(name)
    except PackageNotFoundError:
        return "not-installed"


def _library_versions() -> dict[str, str]:
    return {
        "numpy": _pkg_version("numpy"),
        "scikit-learn": _pkg_version("scikit-learn"),
        "sentence-transformers": _pkg_version("sentence-transformers"),
    }


def _embed_for_clustering(
    complaints: list[Complaint],
) -> tuple[list[np.ndarray] | np.ndarray, EmbeddingMethod, int, int]:
    """Embed complaints using model+cache, or per-block TF-IDF on fallback."""
    if not complaints:
        return np.empty((0, 0), dtype=np.float32), EmbeddingMethod.TFIDF, 0, 0

    texts = [c.text_redacted for c in complaints]
    emb_result = embed_texts(texts)
    if emb_result.method == EmbeddingMethod.MODEL:
        return (
            emb_result.vectors,
            EmbeddingMethod.MODEL,
            emb_result.cache_hits,
            emb_result.cache_misses,
        )

    # TF-IDF fallback: fit per (department_id, category_id) block at cluster time
    block_positions: dict[tuple[uuid.UUID, uuid.UUID], list[int]] = defaultdict(list)
    for idx, c in enumerate(complaints):
        block_positions[(c.department_id, c.category_id)].append(idx)

    per_item_vectors: list[np.ndarray] = [np.empty(0, dtype=np.float32)] * len(complaints)
    for pos_list in block_positions.values():
        block_texts = [complaints[i].text_redacted for i in pos_list]
        block_vecs = embed_tfidf(block_texts)
        for local_i, orig_idx in enumerate(pos_list):
            per_item_vectors[orig_idx] = block_vecs[local_i]

    return per_item_vectors, EmbeddingMethod.TFIDF, 0, len(complaints)


def run_pipeline(
    db: Session,
    *,
    triggered_by: uuid.UUID,
    actor_id: uuid.UUID | None,
    department_id: uuid.UUID | None = None,
) -> PipelineExecutionSummary:
    """Run embed + cluster pipeline for complaints in scope."""
    settings = get_settings()
    config_snapshot = {
        "embedding_model_name": settings.EMBEDDING_MODEL_NAME,
        "cluster_distance_threshold": settings.CLUSTER_DISTANCE_THRESHOLD,
        "location_dominance_threshold": settings.LOCATION_DOMINANCE_THRESHOLD,
        "random_seed": settings.RANDOM_SEED,
        "department_scope": str(department_id) if department_id else None,
    }
    lib_versions = _library_versions()

    run = PipelineRun(
        started_at=datetime.now(UTC),
        finished_at=None,
        status=PipelineRunStatus.RUNNING.value,
        triggered_by=triggered_by,
        complaints_processed=0,
        clusters_written=0,
        embedding_method=EmbeddingMethod.TFIDF.value,
        llm_clusters=0,
        rules_clusters=0,
        config_snapshot=config_snapshot,
        library_versions=lib_versions,
        error_code=None,
    )
    db.add(run)
    db.commit()
    db.refresh(run)

    try:
        query = db.query(Complaint)
        if department_id is not None:
            query = query.filter(Complaint.department_id == department_id)
        complaints = query.all()

        vectors, method, cache_hits, cache_misses = _embed_for_clustering(complaints)

        clustering_res = cluster_complaints(
            ids=[c.id for c in complaints],
            vectors=vectors,
            department_ids=[c.department_id for c in complaints],
            category_ids=[c.category_id for c in complaints],
            districts=[c.district for c in complaints],
            blocks=[c.block for c in complaints],
            wards=[c.ward for c in complaints],
            created_ats=[c.created_at for c in complaints],
            distance_threshold=settings.CLUSTER_DISTANCE_THRESHOLD,
            location_dominance_threshold=settings.LOCATION_DOMINANCE_THRESHOLD,
            random_seed=settings.RANDOM_SEED,
        )

        # Replace clusters and reset complaint cluster_id within scope in one transaction
        comp_reset_q = db.query(Complaint)
        cluster_del_q = db.query(Cluster)
        if department_id is not None:
            comp_reset_q = comp_reset_q.filter(Complaint.department_id == department_id)
            cluster_del_q = cluster_del_q.filter(Cluster.department_id == department_id)

        comp_reset_q.update({Complaint.cluster_id: None}, synchronize_session=False)
        cluster_del_q.delete(synchronize_session=False)

        cluster_id_by_idx: dict[int, uuid.UUID] = {}
        new_clusters: list[Cluster] = []
        for meta in clustering_res.clusters:
            cid = uuid.uuid4()
            cluster_id_by_idx[meta.cluster_index] = cid
            new_clusters.append(
                Cluster(
                    id=cid,
                    department_id=meta.department_id,
                    category_id=meta.category_id,
                    district=meta.district,
                    block=meta.block,
                    ward=meta.ward,
                    location_level=meta.location_level,
                    location_share=meta.location_share,
                    size=meta.size,
                    repeat_rate=None,
                    reopen_rate=None,
                    fast_close_return_rate=None,
                    root_cause_code=None,
                    confidence=None,
                    source=None,
                    summary=None,
                    evidence_ids=None,
                    first_seen=meta.first_seen,
                    last_seen=meta.last_seen,
                    status=meta.status,
                )
            )

        if new_clusters:
            db.add_all(new_clusters)
            db.flush()

        for c in complaints:
            c_idx = clustering_res.assignments.get(c.id)
            if c_idx is not None:
                c.cluster_id = cluster_id_by_idx[c_idx]

        run.finished_at = datetime.now(UTC)
        run.status = PipelineRunStatus.COMPLETED.value
        run.complaints_processed = len(complaints)
        run.clusters_written = len(new_clusters)
        run.embedding_method = method.value

        input_digest = hashlib.sha256(
            ",".join(sorted(str(c.id) for c in complaints)).encode("utf-8")
        ).hexdigest()

        db.add(
            AuditLog(
                timestamp=datetime.now(UTC),
                actor_id=actor_id,
                action="pipeline.run.completed",
                entity="pipeline_runs",
                entity_id=str(run.id),
                input_hash=input_digest,
                output_snapshot={
                    "complaints_processed": run.complaints_processed,
                    "clusters_written": run.clusters_written,
                    "embedding_method": run.embedding_method,
                    "block_count": clustering_res.block_count,
                    "largest_block_size": clustering_res.largest_block_size,
                    "cache_hits": cache_hits,
                    "cache_misses": cache_misses,
                },
            )
        )
        db.commit()
        db.refresh(run)

        logger.info(
            "Pipeline run completed: run_id=%s method=%s complaints=%d clusters=%d",
            run.id,
            run.embedding_method,
            run.complaints_processed,
            run.clusters_written,
        )
        return PipelineExecutionSummary(
            run=run,
            block_count=clustering_res.block_count,
            largest_block_size=clustering_res.largest_block_size,
            cache_hits=cache_hits,
            cache_misses=cache_misses,
        )
    except Exception as exc:
        db.rollback()
        err_code = exc.code if isinstance(exc, AppError) else type(exc).__name__
        failed_run = db.query(PipelineRun).filter(PipelineRun.id == run.id).first()
        if failed_run is not None:
            failed_run.finished_at = datetime.now(UTC)
            failed_run.status = PipelineRunStatus.FAILED.value
            failed_run.error_code = err_code
        db.add(
            AuditLog(
                timestamp=datetime.now(UTC),
                actor_id=actor_id,
                action="pipeline.run.failed",
                entity="pipeline_runs",
                entity_id=str(run.id),
                input_hash=None,
                output_snapshot={"error_code": err_code},
            )
        )
        db.commit()
        logger.error("Pipeline run failed: run_id=%s error_code=%s", run.id, err_code)
        if isinstance(exc, AppError):
            raise
        raise AppError(
            code="PIPELINE_FAILED",
            message="Pipeline execution failed",
            status_code=500,
        ) from exc
