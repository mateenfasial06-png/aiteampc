"""Short-lived, single-use approvals bound to an exact tool request."""
from __future__ import annotations
from dataclasses import dataclass
from hashlib import sha256
import hmac
import json
import secrets
import threading
import time

from core.contracts import ToolRequest


@dataclass(frozen=True, slots=True)
class _Ticket:
    request_fingerprint: str
    expires_at: float


class ApprovalGate:
    def __init__(self, ttl_seconds: int = 120) -> None:
        if not 15 <= ttl_seconds <= 600:
            raise ValueError("Approval ticket lifetime must be 15-600 seconds.")
        self.ttl_seconds = ttl_seconds
        self._tickets: dict[str, _Ticket] = {}
        self._lock = threading.RLock()

    @staticmethod
    def _fingerprint(request: ToolRequest) -> str:
        payload = {
            "tool_name": request.tool_name,
            "action": request.action,
            "arguments": request.arguments,
            "agent_id": request.agent_id,
            "task_id": request.task_id,
        }
        encoded = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
        return sha256(encoded.encode("utf-8")).hexdigest()

    def issue_after_user_confirmation(self, request: ToolRequest) -> str:
        """Call only from an authenticated UI route after a deliberate user approval."""
        token = secrets.token_urlsafe(32)
        token_hash = sha256(token.encode("utf-8")).hexdigest()
        with self._lock:
            self._purge_expired()
            self._tickets[token_hash] = _Ticket(self._fingerprint(request), time.monotonic() + self.ttl_seconds)
        return token

    def consume(self, token: str | None, request: ToolRequest) -> bool:
        if not token:
            return False
        token_hash = sha256(token.encode("utf-8")).hexdigest()
        with self._lock:
            ticket = self._tickets.pop(token_hash, None)
        if ticket is None or ticket.expires_at < time.monotonic():
            return False
        supplied = self._fingerprint(request)
        return hmac.compare_digest(ticket.request_fingerprint, supplied)

    def _purge_expired(self) -> None:
        now = time.monotonic()
        self._tickets = {key: value for key, value in self._tickets.items() if value.expires_at >= now}
