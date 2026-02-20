"""Benchmark runner — executes load tests against a real model service.

Falls back to simulation if the target is unreachable.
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
from app.schemas import BenchmarkStartRequest, BenchmarkStatus

logger = logging.getLogger(__name__)


class BenchmarkRunner:
    """Manages a single benchmark run at a time."""

    def __init__(self) -> None:
        self._is_running = False
        self._record_id: Optional[str] = None
        self._completed = 0
        self._total = 0
        self._current_ttft = 0.0
        self._current_tps = 0.0
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()

        # accumulators for record finalization
        self._sum_ttft = 0.0
        self._sum_tps = 0.0
        self._sum_e2e = 0.0

        # API connection params
        self._target_address = ""
        self._api_key = ""
        self._model_name = ""

    def start(self, req: BenchmarkStartRequest) -> BenchmarkStatus:
        if self._is_running:
            return self.status()

        record_id = f"bench-{uuid.uuid4().hex[:8]}"
        record_name = req.record_name or f"benchmark-{record_id}"

        # Determine total requests from dataset
        total = self._resolve_dataset_size(req)

        # Create the record in DB
        db = database.SessionLocal()
        try:
            rec = TestRecordDB(
                id=record_id,
                name=record_name,
                type="benchmark",
                status="running",
                target_address=req.target_address,
                model_name=req.model_name or "unknown",
                dataset_source=req.dataset_record_id or req.dataset_source,
            )
            db.add(rec)
            db.commit()
        finally:
            db.close()

        self._record_id = record_id
        self._total = total
        self._completed = 0
        self._current_ttft = 0.0
        self._current_tps = 0.0
        self._sum_ttft = 0.0
        self._sum_tps = 0.0
        self._sum_e2e = 0.0
        self._target_address = req.target_address
        self._api_key = req.api_key
        self._model_name = req.model_name
        self._is_running = True
        self._stop_event.clear()

        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

        return self.status()

    def stop(self) -> BenchmarkStatus:
        if not self._is_running:
            return self.status()

        self._stop_event.set()
        if self._thread:
            self._thread.join(timeout=5)

        self._is_running = False
        self._finalize_record("stopped")
        return self.status()

    def status(self) -> BenchmarkStatus:
        return BenchmarkStatus(
            is_running=self._is_running,
            record_id=self._record_id,
            completed_requests=self._completed,
            total_requests=self._total,
            current_ttft=self._current_ttft,
            current_tps=self._current_tps,
        )

    # ------------------------------------------------------------------
    # Internal
    # ------------------------------------------------------------------

    def _resolve_dataset_size(self, req: BenchmarkStartRequest) -> int:
        """Determine how many requests to run."""
        if req.dataset_record_id:
            db = database.SessionLocal()
            try:
                rec = db.query(TestRecordDB).filter(TestRecordDB.id == req.dataset_record_id).first()
                if rec:
                    return rec.total_requests
            finally:
                db.close()
        return 500  # default

    def _run_loop(self) -> None:
        db = database.SessionLocal()
        real_mode = bool(self._target_address and self._model_name)
        prompts = DEFAULT_PROMPTS

        try:
            while not self._stop_event.is_set() and self._completed < self._total:
                self._completed += 1

                prompt_idx = (self._completed - 1) % len(prompts)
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

                self._current_ttft = round(sample["ttft"], 1)
                self._current_tps = round(sample["tps"], 1)
                self._sum_ttft += sample["ttft"]
                self._sum_tps += sample["tps"]
                self._sum_e2e += sample["e2e_latency"]

                db.add(PerfSampleDB(
                    record_id=self._record_id,
                    seq=self._completed,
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

                if self._completed % 20 == 0:
                    db.commit()

                # Only throttle in simulation mode
                if not real_mode:
                    self._stop_event.wait(0.1)

            db.commit()
        finally:
            db.close()

        if self._completed >= self._total:
            self._is_running = False
            self._finalize_record("completed")

    @staticmethod
    def _simulate_sample() -> dict:
        ttft = 85 + (random.random() - 0.5) * 85 * 0.4
        tps = 52 + (random.random() - 0.5) * 52 * 0.3
        tpot = 1000 / tps
        prompt_tokens = random.randint(200, 2000)
        cached_tokens = int(prompt_tokens * random.random() * 0.6)
        completion_tokens = random.randint(50, 500)
        decode_time = tpot * completion_tokens
        e2e = ttft + decode_time
        return {
            "prompt_tokens": prompt_tokens,
            "cached_tokens": cached_tokens,
            "completion_tokens": completion_tokens,
            "ttft": round(ttft, 2),
            "tpot": round(tpot, 2),
            "tps": round(tps, 2),
            "e2e_latency": round(e2e, 2),
        }

    def _finalize_record(self, final_status: str) -> None:
        db = database.SessionLocal()
        try:
            rec = db.query(TestRecordDB).filter(TestRecordDB.id == self._record_id).first()
            if rec:
                n = max(self._completed, 1)
                rec.status = final_status
                rec.total_requests = self._completed
                rec.avg_ttft = round(self._sum_ttft / n, 1)
                rec.avg_tps = round(self._sum_tps / n, 1)
                rec.avg_e2e_latency = round(self._sum_e2e / n, 1)
                rec.storage_size = self._completed * 1024
                db.commit()
        finally:
            db.close()


_runner: BenchmarkRunner | None = None


def get_benchmark_runner() -> BenchmarkRunner:
    global _runner
    if _runner is None:
        _runner = BenchmarkRunner()
    return _runner
