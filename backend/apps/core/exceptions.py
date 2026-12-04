"""
Business errors and the API error shape.

Every API error looks like: {"code": "...", "message": "...", "fields": {...}}
"""

import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

logger = logging.getLogger(__name__)


class BusinessError(Exception):
    """Raised by services when a business rule is broken."""

    def __init__(
        self,
        message: str,
        code: str = "business_error",
        *,
        fields: dict | None = None,
        status_code: int = status.HTTP_400_BAD_REQUEST,
    ):
        super().__init__(message)
        self.message = message
        self.code = code
        self.fields = fields or {}
        self.status_code = status_code


def error_body(code: str, message: str, fields: dict | None = None) -> dict:
    return {"code": code, "message": message, "fields": fields or {}}


def _flatten_messages(detail) -> list[str]:
    if isinstance(detail, list):
        out = []
        for item in detail:
            out.extend(_flatten_messages(item))
        return out
    if isinstance(detail, dict):
        out = []
        for value in detail.values():
            out.extend(_flatten_messages(value))
        return out
    return [str(detail)]


def _field_errors(detail) -> dict:
    """Turn DRF validation detail into {field: [messages]}."""
    if not isinstance(detail, dict):
        return {}
    fields = {}
    for name, value in detail.items():
        if name == "non_field_errors":
            continue
        if isinstance(value, dict):
            fields[name] = _field_errors(value) or _flatten_messages(value)
        else:
            fields[name] = _flatten_messages(value)
    return fields


_STATUS_CODES = {
    exceptions.NotAuthenticated: "not_authenticated",
    exceptions.AuthenticationFailed: "authentication_failed",
    exceptions.PermissionDenied: "permission_denied",
    exceptions.NotFound: "not_found",
    exceptions.MethodNotAllowed: "method_not_allowed",
    exceptions.Throttled: "throttled",
    exceptions.ParseError: "parse_error",
    exceptions.UnsupportedMediaType: "unsupported_media_type",
}


def api_exception_handler(exc, context):
    if isinstance(exc, BusinessError):
        return Response(error_body(exc.code, exc.message, exc.fields), status=exc.status_code)

    if isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied()

    response = drf_exception_handler(exc, context)
    if response is None:
        # Unexpected error: log it, return a safe message.
        logger.exception("Unhandled API error", exc_info=exc)
        return Response(
            error_body("server_error", "Something went wrong. Please try again."),
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    if isinstance(exc, exceptions.ValidationError):
        detail = exc.detail
        fields = _field_errors(detail)
        if isinstance(detail, dict) and "non_field_errors" in detail:
            message = " ".join(_flatten_messages(detail["non_field_errors"]))
        elif fields:
            message = "Please check the highlighted fields."
        else:
            message = " ".join(_flatten_messages(detail)) or "Invalid data."
        response.data = error_body("validation_error", message, fields)
        return response

    # Use the exception's own code (e.g. "store_inactive") and fall back to a generic one.
    own_code = exc.get_codes() if hasattr(exc, "get_codes") else None
    if isinstance(own_code, str) and own_code:
        code = own_code
    else:
        code = next((c for cls, c in _STATUS_CODES.items() if isinstance(exc, cls)), None)
        code = code or getattr(exc, "default_code", "error")
    detail = getattr(exc, "detail", "")
    message = " ".join(_flatten_messages(detail)) if detail else str(exc)
    # SimpleJWT errors carry a nested detail dict ({"detail", "code", "messages"}).
    if isinstance(detail, dict) and "detail" in detail:
        message = str(detail["detail"])
        if detail.get("code"):
            code = str(detail["code"])  # e.g. "token_not_valid"
    response.data = error_body(code, message)
    return response
