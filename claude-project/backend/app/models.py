"""Pydantic models for K8s model-service deployment."""

from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------

class DeployConfig(BaseModel):
    """Minimum parameter set needed to deploy a model service on K8s.

    Design principle: only ask for what the field-engineer *must* provide.
    Everything else has a sensible default or is baked into the image.
    """

    # ---- Required (4 fields) ----
    namespace: str = Field(
        ..., min_length=1, max_length=63,
        description="K8s namespace (must already exist)",
    )
    image: str = Field(
        ..., min_length=1,
        description="Full container image reference, e.g. registry.local/inference:v2.1",
    )
    model_name: str = Field(
        ..., min_length=1, max_length=64,
        description="Model identifier exposed via the inference API",
    )
    model_path: str = Field(
        ..., min_length=1,
        description="Path to model weights inside the container / volume mount",
    )

    # ---- Optional with defaults ----
    gpu_count: int = Field(default=1, ge=0, le=64)
    port: int = Field(default=10001, ge=1024, le=65535)
    replicas: int = Field(default=1, ge=1, le=16)

    # ---- Advanced (often left blank) ----
    image_pull_secret: Optional[str] = Field(
        default=None, description="K8s Secret name for private registries",
    )
    pvc_name: Optional[str] = Field(
        default=None,
        description="PersistentVolumeClaim to mount at /data/models",
    )
    gpu_resource_key: str = Field(
        default="nvidia.com/gpu",
        description="K8s extended-resource key: nvidia.com/gpu | huawei.com/Ascend910",
    )
    cpu_request: str = Field(default="4", description="CPU cores request")
    memory_request: str = Field(default="8Gi", description="Memory request")

    @field_validator("namespace")
    @classmethod
    def _validate_namespace(cls, v: str) -> str:
        if not re.match(r"^[a-z0-9]([-a-z0-9]*[a-z0-9])?$", v):
            raise ValueError(
                "namespace must be a valid DNS label "
                "(lowercase alphanumeric and hyphens)"
            )
        return v


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def sanitize_k8s_name(name: str) -> str:
    """Convert an arbitrary model name into a valid K8s resource name."""
    s = re.sub(r"[^a-zA-Z0-9-]", "-", name).strip("-").lower()
    return s[:63] if s else "model"


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------

class DeployResult(BaseModel):
    name: str
    namespace: str
    status: str
    service_address: str = ""


class DeployStatus(BaseModel):
    name: str
    namespace: str
    ready_replicas: int = 0
    replicas: int = 0
    status: str  # "deploying" | "ready" | "error" | "not_found"
    service_address: str = ""
    message: str = ""


class LogsResponse(BaseModel):
    logs: str
