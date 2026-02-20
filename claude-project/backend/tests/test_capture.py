"""Tests for Capture (Performance Analysis) endpoints."""

from __future__ import annotations

import time

import pytest


class TestCaptureStatus:
    def test_initial_status(self, client):
        resp = client.get("/api/capture/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["is_capturing"] is False
        assert data["captured_count"] == 0


class TestCaptureStartStop:
    def test_start_capture(self, client):
        resp = client.post("/api/capture/start", json={
            "mode": "by_count",
            "count": 10,
            "record_content": True,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["is_capturing"] is True
        assert data["record_id"] is not None
        assert data["target_count"] == 10

        # Let it run a bit
        time.sleep(0.5)

        # Check status — should have captured some
        resp2 = client.get("/api/capture/status")
        data2 = resp2.json()
        assert data2["captured_count"] > 0

        # Stop
        resp3 = client.post("/api/capture/stop")
        data3 = resp3.json()
        assert data3["is_capturing"] is False

    def test_stop_when_not_capturing(self, client):
        resp = client.post("/api/capture/stop")
        assert resp.status_code == 200
        data = resp.json()
        assert data["is_capturing"] is False

    def test_start_creates_record(self, client, db):
        resp = client.post("/api/capture/start", json={
            "mode": "by_count",
            "count": 5,
            "record_name": "my-capture",
        })
        record_id = resp.json()["record_id"]

        # Wait a bit for capture to generate data, then stop
        time.sleep(1.5)
        client.post("/api/capture/stop")

        # Verify the record exists in DB (via records API)
        resp2 = client.get(f"/api/records/{record_id}")
        assert resp2.status_code == 200
        data = resp2.json()
        assert data["type"] == "capture"
        assert data["total_requests"] > 0

    def test_capture_by_time_mode(self, client):
        resp = client.post("/api/capture/start", json={
            "mode": "by_time",
            "duration_hours": 0.01,
        })
        assert resp.status_code == 200
        assert resp.json()["is_capturing"] is True
        client.post("/api/capture/stop")

    def test_invalid_mode(self, client):
        resp = client.post("/api/capture/start", json={
            "mode": "invalid",
        })
        assert resp.status_code == 422
