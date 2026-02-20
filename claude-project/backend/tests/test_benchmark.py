"""Tests for Benchmark endpoints."""

from __future__ import annotations

import time

import pytest

from app.db_models import TestRecordDB


class TestBenchmarkStatus:
    def test_initial_status(self, client):
        resp = client.get("/api/benchmark/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["is_running"] is False
        assert data["completed_requests"] == 0


class TestBenchmarkStartStop:
    def test_start_benchmark(self, client):
        resp = client.post("/api/benchmark/start", json={
            "target_address": "http://10.0.1.101:10001",
            "mode": "replay",
            "record_name": "bench-test",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["is_running"] is True
        assert data["record_id"] is not None

        # Let it run
        time.sleep(0.5)

        # Check live status
        resp2 = client.get("/api/benchmark/status")
        data2 = resp2.json()
        assert data2["completed_requests"] > 0

        # Stop
        resp3 = client.post("/api/benchmark/stop")
        data3 = resp3.json()
        assert data3["is_running"] is False

    def test_stop_when_not_running(self, client):
        resp = client.post("/api/benchmark/stop")
        assert resp.status_code == 200
        assert resp.json()["is_running"] is False

    def test_benchmark_creates_record(self, client, db):
        resp = client.post("/api/benchmark/start", json={
            "target_address": "http://10.0.1.101:10001",
            "mode": "rpm",
            "rpm": 100,
            "record_name": "rpm-test",
        })
        record_id = resp.json()["record_id"]
        time.sleep(1)
        client.post("/api/benchmark/stop")

        # Verify record via API
        resp2 = client.get(f"/api/records/{record_id}")
        assert resp2.status_code == 200
        data = resp2.json()
        assert data["type"] == "benchmark"
        assert data["total_requests"] > 0

    def test_missing_target_address(self, client):
        resp = client.post("/api/benchmark/start", json={
            "mode": "replay",
        })
        assert resp.status_code == 422

    def test_benchmark_with_dataset_record(self, client, db):
        # Seed a source record
        db.add(TestRecordDB(
            id="src-001", name="source", type="capture",
            status="completed", total_requests=50,
        ))
        db.commit()

        resp = client.post("/api/benchmark/start", json={
            "target_address": "http://10.0.1.101:10001",
            "dataset_source": "captured",
            "dataset_record_id": "src-001",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["total_requests"] == 50

        client.post("/api/benchmark/stop")
