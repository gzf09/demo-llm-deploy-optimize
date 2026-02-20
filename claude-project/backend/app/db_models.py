"""SQLAlchemy ORM models."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import Column, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from app.database import Base


class TestRecordDB(Base):
    """A test record — either a capture session or a benchmark run."""

    __tablename__ = "test_records"

    id = Column(String, primary_key=True)
    name = Column(String, nullable=False)
    type = Column(String, nullable=False)  # "capture" | "benchmark"
    status = Column(String, default="running")  # "running" | "completed" | "stopped"
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    target_address = Column(String, default="")
    model_name = Column(String, default="")
    dataset_source = Column(String, default="")
    total_requests = Column(Integer, default=0)
    avg_ttft = Column(Float, default=0.0)
    avg_tps = Column(Float, default=0.0)
    avg_e2e_latency = Column(Float, default=0.0)
    storage_size = Column(Integer, default=0)

    samples = relationship("PerfSampleDB", back_populates="record", cascade="all, delete-orphan")


class PerfSampleDB(Base):
    """A single performance measurement sample within a test record."""

    __tablename__ = "perf_samples"

    id = Column(Integer, primary_key=True, autoincrement=True)
    record_id = Column(String, ForeignKey("test_records.id", ondelete="CASCADE"), nullable=False)
    seq = Column(Integer, nullable=False)
    prompt_tokens = Column(Integer, default=0)
    cached_tokens = Column(Integer, default=0)
    completion_tokens = Column(Integer, default=0)
    ttft = Column(Float, default=0.0)
    tpot = Column(Float, default=0.0)
    tps = Column(Float, default=0.0)
    e2e_latency = Column(Float, default=0.0)
    arrival_time = Column(DateTime)
    finish_time = Column(DateTime)

    record = relationship("TestRecordDB", back_populates="samples")
