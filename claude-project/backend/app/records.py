"""Records CRUD operations."""

from __future__ import annotations

import csv
import io
import json
from typing import Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.db_models import PerfSampleDB, TestRecordDB
from app.schemas import RecordListResponse, RecordOut, SampleOut


def list_records(
    db: Session,
    *,
    search: str = "",
    type_filter: str = "",
    status_filter: str = "",
    sort_by: str = "created_at",
    sort_order: str = "desc",
    page: int = 1,
    page_size: int = 10,
) -> RecordListResponse:
    q = db.query(TestRecordDB)

    if search:
        q = q.filter(TestRecordDB.name.contains(search))
    if type_filter:
        q = q.filter(TestRecordDB.type == type_filter)
    if status_filter:
        q = q.filter(TestRecordDB.status == status_filter)

    total = q.count()

    # Sort
    col = getattr(TestRecordDB, sort_by, TestRecordDB.created_at)
    if sort_order == "desc":
        q = q.order_by(desc(col))
    else:
        q = q.order_by(col)

    items = q.offset((page - 1) * page_size).limit(page_size).all()
    return RecordListResponse(
        items=[RecordOut.model_validate(r) for r in items],
        total=total,
        page=page,
        page_size=page_size,
    )


def get_record(db: Session, record_id: str) -> Optional[TestRecordDB]:
    return db.query(TestRecordDB).filter(TestRecordDB.id == record_id).first()


def update_record(db: Session, record_id: str, name: str) -> Optional[TestRecordDB]:
    rec = get_record(db, record_id)
    if rec is None:
        return None
    rec.name = name
    db.commit()
    db.refresh(rec)
    return rec


def delete_record(db: Session, record_id: str) -> bool:
    rec = get_record(db, record_id)
    if rec is None:
        return False
    db.delete(rec)
    db.commit()
    return True


def get_samples(db: Session, record_id: str) -> list[SampleOut]:
    samples = (
        db.query(PerfSampleDB)
        .filter(PerfSampleDB.record_id == record_id)
        .order_by(PerfSampleDB.seq)
        .all()
    )
    return [SampleOut.model_validate(s) for s in samples]


def export_record(db: Session, record_id: str, fmt: str = "json") -> Optional[str]:
    """Export samples as JSON or CSV string."""
    rec = get_record(db, record_id)
    if rec is None:
        return None

    samples = (
        db.query(PerfSampleDB)
        .filter(PerfSampleDB.record_id == record_id)
        .order_by(PerfSampleDB.seq)
        .all()
    )

    rows = []
    for s in samples:
        rows.append({
            "seq": s.seq,
            "prompt_tokens": s.prompt_tokens,
            "cached_tokens": s.cached_tokens,
            "completion_tokens": s.completion_tokens,
            "ttft": s.ttft,
            "tpot": s.tpot,
            "tps": s.tps,
            "e2e_latency": s.e2e_latency,
            "arrival_time": s.arrival_time.isoformat() if s.arrival_time else "",
            "finish_time": s.finish_time.isoformat() if s.finish_time else "",
        })

    if fmt == "csv":
        if not rows:
            return ""
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
        return buf.getvalue()

    return json.dumps(rows, indent=2, ensure_ascii=False)
