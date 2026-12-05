"""
Optional error tracking with Sentry. Nothing is loaded unless SENTRY_DSN is set.

Before an error report leaves the server, `scrub_event` removes passwords, tokens, cookies and
customer phone numbers, so they never reach Sentry.
"""

import re

SECRET_KEYS = {
    "password",
    "old_password",
    "new_password",
    "temporary_password",
    "access",
    "refresh",
    "token",
    "authorization",
    "cookie",
    "secret",
    "api_key",
    "csrfmiddlewaretoken",
}
PHONE_KEYS = {"phone", "customer_phone", "mobile"}
SECRET_WORDS = ("password", "token", "secret", "cookie", "authorization")
# Pakistani mobile numbers: 03001234567, 0300-1234567, +92 300 1234567, 923001234567.
PHONE_RE = re.compile(r"(?:\+?92[\s-]?|0)3\d{2}[\s-]?\d{7}")
REDACTED = "[removed]"


def _is_secret(key: str) -> bool:
    k = key.lower()
    return k in SECRET_KEYS or any(word in k for word in SECRET_WORDS)


def scrub(value, key: str = ""):
    """Return a copy of value with secrets and phone numbers removed (dicts, lists and text)."""
    if key and _is_secret(key):
        return REDACTED
    if isinstance(value, dict):
        return {k: (REDACTED if str(k).lower() in PHONE_KEYS else scrub(v, str(k))) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [scrub(v) for v in value]
    if isinstance(value, str):
        return PHONE_RE.sub(REDACTED, value)
    return value


def scrub_event(event, hint=None):
    """Sentry `before_send` hook."""
    request = event.get("request")
    if isinstance(request, dict):
        request.pop("cookies", None)
        if isinstance(request.get("headers"), dict):
            request["headers"] = {
                k: (REDACTED if _is_secret(k) else v) for k, v in request["headers"].items()
            }
        for part in ("data", "query_string"):
            if part in request:
                request[part] = scrub(request[part])
    for name in ("extra", "contexts", "tags"):
        if name in event:
            event[name] = scrub(event[name])
    if "message" in event:
        event["message"] = scrub(event["message"])
    for exc in (event.get("exception") or {}).get("values", []) or []:
        if isinstance(exc.get("value"), str):
            exc["value"] = scrub(exc["value"])
        for frame in (exc.get("stacktrace") or {}).get("frames", []) or []:
            if "vars" in frame:
                frame["vars"] = scrub(frame["vars"])
    if "breadcrumbs" in event:
        event["breadcrumbs"] = scrub(event["breadcrumbs"])
    if isinstance(event.get("user"), dict):
        event["user"] = {k: v for k, v in event["user"].items() if k == "id"}
    return event


def clean_dsn(value: str) -> str:
    """
    Tidy a DSN pasted into .env: drop spaces, quotes, a trailing comma and a leading "dsn=",
    which are easy to copy from Sentry's code sample by mistake.
    """
    dsn = (value or "").strip()
    if dsn.lower().startswith("dsn="):
        dsn = dsn[4:].strip()
    return dsn.strip().rstrip(",").strip().strip("\"'").strip()


def init_sentry(dsn: str, *, environment: str, release: str = "") -> bool:
    """
    Turn on Sentry. A wrong DSN must never stop the shop's app from starting, so it only logs a
    warning and returns False.
    """
    import logging

    import sentry_sdk
    from sentry_sdk.integrations.django import DjangoIntegration
    from sentry_sdk.utils import BadDsn

    try:
        sentry_sdk.init(
            dsn=clean_dsn(dsn),
            environment=environment,
            release=release or None,
            integrations=[DjangoIntegration()],
            send_default_pii=False,
            include_local_variables=False,
            before_send=scrub_event,
            traces_sample_rate=0.0,
        )
    except BadDsn as exc:
        logging.getLogger(__name__).warning("Sentry is off: SENTRY_DSN is not valid (%s).", exc)
        return False
    return True
