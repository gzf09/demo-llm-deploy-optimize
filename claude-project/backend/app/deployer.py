"""K8s deployment logic — generates manifests & talks to the API server."""

from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Optional

from kubernetes import client as k8s_client
from kubernetes import config as k8s_config
from kubernetes.client.rest import ApiException

from app.models import DeployConfig, DeployResult, DeployStatus, sanitize_k8s_name


class K8sDeployer:
    """Thin wrapper around the K8s Python client.

    All K8s API objects are injected so tests can pass in mocks.
    """

    def __init__(
        self,
        apps_api: Optional[k8s_client.AppsV1Api] = None,
        core_api: Optional[k8s_client.CoreV1Api] = None,
    ):
        if apps_api is None or core_api is None:
            try:
                k8s_config.load_incluster_config()
            except k8s_config.ConfigException:
                k8s_config.load_kube_config()
            self.apps_api = apps_api or k8s_client.AppsV1Api()
            self.core_api = core_api or k8s_client.CoreV1Api()
        else:
            self.apps_api = apps_api
            self.core_api = core_api

    # ------------------------------------------------------------------
    # Manifest builders (pure functions — easy to test)
    # ------------------------------------------------------------------

    @staticmethod
    def build_deployment_manifest(cfg: DeployConfig) -> dict:
        name = sanitize_k8s_name(cfg.model_name)
        labels = {"app": name, "managed-by": "aicp-deploy"}

        container: dict = {
            "name": "inference",
            "image": cfg.image,
            "ports": [{"containerPort": cfg.port}],
            "env": [
                {"name": "MODEL_PATH", "value": cfg.model_path},
                {"name": "MODEL_NAME", "value": cfg.model_name},
            ],
            "resources": {
                "requests": {
                    "cpu": cfg.cpu_request,
                    "memory": cfg.memory_request,
                },
                "limits": {},
            },
            "readinessProbe": {
                "httpGet": {"path": "/health", "port": cfg.port},
                "initialDelaySeconds": 10,
                "periodSeconds": 5,
            },
            "livenessProbe": {
                "httpGet": {"path": "/health", "port": cfg.port},
                "initialDelaySeconds": 30,
                "periodSeconds": 10,
            },
        }

        # GPU resources
        if cfg.gpu_count > 0:
            container["resources"]["limits"][cfg.gpu_resource_key] = cfg.gpu_count

        # Volume mounts
        volumes: list[dict] = []
        volume_mounts: list[dict] = []

        if cfg.pvc_name:
            volumes.append({
                "name": "model-storage",
                "persistentVolumeClaim": {"claimName": cfg.pvc_name},
            })
            volume_mounts.append({
                "name": "model-storage",
                "mountPath": "/data/models",
            })

        if volume_mounts:
            container["volumeMounts"] = volume_mounts

        pod_spec: dict = {"containers": [container]}
        if volumes:
            pod_spec["volumes"] = volumes
        if cfg.image_pull_secret:
            pod_spec["imagePullSecrets"] = [{"name": cfg.image_pull_secret}]

        manifest = {
            "apiVersion": "apps/v1",
            "kind": "Deployment",
            "metadata": {
                "name": name,
                "namespace": cfg.namespace,
                "labels": labels,
            },
            "spec": {
                "replicas": cfg.replicas,
                "selector": {"matchLabels": {"app": name}},
                "template": {
                    "metadata": {"labels": labels},
                    "spec": pod_spec,
                },
            },
        }
        return manifest

    @staticmethod
    def build_service_manifest(cfg: DeployConfig) -> dict:
        name = sanitize_k8s_name(cfg.model_name)
        return {
            "apiVersion": "v1",
            "kind": "Service",
            "metadata": {
                "name": f"{name}-svc",
                "namespace": cfg.namespace,
                "labels": {"app": name, "managed-by": "aicp-deploy"},
            },
            "spec": {
                "selector": {"app": name},
                "ports": [{"port": cfg.port, "targetPort": cfg.port}],
                "type": "ClusterIP",
            },
        }

    # ------------------------------------------------------------------
    # Cluster operations
    # ------------------------------------------------------------------

    def create_resources(self, cfg: DeployConfig) -> DeployResult:
        name = sanitize_k8s_name(cfg.model_name)

        dep = self.build_deployment_manifest(cfg)
        svc = self.build_service_manifest(cfg)

        self.apps_api.create_namespaced_deployment(
            namespace=cfg.namespace, body=dep,
        )
        self.core_api.create_namespaced_service(
            namespace=cfg.namespace, body=svc,
        )

        return DeployResult(
            name=name,
            namespace=cfg.namespace,
            status="deploying",
            service_address=f"{name}-svc.{cfg.namespace}.svc:{cfg.port}",
        )

    def get_status(self, namespace: str, name: str) -> DeployStatus:
        try:
            dep = self.apps_api.read_namespaced_deployment(
                name=name, namespace=namespace,
            )
        except ApiException as e:
            if e.status == 404:
                return DeployStatus(
                    name=name, namespace=namespace,
                    status="not_found", message="Deployment not found",
                )
            raise

        ready = dep.status.ready_replicas or 0
        desired = dep.spec.replicas or 0
        status_str = "ready" if ready >= desired > 0 else "deploying"

        # Check for error conditions
        if dep.status.conditions:
            for cond in dep.status.conditions:
                if (
                    cond.type == "Available"
                    and cond.status == "False"
                    and cond.reason == "MinimumReplicasUnavailable"
                ):
                    status_str = "deploying"
                if cond.type == "ReplicaFailure" and cond.status == "True":
                    status_str = "error"

        svc_name = f"{name}-svc"
        svc_address = ""
        try:
            svc = self.core_api.read_namespaced_service(
                name=svc_name, namespace=namespace,
            )
            ports = svc.spec.ports
            port = ports[0].port if ports else 0
            svc_address = f"{svc_name}.{namespace}.svc:{port}"
        except ApiException:
            pass

        return DeployStatus(
            name=name,
            namespace=namespace,
            ready_replicas=ready,
            replicas=desired,
            status=status_str,
            service_address=svc_address,
        )

    def delete_resources(self, namespace: str, name: str) -> None:
        try:
            self.apps_api.delete_namespaced_deployment(
                name=name, namespace=namespace,
            )
        except ApiException as e:
            if e.status != 404:
                raise

        try:
            self.core_api.delete_namespaced_service(
                name=f"{name}-svc", namespace=namespace,
            )
        except ApiException as e:
            if e.status != 404:
                raise

    def restart(self, namespace: str, name: str) -> None:
        """Trigger a rolling restart by patching an annotation."""
        patch = {
            "spec": {
                "template": {
                    "metadata": {
                        "annotations": {
                            "aicp-deploy/restartedAt": datetime.now(
                                timezone.utc
                            ).isoformat(),
                        }
                    }
                }
            }
        }
        self.apps_api.patch_namespaced_deployment(
            name=name, namespace=namespace, body=patch,
        )

    def get_logs(self, namespace: str, name: str, tail: int = 200) -> str:
        label_selector = f"app={name}"
        pods = self.core_api.list_namespaced_pod(
            namespace=namespace, label_selector=label_selector,
        )
        if not pods.items:
            return "(no pods found)"

        pod_name = pods.items[0].metadata.name
        try:
            return self.core_api.read_namespaced_pod_log(
                name=pod_name,
                namespace=namespace,
                tail_lines=tail,
            )
        except ApiException:
            return "(failed to read logs)"

    # ------------------------------------------------------------------
    # Blocking health-check (used by CLI / background tasks)
    # ------------------------------------------------------------------

    def wait_until_ready(
        self, namespace: str, name: str, timeout: int = 300, interval: int = 10,
    ) -> DeployStatus:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            st = self.get_status(namespace, name)
            if st.status == "ready":
                return st
            if st.status == "error":
                return st
            time.sleep(interval)

        return DeployStatus(
            name=name, namespace=namespace,
            status="error", message=f"Timed out after {timeout}s",
        )
