"""Rate limiting middleware."""

import time
from collections import defaultdict
from typing import Callable, Dict, Tuple

import structlog
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

logger = structlog.get_logger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Simple in-memory rate limiting middleware."""

    def __init__(
        self,
        app,
        requests_limit: int = 100,
        period_seconds: int = 60,
    ):
        super().__init__(app)
        self.requests_limit = requests_limit
        self.period_seconds = period_seconds
        self.requests: Dict[str, list[float]] = defaultdict(list)

    def _get_client_id(self, request: Request) -> str:
        """Get client identifier for rate limiting."""
        # Use IP address as client identifier
        # In production, also consider API keys, user IDs, etc.
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        
        return request.client.host if request.client else "unknown"

    def _is_rate_limited(self, client_id: str) -> Tuple[bool, int]:
        """Check if client is rate limited."""
        now = time.time()
        window_start = now - self.period_seconds
        
        # Clean old requests
        self.requests[client_id] = [
            ts for ts in self.requests[client_id]
            if ts > window_start
        ]
        
        # Check limit
        request_count = len(self.requests[client_id])
        remaining = max(0, self.requests_limit - request_count)
        
        if request_count >= self.requests_limit:
            return True, remaining
        
        # Record request
        self.requests[client_id].append(now)
        
        return False, remaining - 1

    async def dispatch(
        self,
        request: Request,
        call_next: Callable,
    ) -> Response:
        # Skip rate limiting for health checks
        if request.url.path in ["/health", "/ready", "/metrics"]:
            return await call_next(request)
        
        client_id = self._get_client_id(request)
        is_limited, remaining = self._is_rate_limited(client_id)
        
        if is_limited:
            logger.warning(
                "Rate limit exceeded",
                client_id=client_id,
                path=request.url.path,
            )
            
            return JSONResponse(
                status_code=429,
                content={
                    "detail": "Too many requests",
                    "retry_after": self.period_seconds,
                },
                headers={
                    "Retry-After": str(self.period_seconds),
                    "X-RateLimit-Limit": str(self.requests_limit),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(int(time.time()) + self.period_seconds),
                },
            )
        
        response = await call_next(request)
        
        # Add rate limit headers
        response.headers["X-RateLimit-Limit"] = str(self.requests_limit)
        response.headers["X-RateLimit-Remaining"] = str(remaining)
        
        return response

