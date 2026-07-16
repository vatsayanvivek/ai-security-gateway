"""
In-memory sliding-window rate limiter, keyed per team.

This is intentionally simple for a single-instance local demo. The
comment at the bottom shows the one-line swap to make this
horizontally scalable (Redis token bucket) — worth mentioning in a
demo/interview as the deliberate v1 -> v2 upgrade path.
"""

import time
from collections import defaultdict, deque

_WINDOW_SECONDS = 60
_requests: dict[str, deque] = defaultdict(deque)


def check_rate_limit(team_name: str, limit_rpm: int) -> bool:
    """Returns True if the request is allowed, False if the team is over its limit."""
    now = time.time()
    window = _requests[team_name]

    while window and now - window[0] > _WINDOW_SECONDS:
        window.popleft()

    if len(window) >= limit_rpm:
        return False

    window.append(now)
    return True


# --- Production upgrade path ---
# Swap this module's storage for Redis (INCR + EXPIRE or a Lua token-bucket
# script) so rate limits are enforced consistently across multiple gateway
# replicas instead of per-process. Everything else in the gateway is
# already stateless and horizontally scalable.
