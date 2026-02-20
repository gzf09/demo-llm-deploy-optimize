"""Pydantic schemas for all non-deploy features."""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Test Record
# ---------------------------------------------------------------------------

class RecordOut(BaseModel):
    id: str
    name: str
    type: str
    status: str
    created_at: datetime
    target_address: str = ""
    model_name: str = ""
    dataset_source: str = ""
    total_requests: int = 0
    avg_ttft: float = 0.0
    avg_tps: float = 0.0
    avg_e2e_latency: float = 0.0
    storage_size: int = 0

    model_config = {"from_attributes": True}


class RecordUpdate(BaseModel):
    name: Optional[str] = None


class RecordListResponse(BaseModel):
    items: List[RecordOut]
    total: int
    page: int
    page_size: int


# ---------------------------------------------------------------------------
# Performance Sample
# ---------------------------------------------------------------------------

class SampleOut(BaseModel):
    seq: int
    prompt_tokens: int = 0
    cached_tokens: int = 0
    completion_tokens: int = 0
    ttft: float = 0.0
    tpot: float = 0.0
    tps: float = 0.0
    e2e_latency: float = 0.0
    arrival_time: Optional[datetime] = None
    finish_time: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ---------------------------------------------------------------------------
# Proxy Config
# ---------------------------------------------------------------------------

class ProxyConfig(BaseModel):
    listen_port: int = Field(default=10080, ge=1024, le=65535)
    admin_port: int = Field(default=10081, ge=1024, le=65535)
    backend_addresses: List[str] = Field(default=["http://127.0.0.1:8000"])
    api_key: str = ""
    tokenizer_path: str = ""
    timeout: int = Field(default=30, ge=1, le=300)
    stream_forwarding: bool = True


class ProxyStatus(BaseModel):
    running: bool = False
    config: ProxyConfig = ProxyConfig()
    uptime_seconds: float = 0.0
    connection_ok: Optional[bool] = None


# ---------------------------------------------------------------------------
# Capture
# ---------------------------------------------------------------------------

class CaptureStartRequest(BaseModel):
    target_address: str = ""
    api_key: str = ""
    model_name: str = ""
    mode: str = Field(default="by_count", pattern="^(by_count|by_time)$")
    count: int = Field(default=500, ge=1, le=100000)
    duration_hours: float = Field(default=1.0, ge=0.01, le=168)
    record_content: bool = True
    record_name: str = ""


class CaptureStatus(BaseModel):
    is_capturing: bool = False
    record_id: Optional[str] = None
    captured_count: int = 0
    target_count: int = 0
    avg_ttft: float = 0.0
    avg_tps: float = 0.0
    avg_e2e: float = 0.0
    cache_hit_rate: float = 0.0


# ---------------------------------------------------------------------------
# Benchmark
# ---------------------------------------------------------------------------

class BenchmarkStartRequest(BaseModel):
    target_address: str = Field(..., min_length=1)
    api_key: str = ""
    model_name: str = ""
    dataset_source: str = Field(default="captured")
    dataset_record_id: Optional[str] = None
    mode: str = Field(default="replay", pattern="^(replay|rpm)$")
    rpm: int = Field(default=60, ge=1, le=10000)
    record_name: str = ""


class BenchmarkStatus(BaseModel):
    is_running: bool = False
    record_id: Optional[str] = None
    completed_requests: int = 0
    total_requests: int = 0
    current_ttft: float = 0.0
    current_tps: float = 0.0


# ---------------------------------------------------------------------------
# Comparison
# ---------------------------------------------------------------------------

class CompareRequest(BaseModel):
    baseline_record_id: str
    optimized_record_id: str


class CompareResult(BaseModel):
    baseline_id: str
    optimized_id: str
    baseline_name: str = ""
    optimized_name: str = ""
    ttft_improvement: float = 0.0
    tps_improvement: float = 0.0
    e2e_improvement: float = 0.0
    tpot_improvement: float = 0.0
    baseline_avg_ttft: float = 0.0
    optimized_avg_ttft: float = 0.0
    baseline_avg_tps: float = 0.0
    optimized_avg_tps: float = 0.0
    baseline_avg_e2e: float = 0.0
    optimized_avg_e2e: float = 0.0
    request_count_mismatch: bool = False
