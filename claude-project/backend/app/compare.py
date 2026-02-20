"""Comparison logic — computes improvement metrics between two test records."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from app.db_models import TestRecordDB
from app.schemas import CompareRequest, CompareResult


def compare_records(db: Session, req: CompareRequest) -> Optional[CompareResult]:
    baseline = db.query(TestRecordDB).filter(TestRecordDB.id == req.baseline_record_id).first()
    optimized = db.query(TestRecordDB).filter(TestRecordDB.id == req.optimized_record_id).first()

    if baseline is None or optimized is None:
        return None

    # Compute improvements (positive = better)
    def pct_change(old: float, new: float, lower_is_better: bool = True) -> float:
        if old == 0:
            return 0.0
        change = (old - new) / old * 100 if lower_is_better else (new - old) / old * 100
        return round(change, 1)

    ttft_imp = pct_change(baseline.avg_ttft, optimized.avg_ttft, lower_is_better=True)
    e2e_imp = pct_change(baseline.avg_e2e_latency, optimized.avg_e2e_latency, lower_is_better=True)
    tps_imp = pct_change(baseline.avg_tps, optimized.avg_tps, lower_is_better=False)

    # TPOT approximation: 1000 / TPS
    baseline_tpot = 1000 / baseline.avg_tps if baseline.avg_tps > 0 else 0
    optimized_tpot = 1000 / optimized.avg_tps if optimized.avg_tps > 0 else 0
    tpot_imp = pct_change(baseline_tpot, optimized_tpot, lower_is_better=True)

    return CompareResult(
        baseline_id=baseline.id,
        optimized_id=optimized.id,
        baseline_name=baseline.name,
        optimized_name=optimized.name,
        ttft_improvement=ttft_imp,
        tps_improvement=tps_imp,
        e2e_improvement=e2e_imp,
        tpot_improvement=tpot_imp,
        baseline_avg_ttft=baseline.avg_ttft,
        optimized_avg_ttft=optimized.avg_ttft,
        baseline_avg_tps=baseline.avg_tps,
        optimized_avg_tps=optimized.avg_tps,
        baseline_avg_e2e=baseline.avg_e2e_latency,
        optimized_avg_e2e=optimized.avg_e2e_latency,
        request_count_mismatch=baseline.total_requests != optimized.total_requests,
    )
