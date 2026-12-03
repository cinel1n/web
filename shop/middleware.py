import logging
import re
import time
import uuid
from contextvars import ContextVar

from django.conf import settings
from django.db import connection

request_id = ContextVar("request_id", default="-")
logger = logging.getLogger("shop.requests")


class RequestIdFilter(logging.Filter):
    def filter(self, record):
        record.request_id = request_id.get()
        return True


def log_slow_query(execute, sql, params, many, context):
    start = time.perf_counter()
    try:
        return execute(sql, params, many, context)
    finally:
        ms = (time.perf_counter() - start) * 1000
        if ms >= settings.SLOW_QUERY_MS:
            logger.warning("slow query %.1f ms: %s", ms, sql)


class RequestIdMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        rid = request.headers.get("X-Request-ID", "")
        if not re.fullmatch(r"[\w-]{1,64}", rid):
            rid = uuid.uuid4().hex
        token = request_id.set(rid)
        start = time.perf_counter()
        try:
            with connection.execute_wrapper(log_slow_query):
                response = self.get_response(request)
            ms = (time.perf_counter() - start) * 1000
            logger.info("%s %s -> %s (%.1f ms)", request.method, request.path, response.status_code, ms)
            response["X-Request-ID"] = rid
            return response
        finally:
            request_id.reset(token)
