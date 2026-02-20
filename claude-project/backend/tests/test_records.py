"""Tests for Records CRUD endpoints."""

from __future__ import annotations

import json

import pytest

from app.db_models import PerfSampleDB, TestRecordDB


def _seed_records(db, count=5):
    """Insert test records into the DB."""
    records = []
    for i in range(count):
        rec = TestRecordDB(
            id=f"rec-{i:03d}",
            name=f"Test Record {i}",
            type="capture" if i % 2 == 0 else "benchmark",
            status=["running", "completed", "stopped"][i % 3],
            total_requests=(i + 1) * 100,
            avg_ttft=300 - i * 20,
            avg_tps=25 + i * 5,
            avg_e2e_latency=2000 - i * 100,
            storage_size=(i + 1) * 1024 * 1024,
        )
        db.add(rec)
        records.append(rec)
    db.commit()
    return records


def _seed_samples(db, record_id, count=3):
    for i in range(count):
        db.add(PerfSampleDB(
            record_id=record_id,
            seq=i + 1,
            prompt_tokens=500 + i * 100,
            cached_tokens=100,
            completion_tokens=200,
            ttft=300.0 + i,
            tpot=35.0,
            tps=28.5,
            e2e_latency=2000.0 + i * 50,
        ))
    db.commit()


class TestListRecords:
    def test_empty_list(self, client):
        resp = client.get("/api/records")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] == 0
        assert data["items"] == []

    def test_list_all(self, client, db):
        _seed_records(db, 5)
        resp = client.get("/api/records")
        data = resp.json()
        assert data["total"] == 5
        assert len(data["items"]) == 5

    def test_search_filter(self, client, db):
        _seed_records(db, 5)
        resp = client.get("/api/records?search=Record 2")
        data = resp.json()
        assert data["total"] == 1
        assert data["items"][0]["name"] == "Test Record 2"

    def test_type_filter(self, client, db):
        _seed_records(db, 5)
        resp = client.get("/api/records?type=capture")
        data = resp.json()
        assert all(r["type"] == "capture" for r in data["items"])

    def test_status_filter(self, client, db):
        _seed_records(db, 5)
        resp = client.get("/api/records?status=completed")
        data = resp.json()
        assert all(r["status"] == "completed" for r in data["items"])

    def test_pagination(self, client, db):
        _seed_records(db, 15)
        resp = client.get("/api/records?page=1&page_size=5")
        data = resp.json()
        assert data["total"] == 15
        assert len(data["items"]) == 5
        assert data["page"] == 1

        resp2 = client.get("/api/records?page=3&page_size=5")
        data2 = resp2.json()
        assert len(data2["items"]) == 5

    def test_sort_by_avg_ttft(self, client, db):
        _seed_records(db, 5)
        resp = client.get("/api/records?sort_by=avg_ttft&sort_order=asc")
        data = resp.json()
        ttfts = [r["avg_ttft"] for r in data["items"]]
        assert ttfts == sorted(ttfts)


class TestGetRecord:
    def test_found(self, client, db):
        _seed_records(db, 1)
        resp = client.get("/api/records/rec-000")
        assert resp.status_code == 200
        assert resp.json()["id"] == "rec-000"

    def test_not_found(self, client):
        resp = client.get("/api/records/nonexistent")
        assert resp.status_code == 404


class TestUpdateRecord:
    def test_rename(self, client, db):
        _seed_records(db, 1)
        resp = client.put("/api/records/rec-000", json={"name": "Renamed"})
        assert resp.status_code == 200
        assert resp.json()["name"] == "Renamed"

    def test_rename_not_found(self, client):
        resp = client.put("/api/records/nope", json={"name": "X"})
        assert resp.status_code == 404

    def test_rename_no_name(self, client, db):
        _seed_records(db, 1)
        resp = client.put("/api/records/rec-000", json={})
        assert resp.status_code == 400


class TestDeleteRecord:
    def test_delete_success(self, client, db):
        _seed_records(db, 1)
        resp = client.delete("/api/records/rec-000")
        assert resp.status_code == 200
        assert resp.json()["status"] == "deleted"

        # Verify gone
        resp2 = client.get("/api/records/rec-000")
        assert resp2.status_code == 404

    def test_delete_not_found(self, client):
        resp = client.delete("/api/records/nope")
        assert resp.status_code == 404


class TestSamples:
    def test_get_samples(self, client, db):
        _seed_records(db, 1)
        _seed_samples(db, "rec-000", 3)
        resp = client.get("/api/records/rec-000/samples")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 3
        assert data[0]["seq"] == 1

    def test_samples_record_not_found(self, client):
        resp = client.get("/api/records/nope/samples")
        assert resp.status_code == 404


class TestExport:
    def test_export_json(self, client, db):
        _seed_records(db, 1)
        _seed_samples(db, "rec-000", 2)
        resp = client.get("/api/records/rec-000/export?format=json")
        assert resp.status_code == 200
        data = json.loads(resp.text)
        assert len(data) == 2

    def test_export_csv(self, client, db):
        _seed_records(db, 1)
        _seed_samples(db, "rec-000", 2)
        resp = client.get("/api/records/rec-000/export?format=csv")
        assert resp.status_code == 200
        assert "seq" in resp.text
        lines = resp.text.strip().split("\n")
        assert len(lines) == 3  # header + 2 rows

    def test_export_not_found(self, client):
        resp = client.get("/api/records/nope/export")
        assert resp.status_code == 404
