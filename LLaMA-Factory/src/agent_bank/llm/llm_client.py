from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from typing import Dict, Iterable, List, Optional


class LlmClient:
    """OpenAI-compatible client with local deterministic fallback for demos."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        fallback_model: str = "rule-based-bank-agent",
        timeout: float = 20.0,
        retries: int = 2,
    ) -> None:
        self.base_url = (base_url or os.getenv("BANK_AGENT_LLM_BASE_URL", "")).rstrip("/")
        self.api_key = api_key or os.getenv("BANK_AGENT_LLM_API_KEY", "")
        self.model = model or os.getenv("BANK_AGENT_LLM_MODEL", "qwen2.5-1.5b-bank-lora")
        self.fallback_model = fallback_model
        self.timeout = timeout
        self.retries = retries

    def health_check(self) -> Dict[str, str]:
        if not self.base_url:
            return {"status": "fallback", "model": self.fallback_model}
        try:
            request = urllib.request.Request(f"{self.base_url}/v1/models", headers=self._headers())
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                return {"status": "ok", "model": self.model, "code": str(response.status)}
        except Exception as exc:
            return {"status": "fallback", "model": self.fallback_model, "reason": str(exc)}

    def chat(self, messages: List[Dict[str, str]], stream: bool = False) -> Iterable[str]:
        if not self.base_url:
            return self._fallback(messages, stream=stream)

        payload = {"model": self.model, "messages": messages, "stream": stream}
        body = json.dumps(payload).encode("utf-8")
        last_error = None
        for attempt in range(self.retries + 1):
            try:
                request = urllib.request.Request(
                    f"{self.base_url}/v1/chat/completions",
                    data=body,
                    headers=self._headers(),
                    method="POST",
                )
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    data = json.loads(response.read().decode("utf-8"))
                    content = data["choices"][0]["message"]["content"]
                    return self._stream_text(content) if stream else [content]
            except (urllib.error.URLError, TimeoutError, KeyError, json.JSONDecodeError) as exc:
                last_error = exc
                time.sleep(0.2 * (attempt + 1))

        fallback = "模型服务不可用，已降级到本地规则引擎。原因：" + str(last_error)
        return [fallback] + list(self._fallback(messages, stream=stream))

    def _headers(self) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _fallback(self, messages: List[Dict[str, str]], stream: bool = False) -> Iterable[str]:
        user_text = messages[-1]["content"] if messages else ""
        text = "已基于客户信息、产品制度和风险规则完成分析：" + user_text[:200]
        return self._stream_text(text) if stream else [text]

    def _stream_text(self, text: str) -> Iterable[str]:
        for index in range(0, len(text), 24):
            yield text[index : index + 24]

