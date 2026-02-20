"""Proxy service config manager — manages state, simulates start/stop.

Uses ``llm_client.test_model_connection`` to perform real HTTP connectivity
probes against backend services.
"""

from __future__ import annotations

import logging
import time
from threading import Lock

from app.llm_client import test_model_connection
from app.schemas import ProxyConfig, ProxyStatus

logger = logging.getLogger(__name__)


class ProxyManager:
    """Singleton that holds proxy config and running state."""

    def __init__(self) -> None:
        self._config = ProxyConfig()
        self._running = False
        self._started_at: float = 0.0
        self._lock = Lock()

    @property
    def config(self) -> ProxyConfig:
        return self._config

    def update_config(self, cfg: ProxyConfig) -> ProxyConfig:
        with self._lock:
            self._config = cfg
        return self._config

    def start(self) -> ProxyStatus:
        with self._lock:
            self._running = True
            self._started_at = time.monotonic()
        return self.status()

    def stop(self) -> ProxyStatus:
        with self._lock:
            self._running = False
            self._started_at = 0.0
        return self.status()

    def status(self) -> ProxyStatus:
        uptime = 0.0
        if self._running and self._started_at > 0:
            uptime = time.monotonic() - self._started_at
        return ProxyStatus(
            running=self._running,
            config=self._config,
            uptime_seconds=round(uptime, 1),
        )

    def test_connection(self) -> dict:
        """Test connectivity to the first configured backend address.

        Makes a real HTTP GET to ``<backend>/models`` when a backend
        address is configured.  Returns ``{success, models, error}``.
        """
        addrs = self._config.backend_addresses
        if not addrs or not addrs[0].strip():
            return {"success": False, "models": [], "error": "No backend address configured"}

        return test_model_connection(
            base_url=addrs[0].strip(),
            api_key=self._config.api_key,
        )


_manager: ProxyManager | None = None


def get_proxy_manager() -> ProxyManager:
    global _manager
    if _manager is None:
        _manager = ProxyManager()
    return _manager
