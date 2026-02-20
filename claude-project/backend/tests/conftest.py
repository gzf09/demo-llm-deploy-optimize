"""Shared pytest fixtures for backend tests."""

from __future__ import annotations

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.database as database
from app.database import Base, get_db
from app.deployer import K8sDeployer
from app.main import app, get_deployer
from app.models import DeployConfig
from app.proxy import ProxyManager, get_proxy_manager
from app.capture import CaptureManager, get_capture_manager
from app.benchmark import BenchmarkRunner, get_benchmark_runner


# ---------------------------------------------------------------------------
# Reusable deploy configs
# ---------------------------------------------------------------------------

MINIMAL_CONFIG = {
    "namespace": "default",
    "image": "registry.local/vllm:v0.4",
    "model_name": "Qwen-72B",
    "model_path": "/data/models/qwen-72b",
}

FULL_CONFIG = {
    **MINIMAL_CONFIG,
    "gpu_count": 4,
    "port": 8080,
    "replicas": 2,
    "image_pull_secret": "my-registry-secret",
    "pvc_name": "model-weights-pvc",
    "gpu_resource_key": "nvidia.com/gpu",
    "cpu_request": "8",
    "memory_request": "32Gi",
}


@pytest.fixture()
def minimal_config() -> DeployConfig:
    return DeployConfig(**MINIMAL_CONFIG)


@pytest.fixture()
def full_config() -> DeployConfig:
    return DeployConfig(**FULL_CONFIG)


# ---------------------------------------------------------------------------
# Mock K8s API clients
# ---------------------------------------------------------------------------

@pytest.fixture()
def mock_apps_api() -> MagicMock:
    return MagicMock()


@pytest.fixture()
def mock_core_api() -> MagicMock:
    return MagicMock()


@pytest.fixture()
def deployer(mock_apps_api: MagicMock, mock_core_api: MagicMock) -> K8sDeployer:
    """K8sDeployer with fully mocked K8s API clients."""
    return K8sDeployer(apps_api=mock_apps_api, core_api=mock_core_api)


# ---------------------------------------------------------------------------
# In-memory SQLite for test isolation
# ---------------------------------------------------------------------------

TEST_ENGINE = create_engine(
    "sqlite:///:memory:",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestSession = sessionmaker(bind=TEST_ENGINE, autocommit=False, autoflush=False)


@pytest.fixture()
def db():
    """Create fresh tables, swap database.SessionLocal for background threads,
    yield a session, then tear down."""
    Base.metadata.create_all(bind=TEST_ENGINE)

    # Swap the module-level SessionLocal so background threads (capture/benchmark)
    # use the same in-memory DB.
    original_session_local = database.SessionLocal
    database.SessionLocal = TestSession

    session = TestSession()
    try:
        yield session
    finally:
        session.close()
        database.SessionLocal = original_session_local
        Base.metadata.drop_all(bind=TEST_ENGINE)


# ---------------------------------------------------------------------------
# FastAPI TestClient with mocked deployer AND test DB
# ---------------------------------------------------------------------------

@pytest.fixture()
def mock_deployer(mock_apps_api: MagicMock, mock_core_api: MagicMock) -> K8sDeployer:
    return K8sDeployer(apps_api=mock_apps_api, core_api=mock_core_api)


@pytest.fixture()
def client(mock_deployer: K8sDeployer, db) -> TestClient:
    """FastAPI TestClient that uses mock deployer, test DB, and fresh managers."""
    proxy_mgr = ProxyManager()
    capture_mgr = CaptureManager()
    bench_runner = BenchmarkRunner()

    app.dependency_overrides[get_deployer] = lambda: mock_deployer
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[get_proxy_manager] = lambda: proxy_mgr
    app.dependency_overrides[get_capture_manager] = lambda: capture_mgr
    app.dependency_overrides[get_benchmark_runner] = lambda: bench_runner

    yield TestClient(app)
    app.dependency_overrides.clear()
