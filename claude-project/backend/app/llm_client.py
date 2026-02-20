"""HTTP client for OpenAI-compatible chat completion APIs.

Supports both local and online model services.  Measures TTFT, TPS,
TPOT, and E2E latency from a streaming /chat/completions response.
"""

from __future__ import annotations

import json
import logging
import time
from typing import Dict, List, Optional

import httpx

logger = logging.getLogger(__name__)

# ------------------------------------------------------------------
# Default prompts used when no dataset is specified
# ------------------------------------------------------------------

DEFAULT_PROMPTS: List[List[Dict[str, str]]] = [
    [{"role": "user", "content": "你好"}],
    [{"role": "user", "content": "什么是KV Cache？请用一句话解释。"}],
    [{"role": "user", "content": "Write a Python function to check if a number is prime."}],
    [{"role": "user", "content": "请将以下句子翻译成英文：大语言模型推理性能优化是AI基础设施的核心挑战。"}],
    [{"role": "user", "content": "Transformer中Multi-Head Attention的作用是什么？简要回答。"}],
    [{"role": "user", "content": "列出3个大语言模型推理加速的常用方法。"}],
    [{"role": "user", "content": "Explain prefix caching in LLM inference in 2 sentences."}],
    [{"role": "user", "content": "比较vLLM和TensorRT-LLM的主要区别。"}],
    [{"role": "user", "content": "在K8s中部署GPU推理服务需要注意哪些配置？列出3点。"}],
    [
        {"role": "user", "content": "你好"},
        {"role": "assistant", "content": "你好！有什么可以帮你的吗？"},
        {"role": "user", "content": "帮我写一句关于AI性能优化的标语。"},
    ],
]


# ------------------------------------------------------------------
# Streaming chat completion call
# ------------------------------------------------------------------

def call_chat_completion(
    base_url: str,
    api_key: str,
    model: str,
    messages: List[Dict[str, str]],
    max_tokens: int = 256,
    timeout: float = 120.0,
) -> dict:
    """Send a streaming chat completion request and measure performance.

    Returns::

        {
            "prompt_tokens": int,
            "completion_tokens": int,
            "cached_tokens": int,
            "ttft": float,   # ms
            "tps": float,    # tokens/s
            "tpot": float,   # ms
            "e2e_latency": float,  # ms
        }
    """
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers: dict[str, str] = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    body = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "stream": True,
        "stream_options": {"include_usage": True},
    }

    t_start = time.monotonic()
    t_first_token: Optional[float] = None
    completion_tokens = 0
    prompt_tokens = 0
    cached_tokens = 0
    content_chunks = 0

    with httpx.Client(timeout=httpx.Timeout(timeout, connect=5.0)) as client:
        with client.stream("POST", url, json=body, headers=headers) as resp:
            resp.raise_for_status()
            for line in resp.iter_lines():
                if not line.startswith("data:"):
                    continue
                data = line[len("data:"):].strip()
                if data == "[DONE]":
                    break
                if not data:
                    continue

                try:
                    chunk = json.loads(data)
                except json.JSONDecodeError:
                    continue

                # Content delta → count as a token chunk
                choices = chunk.get("choices", [])
                if choices:
                    delta = choices[0].get("delta", {})
                    if delta.get("content"):
                        content_chunks += 1
                        if t_first_token is None:
                            t_first_token = time.monotonic()

                # Usage block (returned when stream_options.include_usage=True)
                usage = chunk.get("usage")
                if usage:
                    prompt_tokens = usage.get("prompt_tokens", prompt_tokens)
                    if usage.get("completion_tokens"):
                        completion_tokens = usage["completion_tokens"]
                    # Some providers return cached token info
                    details = usage.get("prompt_tokens_details") or {}
                    cached_tokens = details.get("cached_tokens", 0)

    t_end = time.monotonic()

    # Fallback: if usage wasn't reported, estimate from chunk count
    if completion_tokens == 0:
        completion_tokens = content_chunks

    ttft_ms = (t_first_token - t_start) * 1000 if t_first_token else 0
    e2e_ms = (t_end - t_start) * 1000
    decode_time_s = (t_end - t_first_token) if t_first_token else 0
    tps = completion_tokens / decode_time_s if decode_time_s > 0 else 0
    tpot = 1000 / tps if tps > 0 else 0

    return {
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "cached_tokens": cached_tokens,
        "ttft": round(ttft_ms, 2),
        "tps": round(tps, 2),
        "tpot": round(tpot, 2),
        "e2e_latency": round(e2e_ms, 2),
    }


# ------------------------------------------------------------------
# Connection test
# ------------------------------------------------------------------

def test_model_connection(base_url: str, api_key: str = "") -> dict:
    """Probe the /models endpoint to verify connectivity.

    Returns ``{"success": bool, "models": list[str], "error": str}``.
    """
    url = f"{base_url.rstrip('/')}/models"
    headers: dict[str, str] = {}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"

    try:
        with httpx.Client(timeout=10.0) as client:
            resp = client.get(url, headers=headers)
            resp.raise_for_status()
            data = resp.json()
            models = [m.get("id", "") for m in data.get("data", [])]
            return {"success": True, "models": models, "error": ""}
    except Exception as e:
        return {"success": False, "models": [], "error": str(e)}
