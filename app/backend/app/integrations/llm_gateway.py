"""企业脱敏网关客户端：唯一对外出口 + 熔断 + 审计（宪法原则 I，research R-10）。"""
import time
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.audit import hash_payload, write_audit
from app.core.config import get_settings
from app.core.logging import get_logger

log = get_logger("llm_gateway")


class GatewayUnavailable(RuntimeError):
    """网关不可用（熔断开启或网络失败），调用方 MUST 降级。"""


class CircuitBreaker:
    def __init__(self, failure_threshold: int = 3, cooldown_seconds: float = 60.0):
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self.failures = 0
        self.opened_at: float | None = None

    @property
    def open(self) -> bool:
        if self.opened_at is None:
            return False
        if time.monotonic() - self.opened_at >= self.cooldown_seconds:
            self.reset()
            return False
        return True

    def record_failure(self) -> None:
        self.failures += 1
        if self.failures >= self.failure_threshold:
            self.opened_at = time.monotonic()
            log.warning("circuit OPEN after %d failures", self.failures)

    def reset(self) -> None:
        self.failures = 0
        self.opened_at = None


_breaker = CircuitBreaker()


def get_breaker() -> CircuitBreaker:
    return _breaker


class LLMGatewayClient:
    """所有 LLM 调用的集中出口。"""

    def __init__(self, timeout: float = 60.0):
        self.settings = get_settings()
        self.timeout = timeout

    async def call(
        self,
        session: AsyncSession,
        *,
        task: str,
        payload: dict,
        project_id: str | None = None,
        data_category: str = "llm_request",
    ) -> dict[str, Any]:
        if _breaker.open:
            raise GatewayUnavailable("circuit open")
        headers = {"Authorization": f"Bearer {self.settings.llm_gateway_token}"}
        try:
            async with httpx.AsyncClient(timeout=self.timeout) as client:
                resp = await client.post(
                    f"{self.settings.llm_gateway_url}/{task}",
                    json=payload,
                    headers=headers,
                )
                resp.raise_for_status()
                body = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            _breaker.record_failure()
            raise GatewayUnavailable(str(exc)) from exc
        _breaker.reset()
        receipt = str(resp.headers.get("X-Gateway-Receipt", body.get("receipt", "")))
        await write_audit(
            session,
            project_id=project_id,
            data_category=data_category,
            payload_hash=hash_payload(payload),
            receipt=receipt,
        )
        return body
