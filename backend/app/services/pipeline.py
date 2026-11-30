"""Phase 5 pipeline service: protected check, embed, cluster, signals, alerts, root cause."""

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
from app.llm.base import ComplaintSample, LLMAdapter
from app.models.enums import ClusterSource, EmbeddingMethod, PipelineRunStatus
from app.models.orm.clusters import Cluster
from app.models.orm.complaints import Complaint
from app.models.orm.ops import AuditLog, PipelineRun
from app.models.orm.reference import ServiceStandard
from app.models.orm.workflow import Alert, Intervention, Review
from app.services.alerts import (
    SPIKE_BASELINE_WEEKS,
    SPIKE_MIN_COUNT,
    SPIKE_SD_FLOOR,
    evaluate_cluster_alerts,
)
from app.services.audit import build_audit_entry
from app.services.clustering import cluster_complaints
from app.services.embedding import embed_texts, embed_tfidf
from app.services.rootcause import generate_cluster_root_cause
from app.services.signals import (
    FAST_CLOSE_RATIO,
    MIN_CATEGORY_CLOSED_FOR_FAST_CLOSE,
    SignalComplaintInput,
    compute_signals,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PipelineExecutionSummary:
    """Result of a single pipeline execution."""

    run: PipelineRun
    block_count: int
    largest_block_size: int
    cache_hits: int
    cache_misses: int
    llm_clusters: int
    rules_clusters: int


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
        "google-genai": _pkg_version("google-genai"),
    }


def _check_protected_clusters(db: Session, department_id: uuid.UUID | None) -> None:
    """Refuse pipeline re-run if any cluster in scope has a review or intervention."""
    cluster_q = db.query(Cluster.id)
    if department_id is not None:
        cluster_q = cluster_q.filter(Cluster.department_id == department_id)
    cluster_ids = [row[0] for row in cluster_q.all()]
    if not cluster_ids:
        return

    has_review = db.query(Review.id).filter(Review.cluster_id.in_(cluster_ids)).first()
    has_intervention = (
        db.query(Intervention.id).filter(Intervention.cluster_id.in_(cluster_ids)).first()
    )
    if has_review is not None or has_intervention is not None:
        raise AppError(
            code="PROTECTED_CLUSTERS_EXIST",
            message=(
                "Cannot re-run pipeline while clusters in scope have reviews or interventions."
            ),
            status_code=409,
        )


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
    adapter: LLMAdapter | None = None,
) -> PipelineExecutionSummary:
    """Run full Phase 5 pipeline for complaints in scope."""
    _check_protected_clusters(db, department_id)

    settings = get_settings()
    config_snapshot = {
        "embedding_model_name": settings.EMBEDDING_MODEL_NAME,
        "cluster_distance_threshold": settings.CLUSTER_DISTANCE_THRESHOLD,
        "location_dominance_threshold": settings.LOCATION_DOMINANCE_THRESHOLD,
        "repeat_window_days": settings.REPEAT_WINDOW_DAYS,
        "fast_close_ratio": FAST_CLOSE_RATIO,
        "min_category_closed_for_fast_close": MIN_CATEGORY_CLOSED_FOR_FAST_CLOSE,
        "spike_baseline_weeks": SPIKE_BASELINE_WEEKS,
        "spike_min_count": SPIKE_MIN_COUNT,
        "spike_sd_floor": SPIKE_SD_FLOOR,
        "llm_enabled": settings.LLM_ENABLED,
        "llm_model_name": settings.LLM_MODEL_NAME,
        "low_confidence_threshold": settings.LOW_CONFIDENCE_THRESHOLD,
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
        service_standards = {
            s.category_id: s.standard_days for s in db.query(ServiceStandard).all()
        }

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

        cluster_id_by_idx: dict[int, uuid.UUID] = {
            meta.cluster_index: uuid.uuid4() for meta in clustering_res.clusters
        }

        signal_inputs = [
            SignalComplaintInput(
                id=c.id,
                cluster_id=(
                    cluster_id_by_idx[clustering_res.assignments[c.id]]
                    if c.id in clustering_res.assignments
                    else None
                ),
                category_id=c.category_id,
                created_at=c.created_at,
                closed_at=c.closed_at,
                reopen_count=c.reopen_count,
            )
            for c in complaints
        ]
        signals_res = compute_signals(
            signal_inputs,
            repeat_window_days=settings.REPEAT_WINDOW_DAYS,
            service_standards_days=service_standards,
        )

        alert_candidates = evaluate_cluster_alerts(
            signal_inputs,
            signals_res.cluster_signals,
            signals_res.is_repeat_by_id,
            as_of=signals_res.as_of,
            repeat_window_days=settings.REPEAT_WINDOW_DAYS,
        )

        complaint_by_id = {c.id: c for c in complaints}
        rc_outcomes = {}
        rc_audits: list[AuditLog] = []
        llm_clusters = 0
        rules_clusters = 0

        # Sequential root-cause computation in memory (no DB transaction held open)
        for meta in clustering_res.clusters:
            cid = cluster_id_by_idx[meta.cluster_index]
            sig = signals_res.cluster_signals[cid]
            samples = [
                ComplaintSample(
                    id=mid,
                    text_redacted=complaint_by_id[mid].text_redacted,
                    created_at=complaint_by_id[mid].created_at,
                )
                for mid in meta.member_ids
            ]
            outcome = generate_cluster_root_cause(
                cluster_id=cid,
                signals=sig,
                samples=samples,
                adapter=adapter,
            )
            rc_outcomes[cid] = outcome
            rc_audits.append(outcome.audit_entry)
            if outcome.source == ClusterSource.LLM.value:
                llm_clusters += 1
            else:
                rules_clusters += 1

        # Single transaction for persistence
        existing_cluster_q = db.query(Cluster.id)
        comp_reset_q = db.query(Complaint)
        cluster_del_q = db.query(Cluster)
        if department_id is not None:
            existing_cluster_q = existing_cluster_q.filter(
                Cluster.department_id == department_id
            )
            comp_reset_q = comp_reset_q.filter(Complaint.department_id == department_id)
            cluster_del_q = cluster_del_q.filter(Cluster.department_id == department_id)

        old_cluster_ids = [row[0] for row in existing_cluster_q.all()]
        comp_reset_q.update(
            {Complaint.cluster_id: None, Complaint.is_repeat: False},
            synchronize_session=False,
        )
        if old_cluster_ids:
            db.query(Alert).filter(Alert.cluster_id.in_(old_cluster_ids)).delete(
                synchronize_session=False
            )
        cluster_del_q.delete(synchronize_session=False)

        new_clusters: list[Cluster] = []
        for meta in clustering_res.clusters:
            cid = cluster_id_by_idx[meta.cluster_index]
            sig = signals_res.cluster_signals[cid]
            out = rc_outcomes[cid]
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
                    repeat_rate=sig.repeat_rate,
                    reopen_rate=sig.reopen_rate,
                    fast_close_return_rate=sig.fast_close_return_rate,
                    root_cause_code=out.root_cause_code.value,
                    confidence=out.confidence,
                    source=out.source,
                    summary=out.summary,
                    evidence_ids=out.evidence_ids,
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
            c.cluster_id = cluster_id_by_idx[c_idx] if c_idx is not None else None
            c.is_repeat = signals_res.is_repeat_by_id.get(c.id, False)

        new_alerts = [
            Alert(
                cluster_id=a.cluster_id,
                type=a.alert_type,
                severity=a.severity,
                created_at=a.created_at,
                acknowledged=False,
            )
            for a in alert_candidates
        ]
        if new_alerts:
            db.add_all(new_alerts)
        if rc_audits:
            db.add_all(rc_audits)

        run.finished_at = datetime.now(UTC)
        run.status = PipelineRunStatus.COMPLETED.value
        run.complaints_processed = len(complaints)
        run.clusters_written = len(new_clusters)
        run.embedding_method = method.value
        run.llm_clusters = llm_clusters
        run.rules_clusters = rules_clusters

        input_digest = hashlib.sha256(
            ",".join(sorted(str(c.id) for c in complaints)).encode("utf-8")
        ).hexdigest()

        db.add(
            build_audit_entry(
                actor_id=actor_id,
                action="pipeline.run.completed",
                entity="pipeline_runs",
                entity_id=str(run.id),
                input_hash=input_digest,
                output_snapshot={
                    "complaints_processed": run.complaints_processed,
                    "clusters_written": run.clusters_written,
                    "alerts_written": len(new_alerts),
                    "embedding_method": run.embedding_method,
                    "llm_clusters": llm_clusters,
                    "rules_clusters": rules_clusters,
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
            "Pipeline run completed: run_id=%s method=%s complaints=%d clusters=%d alerts=%d",
            run.id,
            run.embedding_method,
            run.complaints_processed,
            run.clusters_written,
            len(new_alerts),
        )
        return PipelineExecutionSummary(
            run=run,
            block_count=clustering_res.block_count,
            largest_block_size=clustering_res.largest_block_size,
            cache_hits=cache_hits,
            cache_misses=cache_misses,
            llm_clusters=llm_clusters,
            rules_clusters=rules_clusters,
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
            build_audit_entry(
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
