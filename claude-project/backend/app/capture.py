"""Capture session manager — runs a background thread collecting perf data.

Makes real HTTP calls to the target model service when target_address and
model_name are provided.  Falls back to simulation if the service is
unreachable.
"""

from __future__ import annotations

import logging
import random
import threading
import uuid
from datetime import datetime, timezone
from typing import Optional

from app import database
from app.db_models import PerfSampleDB, TestRecordDB
from app.llm_client import DEFAULT_PROMPTS, call_chat_completion
from app.schemas import CaptureStartRequest, CaptureStatus

logger = logging.getLogger(__name__)


class CaptureManager:
    """Manages a single capture session at a time."""

    def __init__(self) -> None:
        self._is_capturing = False
        self._record_id: Optional[str] = None
        self._target_count = 0
        self._captured_count = 0
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

        # Running stats
        self._sum_ttft = 0.0
        self._sum_tps = 0.0
        self._sum_e2e = 0.0
        self._cache_hits = 0

        # API connection params
        self._target_address = ""
        self._api_key = ""
        self._model_name = ""

    def start(self, req: CaptureStartRequest) -> CaptureStatus:
        if self._is_capturing:
            return self.status()

        record_id = f"rec-{uuid.uuid4().hex[:8]}"
        record_name = req.record_name or f"capture-{record_id}"
        target_count = req.count if req.mode == "by_count" else 999999

        # Create the record in DB
        db = database.SessionLocal()
        try:
            rec = TestRecordDB(
                id=record_id,
                name=record_name,
                type="capture",
                status="running",
                target_address=req.target_address or "proxy",
                model_name=req.model_name or "unknown",
                dataset_source="live-capture",
            )
            db.add(rec)
            db.commit()
        finally:
            db.close()

        self._record_id = record_id
        self._target_count = target_count
        self._captured_count = 0
        self._sum_ttft = 0.0
        self._sum_tps = 0.0
        self._sum_e2e = 0.0
        self._cache_hits = 0
        self._target_address = req.target_address
        self._api_key = req.api_key
        self._model_name = req.model_name
        self._is_capturing = True
        self._stop_event.clear()

        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()

        return self.status()

    def stop(self) -> CaptureStatus:
        if not self._is_capturing:
            return self.status()

        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5)

        self._is_capturing = False
        self._finalize_record()
        return self.status()

    def status(self) -> CaptureStatus:
        n = max(self._captured_count, 1)
        return CaptureStatus(
            is_capturing=self._is_capturing,
            record_id=self._record_id,
            captured_count=self._captured_count,
            target_count=self._target_count,
            avg_ttft=round(self._sum_ttft / n, 1),
            avg_tps=round(self._sum_tps / n, 1),
            avg_e2e=round(self._sum_e2e / n, 1),
            cache_hit_rate=round(self._cache_hits / n * 100, 1) if n > 0 else 0.0,
        )

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _capture_loop(self) -> None:
        """Background thread that collects performance samples."""
        db = database.SessionLocal()
        real_mode = bool(self._target_address and self._model_name)
        prompts = DEFAULT_PROMPTS

        try:
            while not self._stop_event.is_set() and self._captured_count < self._target_count:
                self._captured_count += 1

                prompt_idx = (self._captured_count - 1) % len(prompts)
                messages = prompts[prompt_idx]

                sample = None
                if real_mode:
                    try:
                        sample = call_chat_completion(
                            base_url=self._target_address,
                            api_key=self._api_key,
                            model=self._model_name,
                            messages=messages,
                        )
                    except Exception as e:
                        logger.warning("Real API call failed, falling back to simulation: %s", e)
                        real_mode = False

                if sample is None:
                    sample = self._simulate_sample()

                now = datetime.now(timezone.utc)

                db.add(PerfSampleDB(
                    record_id=self._record_id,
                    seq=self._captured_count,
                    prompt_tokens=sample.get("prompt_tokens", 0),
                    cached_tokens=sample.get("cached_tokens", 0),
                    completion_tokens=sample.get("completion_tokens", 0),
                    ttft=round(sample["ttft"], 2),
                    tpot=round(sample.get("tpot", 0), 2),
                    tps=round(sample["tps"], 2),
                    e2e_latency=round(sample["e2e_latency"], 2),
                    arrival_time=now,
                    finish_time=now,
                ))

                self._sum_ttft += sample["ttft"]
                self._sum_tps += sample["tps"]
                self._sum_e2e += sample["e2e_latency"]
                if sample.get("cached_tokens", 0) > 0:
                    self._cache_hits += 1

                if self._captured_count % 20 == 0:
                    db.commit()

                # Only throttle in simulation mode
                if not real_mode:
                    self._stop_event.wait(0.1)

            db.commit()
        finally:
            db.close()

        if self._captured_count >= self._target_count:
            self._is_capturing = False
            self._finalize_record()

    def _finalize_record(self) -> None:
        db = database.SessionLocal()
        try:
            rec = db.query(TestRecordDB).filter(TestRecordDB.id == self._record_id).first()
            if rec:
                n = max(self._captured_count, 1)
                rec.status = "completed"
                rec.total_requests = self._captured_count
                rec.avg_ttft = round(self._sum_ttft / n, 1)
                rec.avg_tps = round(self._sum_tps / n, 1)
                rec.avg_e2e_latency = round(self._sum_e2e / n, 1)
                rec.storage_size = self._captured_count * 1024  # rough estimate
                db.commit()
        finally:
            db.close()

    @staticmethod
    def _simulate_sample() -> dict:
        prompt_tokens = random.randint(200, 2000)
        cached_tokens = int(prompt_tokens * random.random() * 0.6)
        completion_tokens = random.randint(50, 500)
        ttft = 320 + (random.random() - 0.5) * 320 * 0.4
        tps = 28 + (random.random() - 0.5) * 28 * 0.3
        tpot = 1000 / tps
        decode_time = tpot * completion_tokens

        return {
            "prompt_tokens": prompt_tokens,
            "cached_tokens": cached_tokens,
            "completion_tokens": completion_tokens,
            "ttft": round(ttft, 2),
            "tpot": round(tpot, 2),
            "tps": round(tps, 2),
            "e2e_latency": round(ttft + decode_time, 2),
        }


_capture_mgr: CaptureManager | None = None


def get_capture_manager() -> CaptureManager:
    global _capture_mgr
    if _capture_mgr is None:
        _capture_mgr = CaptureManager()
    return _capture_mgr
