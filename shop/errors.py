import logging

from django.db import IntegrityError
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from .middleware import request_id

logger = logging.getLogger(__name__)


class DomainError(Exception):
    status = 400
    code = "bad_request"

    def __init__(self, message):
        super().__init__(message)
        self.message = message


class NotFound(DomainError):
    status, code = 404, "not_found"


class Forbidden(DomainError):
    status, code = 403, "forbidden"


class Conflict(DomainError):
    status, code = 409, "conflict"


def body(code, message, details=None):
    return {"error": {"code": code, "message": message, "details": details, "request_id": request_id.get()}}


def exception_handler(exc, context):
    if isinstance(exc, DomainError):
        logger.warning("%s: %s", exc.code, exc.message)
        return Response(body(exc.code, exc.message), status=exc.status)
    if isinstance(exc, IntegrityError):
        logger.warning("integrity error: %s", exc)
        return Response(body("conflict", "Такая запись уже существует"), status=409)

    response = drf_exception_handler(exc, context)
    if response is None:
        logger.error("unhandled error", exc_info=exc)
        return Response(body("internal_error", "Внутренняя ошибка сервера"), status=500)

    if isinstance(exc, ValidationError):
        response.data = body("validation_error", "Некорректные данные", response.data)
    else:
        codes = {401: "unauthorized", 403: "forbidden", 404: "not_found", 405: "method_not_allowed"}
        message = str(response.data.get("detail", "Ошибка запроса"))
        response.data = body(codes.get(response.status_code, "error"), message)
    logger.warning("%s: %s", response.status_code, response.data["error"]["message"])
    return response
