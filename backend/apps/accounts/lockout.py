"""
Login lockout: after too many wrong passwords a username (or an IP address) is blocked for a while.

Counts live in the cache (Redis in production), so every Gunicorn worker sees the same numbers.
Two separate scopes are used: "api" (the app login) and "admin" (the Django admin login), so a
locked admin login never blocks the shop's billing staff and the other way round.
"""

from django.conf import settings
from django.core.cache import cache

LOCKED_MESSAGE = "Too many wrong passwords. Try again in 15 minutes."
LOCKED_CODE = "too_many_attempts"


def max_attempts() -> int:
    return getattr(settings, "LOGIN_LOCK_ATTEMPTS", 5)


def lock_seconds() -> int:
    return getattr(settings, "LOGIN_LOCK_SECONDS", 15 * 60)


def _count_key(scope: str, kind: str, value: str) -> str:
    return f"lockout:{scope}:{kind}:count:{value.strip().lower()}"


def _lock_key(scope: str, kind: str, value: str) -> str:
    return f"lockout:{scope}:{kind}:lock:{value.strip().lower()}"


def _targets(username: str | None, ip: str | None) -> list[tuple[str, str]]:
    out = []
    if username and username.strip():
        out.append(("user", username))
    if ip:
        out.append(("ip", ip))
    return out


def is_locked(scope: str, *, username: str | None = None, ip: str | None = None) -> bool:
    return any(cache.get(_lock_key(scope, kind, value)) for kind, value in _targets(username, ip))


def record_failure(scope: str, *, username: str | None = None, ip: str | None = None) -> None:
    """Count one wrong password. On the limit, the username / IP is locked for lock_seconds()."""
    timeout = lock_seconds()
    for kind, value in _targets(username, ip):
        key = _count_key(scope, kind, value)
        if cache.add(key, 1, timeout):
            count = 1
        else:
            try:
                count = cache.incr(key)
            except ValueError:  # expired between add() and incr()
                cache.set(key, 1, timeout)
                count = 1
        if count >= max_attempts():
            cache.set(_lock_key(scope, kind, value), True, timeout)
            cache.delete(key)


def reset(scope: str, *, username: str | None = None) -> None:
    """A correct login clears the wrong-password count of that username."""
    if username and username.strip():
        cache.delete(_count_key(scope, "user", username))


def client_ip(request) -> str:
    """
    The caller's IP address. Behind proxies (NUM_PROXIES) the real address is taken from
    X-Forwarded-For, the same way DRF's rate limits do it.
    """
    meta = request.META
    remote = meta.get("REMOTE_ADDR", "") or ""
    forwarded = meta.get("HTTP_X_FORWARDED_FOR")
    num_proxies = settings.REST_FRAMEWORK.get("NUM_PROXIES")
    if num_proxies is not None and forwarded:
        if num_proxies == 0:
            return remote
        addresses = [a.strip() for a in forwarded.split(",") if a.strip()]
        if addresses:
            return addresses[-min(num_proxies, len(addresses))]
    return remote
