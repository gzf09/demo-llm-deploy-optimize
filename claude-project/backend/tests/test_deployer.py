"""Tests for K8sDeployer — manifest generation & cluster operations."""

from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest
from kubernetes.client.rest import ApiException

from app.deployer import K8sDeployer
from app.models import DeployConfig, DeployStatus


# ===================================================================
# Manifest generation (pure functions — no mocks needed)
# ===================================================================

class TestBuildDeploymentManifest:
    def test_basic_structure(self, minimal_config):
        m = K8sDeployer.build_deployment_manifest(minimal_config)
        assert m["apiVersion"] == "apps/v1"
        assert m["kind"] == "Deployment"
        assert m["metadata"]["namespace"] == "default"
        assert m["spec"]["replicas"] == 1

    def test_name_sanitized(self, minimal_config):
        m = K8sDeployer.build_deployment_manifest(minimal_config)
        assert m["metadata"]["name"] == "qwen-72b"

    def test_labels(self, minimal_config):
        m = K8sDeployer.build_deployment_manifest(minimal_config)
        labels = m["metadata"]["labels"]
        assert labels["app"] == "qwen-72b"
        assert labels["managed-by"] == "aicp-deploy"

    def test_selector_matches_template_labels(self, minimal_config):
        m = K8sDeployer.build_deployment_manifest(minimal_config)
        sel = m["spec"]["selector"]["matchLabels"]
        tmpl = m["spec"]["template"]["metadata"]["labels"]
        assert sel["app"] == tmpl["app"]

    def test_container_image(self, minimal_config):
        m = K8sDeployer.build_deployment_manifest(minimal_config)
        c = m["spec"]["template"]["spec"]["containers"][0]
        assert c["image"] == "registry.local/vllm:v0.4"

    def test_container_env_vars(self, minimal_config):
        m = K8sDeployer.build_deployment_manifest(minimal_config)
        c = m["spec"]["template"]["spec"]["containers"][0]
        env = {e["name"]: e["value"] for e in c["env"]}
        assert env["MODEL_PATH"] == "/data/models/qwen-72b"
        assert env["MODEL_NAME"] == "Qwen-72B"

    def test_container_port(self, minimal_config):
        m = K8sDeployer.build_deployment_manifest(minimal_config)
        c = m["spec"]["template"]["spec"]["containers"][0]
        assert c["ports"][0]["containerPort"] == 10001

    def test_readiness_probe(self, minimal_config):
        m = K8sDeployer.build_deployment_manifest(minimal_config)
        c = m["spec"]["template"]["spec"]["containers"][0]
        probe = c["readinessProbe"]
        assert probe["httpGet"]["path"] == "/health"
        assert probe["httpGet"]["port"] == 10001

    def test_liveness_probe(self, minimal_config):
        m = K8sDeployer.build_deployment_manifest(minimal_config)
        c = m["spec"]["template"]["spec"]["containers"][0]
        probe = c["livenessProbe"]
        assert probe["httpGet"]["path"] == "/health"
        assert probe["initialDelaySeconds"] == 30

    def test_resource_requests(self, minimal_config):
        m = K8sDeployer.build_deployment_manifest(minimal_config)
        c = m["spec"]["template"]["spec"]["containers"][0]
        req = c["resources"]["requests"]
        assert req["cpu"] == "4"
        assert req["memory"] == "8Gi"

    def test_gpu_resources_added(self, minimal_config):
        m = K8sDeployer.build_deployment_manifest(minimal_config)
        c = m["spec"]["template"]["spec"]["containers"][0]
        limits = c["resources"]["limits"]
        assert limits["nvidia.com/gpu"] == 1

    def test_gpu_zero_no_limit(self):
        cfg = DeployConfig(
            namespace="default",
            image="img:v1",
            model_name="cpu-model",
            model_path="/m",
            gpu_count=0,
        )
        m = K8sDeployer.build_deployment_manifest(cfg)
        c = m["spec"]["template"]["spec"]["containers"][0]
        assert "nvidia.com/gpu" not in c["resources"]["limits"]

    def test_custom_gpu_resource_key(self, full_config):
        full_config.gpu_resource_key = "huawei.com/Ascend910"
        m = K8sDeployer.build_deployment_manifest(full_config)
        c = m["spec"]["template"]["spec"]["containers"][0]
        assert c["resources"]["limits"]["huawei.com/Ascend910"] == 4

    def test_no_pvc_no_volumes(self, minimal_config):
        m = K8sDeployer.build_deployment_manifest(minimal_config)
        pod_spec = m["spec"]["template"]["spec"]
        assert "volumes" not in pod_spec
        c = pod_spec["containers"][0]
        assert "volumeMounts" not in c

    def test_pvc_creates_volume_and_mount(self, full_config):
        m = K8sDeployer.build_deployment_manifest(full_config)
        pod_spec = m["spec"]["template"]["spec"]
        assert len(pod_spec["volumes"]) == 1
        vol = pod_spec["volumes"][0]
        assert vol["name"] == "model-storage"
        assert vol["persistentVolumeClaim"]["claimName"] == "model-weights-pvc"

        c = pod_spec["containers"][0]
        assert len(c["volumeMounts"]) == 1
        assert c["volumeMounts"][0]["mountPath"] == "/data/models"

    def test_image_pull_secret(self, full_config):
        m = K8sDeployer.build_deployment_manifest(full_config)
        pod_spec = m["spec"]["template"]["spec"]
        assert pod_spec["imagePullSecrets"] == [{"name": "my-registry-secret"}]

    def test_no_image_pull_secret(self, minimal_config):
        m = K8sDeployer.build_deployment_manifest(minimal_config)
        pod_spec = m["spec"]["template"]["spec"]
        assert "imagePullSecrets" not in pod_spec

    def test_custom_replicas(self, full_config):
        m = K8sDeployer.build_deployment_manifest(full_config)
        assert m["spec"]["replicas"] == 2

    def test_custom_port(self, full_config):
        m = K8sDeployer.build_deployment_manifest(full_config)
        c = m["spec"]["template"]["spec"]["containers"][0]
        assert c["ports"][0]["containerPort"] == 8080
        assert c["readinessProbe"]["httpGet"]["port"] == 8080


class TestBuildServiceManifest:
    def test_basic_structure(self, minimal_config):
        m = K8sDeployer.build_service_manifest(minimal_config)
        assert m["apiVersion"] == "v1"
        assert m["kind"] == "Service"

    def test_name_has_svc_suffix(self, minimal_config):
        m = K8sDeployer.build_service_manifest(minimal_config)
        assert m["metadata"]["name"] == "qwen-72b-svc"

    def test_namespace(self, minimal_config):
        m = K8sDeployer.build_service_manifest(minimal_config)
        assert m["metadata"]["namespace"] == "default"

    def test_selector(self, minimal_config):
        m = K8sDeployer.build_service_manifest(minimal_config)
        assert m["spec"]["selector"]["app"] == "qwen-72b"

    def test_port_mapping(self, minimal_config):
        m = K8sDeployer.build_service_manifest(minimal_config)
        ports = m["spec"]["ports"]
        assert len(ports) == 1
        assert ports[0]["port"] == 10001
        assert ports[0]["targetPort"] == 10001

    def test_cluster_ip_type(self, minimal_config):
        m = K8sDeployer.build_service_manifest(minimal_config)
        assert m["spec"]["type"] == "ClusterIP"

    def test_labels(self, minimal_config):
        m = K8sDeployer.build_service_manifest(minimal_config)
        labels = m["metadata"]["labels"]
        assert labels["managed-by"] == "aicp-deploy"


# ===================================================================
# Cluster operations (mocked K8s API)
# ===================================================================

class TestCreateResources:
    def test_calls_k8s_apis(self, deployer, mock_apps_api, mock_core_api, minimal_config):
        result = deployer.create_resources(minimal_config)
        mock_apps_api.create_namespaced_deployment.assert_called_once()
        mock_core_api.create_namespaced_service.assert_called_once()

    def test_returns_deploy_result(self, deployer, minimal_config):
        result = deployer.create_resources(minimal_config)
        assert result.name == "qwen-72b"
        assert result.namespace == "default"
        assert result.status == "deploying"
        assert "qwen-72b-svc.default.svc:10001" == result.service_address

    def test_passes_correct_namespace(self, deployer, mock_apps_api, mock_core_api, minimal_config):
        deployer.create_resources(minimal_config)
        call_args = mock_apps_api.create_namespaced_deployment.call_args
        assert call_args.kwargs["namespace"] == "default"


class TestGetStatus:
    def _mock_deployment(self, ready=1, desired=1, conditions=None):
        dep = MagicMock()
        dep.status.ready_replicas = ready
        dep.spec.replicas = desired
        dep.status.conditions = conditions
        return dep

    def _mock_service(self, port=10001):
        svc = MagicMock()
        port_obj = MagicMock()
        port_obj.port = port
        svc.spec.ports = [port_obj]
        return svc

    def test_ready_status(self, deployer, mock_apps_api, mock_core_api):
        mock_apps_api.read_namespaced_deployment.return_value = self._mock_deployment(1, 1)
        mock_core_api.read_namespaced_service.return_value = self._mock_service()

        st = deployer.get_status("default", "qwen-72b")
        assert st.status == "ready"
        assert st.ready_replicas == 1
        assert st.replicas == 1

    def test_deploying_status(self, deployer, mock_apps_api, mock_core_api):
        mock_apps_api.read_namespaced_deployment.return_value = self._mock_deployment(0, 2)
        mock_core_api.read_namespaced_service.return_value = self._mock_service()

        st = deployer.get_status("default", "qwen-72b")
        assert st.status == "deploying"
        assert st.ready_replicas == 0
        assert st.replicas == 2

    def test_not_found_status(self, deployer, mock_apps_api):
        mock_apps_api.read_namespaced_deployment.side_effect = ApiException(status=404)

        st = deployer.get_status("default", "qwen-72b")
        assert st.status == "not_found"
        assert st.message == "Deployment not found"

    def test_error_condition(self, deployer, mock_apps_api, mock_core_api):
        cond = MagicMock()
        cond.type = "ReplicaFailure"
        cond.status = "True"
        mock_apps_api.read_namespaced_deployment.return_value = self._mock_deployment(
            0, 1, conditions=[cond],
        )
        mock_core_api.read_namespaced_service.return_value = self._mock_service()

        st = deployer.get_status("default", "qwen-72b")
        assert st.status == "error"

    def test_service_address_populated(self, deployer, mock_apps_api, mock_core_api):
        mock_apps_api.read_namespaced_deployment.return_value = self._mock_deployment(1, 1)
        mock_core_api.read_namespaced_service.return_value = self._mock_service(8080)

        st = deployer.get_status("default", "qwen-72b")
        assert st.service_address == "qwen-72b-svc.default.svc:8080"

    def test_service_not_found_no_address(self, deployer, mock_apps_api, mock_core_api):
        mock_apps_api.read_namespaced_deployment.return_value = self._mock_deployment(1, 1)
        mock_core_api.read_namespaced_service.side_effect = ApiException(status=404)

        st = deployer.get_status("default", "qwen-72b")
        assert st.service_address == ""

    def test_api_exception_non_404_reraises(self, deployer, mock_apps_api):
        mock_apps_api.read_namespaced_deployment.side_effect = ApiException(status=500)
        with pytest.raises(ApiException):
            deployer.get_status("default", "qwen-72b")


class TestDeleteResources:
    def test_deletes_deployment_and_service(self, deployer, mock_apps_api, mock_core_api):
        deployer.delete_resources("default", "qwen-72b")
        mock_apps_api.delete_namespaced_deployment.assert_called_once_with(
            name="qwen-72b", namespace="default",
        )
        mock_core_api.delete_namespaced_service.assert_called_once_with(
            name="qwen-72b-svc", namespace="default",
        )

    def test_deployment_404_ignored(self, deployer, mock_apps_api, mock_core_api):
        mock_apps_api.delete_namespaced_deployment.side_effect = ApiException(status=404)
        deployer.delete_resources("default", "qwen-72b")  # should not raise
        mock_core_api.delete_namespaced_service.assert_called_once()

    def test_service_404_ignored(self, deployer, mock_apps_api, mock_core_api):
        mock_core_api.delete_namespaced_service.side_effect = ApiException(status=404)
        deployer.delete_resources("default", "qwen-72b")  # should not raise

    def test_deployment_500_reraises(self, deployer, mock_apps_api):
        mock_apps_api.delete_namespaced_deployment.side_effect = ApiException(status=500)
        with pytest.raises(ApiException):
            deployer.delete_resources("default", "qwen-72b")

    def test_service_500_reraises(self, deployer, mock_apps_api, mock_core_api):
        mock_core_api.delete_namespaced_service.side_effect = ApiException(status=500)
        with pytest.raises(ApiException):
            deployer.delete_resources("default", "qwen-72b")


class TestRestart:
    def test_patches_deployment(self, deployer, mock_apps_api):
        deployer.restart("default", "qwen-72b")
        mock_apps_api.patch_namespaced_deployment.assert_called_once()
        call_args = mock_apps_api.patch_namespaced_deployment.call_args
        assert call_args.kwargs["name"] == "qwen-72b"
        assert call_args.kwargs["namespace"] == "default"

    def test_patch_contains_restart_annotation(self, deployer, mock_apps_api):
        deployer.restart("default", "qwen-72b")
        body = mock_apps_api.patch_namespaced_deployment.call_args.kwargs["body"]
        annotations = body["spec"]["template"]["metadata"]["annotations"]
        assert "aicp-deploy/restartedAt" in annotations


class TestGetLogs:
    def test_returns_pod_logs(self, deployer, mock_core_api):
        pod = MagicMock()
        pod.metadata.name = "qwen-72b-abc123"
        mock_core_api.list_namespaced_pod.return_value.items = [pod]
        mock_core_api.read_namespaced_pod_log.return_value = "log line 1\nlog line 2"

        logs = deployer.get_logs("default", "qwen-72b", tail=100)
        assert "log line 1" in logs

    def test_no_pods_found(self, deployer, mock_core_api):
        mock_core_api.list_namespaced_pod.return_value.items = []
        logs = deployer.get_logs("default", "qwen-72b")
        assert logs == "(no pods found)"

    def test_log_read_failure(self, deployer, mock_core_api):
        pod = MagicMock()
        pod.metadata.name = "pod-1"
        mock_core_api.list_namespaced_pod.return_value.items = [pod]
        mock_core_api.read_namespaced_pod_log.side_effect = ApiException(status=500)

        logs = deployer.get_logs("default", "qwen-72b")
        assert logs == "(failed to read logs)"

    def test_label_selector(self, deployer, mock_core_api):
        mock_core_api.list_namespaced_pod.return_value.items = []
        deployer.get_logs("default", "my-model")
        call_args = mock_core_api.list_namespaced_pod.call_args
        assert call_args.kwargs["label_selector"] == "app=my-model"


class TestWaitUntilReady:
    @staticmethod
    def _mock_svc():
        svc = MagicMock()
        svc.spec.ports = [MagicMock(port=10001)]
        return svc

    def test_returns_ready_immediately(self, deployer, mock_apps_api, mock_core_api):
        dep = MagicMock()
        dep.status.ready_replicas = 1
        dep.spec.replicas = 1
        dep.status.conditions = None
        mock_apps_api.read_namespaced_deployment.return_value = dep
        mock_core_api.read_namespaced_service.return_value = self._mock_svc()

        st = deployer.wait_until_ready("default", "qwen-72b", timeout=5, interval=1)
        assert st.status == "ready"

    def test_returns_error_status(self, deployer, mock_apps_api, mock_core_api):
        cond = MagicMock()
        cond.type = "ReplicaFailure"
        cond.status = "True"
        dep = MagicMock()
        dep.status.ready_replicas = 0
        dep.spec.replicas = 1
        dep.status.conditions = [cond]
        mock_apps_api.read_namespaced_deployment.return_value = dep
        mock_core_api.read_namespaced_service.return_value = self._mock_svc()

        st = deployer.wait_until_ready("default", "qwen-72b", timeout=5, interval=1)
        assert st.status == "error"

    def test_timeout_returns_error(self, deployer, mock_apps_api, mock_core_api):
        dep = MagicMock()
        dep.status.ready_replicas = 0
        dep.spec.replicas = 1
        dep.status.conditions = None
        mock_apps_api.read_namespaced_deployment.return_value = dep
        mock_core_api.read_namespaced_service.return_value = self._mock_svc()

        st = deployer.wait_until_ready("default", "qwen-72b", timeout=2, interval=1)
        assert st.status == "error"
        assert "Timed out" in st.message
