"""Tests for FastAPI endpoints."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from kubernetes.client.rest import ApiException

from tests.conftest import FULL_CONFIG, MINIMAL_CONFIG


# ===================================================================
# POST /api/deploy
# ===================================================================

class TestCreateDeployment:
    def test_success(self, client, mock_apps_api, mock_core_api):
        resp = client.post("/api/deploy", json=MINIMAL_CONFIG)
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "qwen-72b"
        assert data["namespace"] == "default"
        assert data["status"] == "deploying"
        assert "qwen-72b-svc" in data["service_address"]

    def test_full_config(self, client):
        resp = client.post("/api/deploy", json=FULL_CONFIG)
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "qwen-72b"
        assert data["namespace"] == "default"

    def test_missing_field_returns_422(self, client):
        resp = client.post("/api/deploy", json={"namespace": "default"})
        assert resp.status_code == 422

    def test_invalid_namespace_returns_422(self, client):
        bad = {**MINIMAL_CONFIG, "namespace": "INVALID"}
        resp = client.post("/api/deploy", json=bad)
        assert resp.status_code == 422

    def test_k8s_api_error_returns_500(self, client, mock_apps_api):
        mock_apps_api.create_namespaced_deployment.side_effect = ApiException(
            status=409, reason="AlreadyExists",
        )
        resp = client.post("/api/deploy", json=MINIMAL_CONFIG)
        assert resp.status_code == 500

    def test_empty_body_returns_422(self, client):
        resp = client.post("/api/deploy", json={})
        assert resp.status_code == 422


# ===================================================================
# GET /api/deploy/{name}/status
# ===================================================================

class TestDeploymentStatus:
    def _mock_ready_deployment(self, mock_apps_api, mock_core_api):
        dep = MagicMock()
        dep.status.ready_replicas = 1
        dep.spec.replicas = 1
        dep.status.conditions = None
        mock_apps_api.read_namespaced_deployment.return_value = dep

        svc = MagicMock()
        port_obj = MagicMock()
        port_obj.port = 10001
        svc.spec.ports = [port_obj]
        mock_core_api.read_namespaced_service.return_value = svc

    def test_ready(self, client, mock_apps_api, mock_core_api):
        self._mock_ready_deployment(mock_apps_api, mock_core_api)
        resp = client.get("/api/deploy/qwen-72b/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ready"
        assert data["ready_replicas"] == 1

    def test_custom_namespace(self, client, mock_apps_api, mock_core_api):
        self._mock_ready_deployment(mock_apps_api, mock_core_api)
        resp = client.get("/api/deploy/qwen-72b/status?namespace=production")
        assert resp.status_code == 200
        mock_apps_api.read_namespaced_deployment.assert_called_with(
            name="qwen-72b", namespace="production",
        )

    def test_not_found(self, client, mock_apps_api):
        mock_apps_api.read_namespaced_deployment.side_effect = ApiException(status=404)
        resp = client.get("/api/deploy/nonexistent/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "not_found"


# ===================================================================
# DELETE /api/deploy/{name}
# ===================================================================

class TestDeleteDeployment:
    def test_success(self, client, mock_apps_api, mock_core_api):
        resp = client.delete("/api/deploy/qwen-72b?namespace=default")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "deleted"
        assert data["name"] == "qwen-72b"

    def test_already_deleted_ok(self, client, mock_apps_api, mock_core_api):
        mock_apps_api.delete_namespaced_deployment.side_effect = ApiException(status=404)
        mock_core_api.delete_namespaced_service.side_effect = ApiException(status=404)
        resp = client.delete("/api/deploy/qwen-72b")
        assert resp.status_code == 200


# ===================================================================
# POST /api/deploy/{name}/restart
# ===================================================================

class TestRestartDeployment:
    def test_success(self, client, mock_apps_api):
        resp = client.post("/api/deploy/qwen-72b/restart?namespace=default")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "restarting"
        mock_apps_api.patch_namespaced_deployment.assert_called_once()

    def test_k8s_error_returns_500(self, client, mock_apps_api):
        mock_apps_api.patch_namespaced_deployment.side_effect = ApiException(status=500)
        resp = client.post("/api/deploy/qwen-72b/restart")
        assert resp.status_code == 500


# ===================================================================
# GET /api/deploy/{name}/logs
# ===================================================================

class TestDeploymentLogs:
    def test_success(self, client, mock_core_api):
        pod = MagicMock()
        pod.metadata.name = "qwen-72b-pod-1"
        mock_core_api.list_namespaced_pod.return_value.items = [pod]
        mock_core_api.read_namespaced_pod_log.return_value = "INFO: model loaded"

        resp = client.get("/api/deploy/qwen-72b/logs?namespace=default&tail=50")
        assert resp.status_code == 200
        data = resp.json()
        assert "model loaded" in data["logs"]

    def test_no_pods(self, client, mock_core_api):
        mock_core_api.list_namespaced_pod.return_value.items = []
        resp = client.get("/api/deploy/qwen-72b/logs")
        assert resp.status_code == 200
        assert resp.json()["logs"] == "(no pods found)"

    def test_custom_tail(self, client, mock_core_api):
        pod = MagicMock()
        pod.metadata.name = "pod-1"
        mock_core_api.list_namespaced_pod.return_value.items = [pod]
        mock_core_api.read_namespaced_pod_log.return_value = "log"

        resp = client.get("/api/deploy/qwen-72b/logs?tail=500")
        mock_core_api.read_namespaced_pod_log.assert_called_once_with(
            name="pod-1", namespace="default", tail_lines=500,
        )

    def test_tail_below_min_returns_422(self, client):
        resp = client.get("/api/deploy/qwen-72b/logs?tail=0")
        assert resp.status_code == 422

    def test_tail_above_max_returns_422(self, client):
        resp = client.get("/api/deploy/qwen-72b/logs?tail=6000")
        assert resp.status_code == 422


# ===================================================================
# GET /health
# ===================================================================

class TestHealth:
    def test_health_ok(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json() == {"status": "ok"}
