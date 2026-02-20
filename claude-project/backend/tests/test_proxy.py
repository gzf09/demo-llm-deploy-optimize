"""Tests for Proxy service config endpoints."""

from __future__ import annotations

from unittest.mock import patch

import pytest


class TestProxyStatus:
    def test_initial_status(self, client):
        resp = client.get("/api/proxy/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["running"] is False
        assert data["uptime_seconds"] == 0.0


class TestProxyConfig:
    def test_get_default_config(self, client):
        resp = client.get("/api/proxy/config")
        assert resp.status_code == 200
        data = resp.json()
        assert data["listen_port"] == 10080
        assert data["admin_port"] == 10081
        assert data["stream_forwarding"] is True

    def test_update_config(self, client):
        new_cfg = {
            "listen_port": 9090,
            "admin_port": 9091,
            "backend_addresses": ["http://10.0.1.100:8000", "http://10.0.1.101:8000"],
            "api_key": "sk-test123",
            "tokenizer_path": "/data/tokenizer",
            "timeout": 60,
            "stream_forwarding": False,
        }
        resp = client.put("/api/proxy/config", json=new_cfg)
        assert resp.status_code == 200
        data = resp.json()
        assert data["listen_port"] == 9090
        assert len(data["backend_addresses"]) == 2
        assert data["api_key"] == "sk-test123"
        assert data["stream_forwarding"] is False

        # Verify persisted
        resp2 = client.get("/api/proxy/config")
        assert resp2.json()["listen_port"] == 9090

    def test_invalid_port(self, client):
        resp = client.put("/api/proxy/config", json={"listen_port": 80})
        assert resp.status_code == 422


class TestProxyStartStop:
    def test_start(self, client):
        resp = client.post("/api/proxy/start")
        assert resp.status_code == 200
        data = resp.json()
        assert data["running"] is True

    def test_stop(self, client):
        client.post("/api/proxy/start")
        resp = client.post("/api/proxy/stop")
        assert resp.status_code == 200
        data = resp.json()
        assert data["running"] is False

    def test_start_then_status(self, client):
        client.post("/api/proxy/start")
        resp = client.get("/api/proxy/status")
        data = resp.json()
        assert data["running"] is True
        assert data["uptime_seconds"] >= 0


class TestProxyTestConnection:
    @patch("app.proxy.test_model_connection")
    def test_connection_with_backends(self, mock_test, client):
        mock_test.return_value = {
            "success": True,
            "models": ["Qwen2.5-72B-Instruct"],
            "error": "",
        }
        resp = client.post("/api/proxy/test-connection")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is True
        assert "Qwen2.5-72B-Instruct" in data["models"]

    def test_connection_no_backends(self, client):
        client.put("/api/proxy/config", json={
            "listen_port": 10080,
            "admin_port": 10081,
            "backend_addresses": [],
            "timeout": 30,
            "stream_forwarding": True,
        })
        resp = client.post("/api/proxy/test-connection")
        assert resp.json()["success"] is False

    @patch("app.proxy.test_model_connection")
    def test_connection_failure(self, mock_test, client):
        mock_test.return_value = {
            "success": False,
            "models": [],
            "error": "Connection refused",
        }
        resp = client.post("/api/proxy/test-connection")
        assert resp.status_code == 200
        data = resp.json()
        assert data["success"] is False
        assert "Connection refused" in data["error"]
