"""Tests for Pydantic models and helper functions."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.models import DeployConfig, DeployResult, DeployStatus, LogsResponse, sanitize_k8s_name


# ---------------------------------------------------------------------------
# sanitize_k8s_name
# ---------------------------------------------------------------------------

class TestSanitizeK8sName:
    def test_simple_lowercase(self):
        assert sanitize_k8s_name("my-model") == "my-model"

    def test_uppercase_to_lower(self):
        assert sanitize_k8s_name("Qwen-72B") == "qwen-72b"

    def test_special_chars_replaced(self):
        assert sanitize_k8s_name("model_v2.1") == "model-v2-1"

    def test_leading_trailing_hyphens_stripped(self):
        assert sanitize_k8s_name("--my-model--") == "my-model"

    def test_long_name_truncated_to_63(self):
        long_name = "a" * 100
        result = sanitize_k8s_name(long_name)
        assert len(result) == 63

    def test_empty_string_returns_model(self):
        assert sanitize_k8s_name("") == "model"

    def test_all_special_chars_returns_model(self):
        assert sanitize_k8s_name("___") == "model"

    def test_chinese_chars_replaced(self):
        # Chinese chars → hyphens → stripped of leading/trailing hyphens
        result = sanitize_k8s_name("模型-abc")
        assert result == "abc"


# ---------------------------------------------------------------------------
# DeployConfig — required fields
# ---------------------------------------------------------------------------

class TestDeployConfigRequired:
    def test_minimal_config_valid(self, minimal_config):
        assert minimal_config.namespace == "default"
        assert minimal_config.image == "registry.local/vllm:v0.4"
        assert minimal_config.model_name == "Qwen-72B"
        assert minimal_config.model_path == "/data/models/qwen-72b"

    def test_missing_namespace_raises(self):
        with pytest.raises(ValidationError):
            DeployConfig(
                image="img:v1", model_name="m", model_path="/m",
            )

    def test_missing_image_raises(self):
        with pytest.raises(ValidationError):
            DeployConfig(
                namespace="default", model_name="m", model_path="/m",
            )

    def test_missing_model_name_raises(self):
        with pytest.raises(ValidationError):
            DeployConfig(
                namespace="default", image="img:v1", model_path="/m",
            )

    def test_missing_model_path_raises(self):
        with pytest.raises(ValidationError):
            DeployConfig(
                namespace="default", image="img:v1", model_name="m",
            )


# ---------------------------------------------------------------------------
# DeployConfig — defaults
# ---------------------------------------------------------------------------

class TestDeployConfigDefaults:
    def test_gpu_count_default(self, minimal_config):
        assert minimal_config.gpu_count == 1

    def test_port_default(self, minimal_config):
        assert minimal_config.port == 10001

    def test_replicas_default(self, minimal_config):
        assert minimal_config.replicas == 1

    def test_gpu_resource_key_default(self, minimal_config):
        assert minimal_config.gpu_resource_key == "nvidia.com/gpu"

    def test_cpu_request_default(self, minimal_config):
        assert minimal_config.cpu_request == "4"

    def test_memory_request_default(self, minimal_config):
        assert minimal_config.memory_request == "8Gi"

    def test_image_pull_secret_default_none(self, minimal_config):
        assert minimal_config.image_pull_secret is None

    def test_pvc_name_default_none(self, minimal_config):
        assert minimal_config.pvc_name is None


# ---------------------------------------------------------------------------
# DeployConfig — validation
# ---------------------------------------------------------------------------

class TestDeployConfigValidation:
    def test_namespace_uppercase_rejected(self):
        with pytest.raises(ValidationError, match="DNS label"):
            DeployConfig(
                namespace="Default",
                image="img:v1",
                model_name="m",
                model_path="/m",
            )

    def test_namespace_underscore_rejected(self):
        with pytest.raises(ValidationError, match="DNS label"):
            DeployConfig(
                namespace="my_ns",
                image="img:v1",
                model_name="m",
                model_path="/m",
            )

    def test_namespace_valid_hyphen(self):
        cfg = DeployConfig(
            namespace="my-ns",
            image="img:v1",
            model_name="m",
            model_path="/m",
        )
        assert cfg.namespace == "my-ns"

    def test_gpu_count_negative_rejected(self):
        with pytest.raises(ValidationError):
            DeployConfig(
                namespace="default",
                image="img:v1",
                model_name="m",
                model_path="/m",
                gpu_count=-1,
            )

    def test_gpu_count_over_64_rejected(self):
        with pytest.raises(ValidationError):
            DeployConfig(
                namespace="default",
                image="img:v1",
                model_name="m",
                model_path="/m",
                gpu_count=65,
            )

    def test_port_below_1024_rejected(self):
        with pytest.raises(ValidationError):
            DeployConfig(
                namespace="default",
                image="img:v1",
                model_name="m",
                model_path="/m",
                port=80,
            )

    def test_port_above_65535_rejected(self):
        with pytest.raises(ValidationError):
            DeployConfig(
                namespace="default",
                image="img:v1",
                model_name="m",
                model_path="/m",
                port=70000,
            )

    def test_replicas_zero_rejected(self):
        with pytest.raises(ValidationError):
            DeployConfig(
                namespace="default",
                image="img:v1",
                model_name="m",
                model_path="/m",
                replicas=0,
            )

    def test_replicas_over_16_rejected(self):
        with pytest.raises(ValidationError):
            DeployConfig(
                namespace="default",
                image="img:v1",
                model_name="m",
                model_path="/m",
                replicas=17,
            )

    def test_empty_namespace_rejected(self):
        with pytest.raises(ValidationError):
            DeployConfig(
                namespace="",
                image="img:v1",
                model_name="m",
                model_path="/m",
            )

    def test_namespace_too_long_rejected(self):
        with pytest.raises(ValidationError):
            DeployConfig(
                namespace="a" * 64,
                image="img:v1",
                model_name="m",
                model_path="/m",
            )


# ---------------------------------------------------------------------------
# DeployConfig — full config
# ---------------------------------------------------------------------------

class TestDeployConfigFull:
    def test_full_config_all_fields(self, full_config):
        assert full_config.gpu_count == 4
        assert full_config.port == 8080
        assert full_config.replicas == 2
        assert full_config.image_pull_secret == "my-registry-secret"
        assert full_config.pvc_name == "model-weights-pvc"
        assert full_config.gpu_resource_key == "nvidia.com/gpu"
        assert full_config.cpu_request == "8"
        assert full_config.memory_request == "32Gi"


# ---------------------------------------------------------------------------
# Output models
# ---------------------------------------------------------------------------

class TestOutputModels:
    def test_deploy_result(self):
        r = DeployResult(
            name="qwen-72b", namespace="default",
            status="deploying", service_address="qwen-72b-svc.default.svc:10001",
        )
        assert r.name == "qwen-72b"
        assert r.status == "deploying"

    def test_deploy_status_defaults(self):
        s = DeployStatus(name="m", namespace="ns", status="deploying")
        assert s.ready_replicas == 0
        assert s.replicas == 0
        assert s.service_address == ""
        assert s.message == ""

    def test_logs_response(self):
        lr = LogsResponse(logs="line1\nline2")
        assert "line1" in lr.logs
