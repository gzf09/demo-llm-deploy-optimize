"""Tests for Comparison endpoints."""

from __future__ import annotations

import pytest

from app.db_models import TestRecordDB


def _seed_compare_records(db):
    """Create baseline and optimized records for comparison."""
    baseline = TestRecordDB(
        id="base-001", name="Baseline", type="capture", status="completed",
        total_requests=500, avg_ttft=320.0, avg_tps=28.0, avg_e2e_latency=2500.0,
    )
    optimized = TestRecordDB(
        id="opt-001", name="Optimized", type="benchmark", status="completed",
        total_requests=500, avg_ttft=85.0, avg_tps=52.0, avg_e2e_latency=980.0,
    )
    db.add(baseline)
    db.add(optimized)
    db.commit()
    return baseline, optimized


class TestCompare:
    def test_compare_success(self, client, db):
        _seed_compare_records(db)
        resp = client.post("/api/compare", json={
            "baseline_record_id": "base-001",
            "optimized_record_id": "opt-001",
        })
        assert resp.status_code == 200
        data = resp.json()

        # TTFT improved (320 → 85, ~73% reduction)
        assert data["ttft_improvement"] > 70
        # TPS improved (28 → 52, ~85% increase)
        assert data["tps_improvement"] > 80
        # E2E improved (2500 → 980, ~60% reduction)
        assert data["e2e_improvement"] > 55
        # TPOT improved
        assert data["tpot_improvement"] > 0

        assert data["baseline_name"] == "Baseline"
        assert data["optimized_name"] == "Optimized"
        assert data["request_count_mismatch"] is False

    def test_compare_request_count_mismatch(self, client, db):
        db.add(TestRecordDB(
            id="a", name="A", type="capture", status="completed",
            total_requests=500, avg_ttft=300.0, avg_tps=28.0, avg_e2e_latency=2000.0,
        ))
        db.add(TestRecordDB(
            id="b", name="B", type="benchmark", status="completed",
            total_requests=300, avg_ttft=100.0, avg_tps=50.0, avg_e2e_latency=800.0,
        ))
        db.commit()

        resp = client.post("/api/compare", json={
            "baseline_record_id": "a",
            "optimized_record_id": "b",
        })
        assert resp.status_code == 200
        assert resp.json()["request_count_mismatch"] is True

    def test_compare_baseline_not_found(self, client, db):
        db.add(TestRecordDB(
            id="opt-001", name="Opt", type="benchmark", status="completed",
            total_requests=100, avg_ttft=100.0, avg_tps=50.0, avg_e2e_latency=500.0,
        ))
        db.commit()
        resp = client.post("/api/compare", json={
            "baseline_record_id": "nope",
            "optimized_record_id": "opt-001",
        })
        assert resp.status_code == 404

    def test_compare_optimized_not_found(self, client, db):
        db.add(TestRecordDB(
            id="base-001", name="Base", type="capture", status="completed",
            total_requests=100, avg_ttft=300.0, avg_tps=28.0, avg_e2e_latency=2000.0,
        ))
        db.commit()
        resp = client.post("/api/compare", json={
            "baseline_record_id": "base-001",
            "optimized_record_id": "nope",
        })
        assert resp.status_code == 404

    def test_compare_zero_values(self, client, db):
        db.add(TestRecordDB(
            id="z1", name="Z1", type="capture", status="completed",
            total_requests=10, avg_ttft=0.0, avg_tps=0.0, avg_e2e_latency=0.0,
        ))
        db.add(TestRecordDB(
            id="z2", name="Z2", type="benchmark", status="completed",
            total_requests=10, avg_ttft=100.0, avg_tps=50.0, avg_e2e_latency=500.0,
        ))
        db.commit()
        resp = client.post("/api/compare", json={
            "baseline_record_id": "z1",
            "optimized_record_id": "z2",
        })
        assert resp.status_code == 200
        # Should handle zero division gracefully
        data = resp.json()
        assert data["ttft_improvement"] == 0.0


class TestExportPdf:
    def test_export_pdf_success(self, client, db):
        _seed_compare_records(db)
        resp = client.post("/api/compare/export-pdf", json={
            "baseline_record_id": "base-001",
            "optimized_record_id": "opt-001",
        })
        assert resp.status_code == 200
        assert resp.headers["content-type"] == "application/pdf"
        # PDF starts with %PDF
        assert resp.content[:5] == b"%PDF-"
        assert len(resp.content) > 1000

    def test_export_pdf_not_found(self, client):
        resp = client.post("/api/compare/export-pdf", json={
            "baseline_record_id": "nope",
            "optimized_record_id": "nope2",
        })
        assert resp.status_code == 404
