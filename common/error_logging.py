"""One JSON record per failure. Never serialize requests, response values or locals."""
import json
import logging
import re
import traceback
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

logger = logging.getLogger("backend.errors")


class ErrorFormatter(logging.Formatter):
    def format(self, record):
        event = {
            "time": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
            "level": record.levelname,
            **getattr(record, "event", {"source": record.name, "line": record.lineno}),
        }
        if record.exc_info and record.exc_info[1]:
            exc = record.exc_info[1]
            event["exception"] = type(exc).__name__
            event["frames"] = [
                f"{Path(frame.filename).name}:{frame.lineno}:{frame.name}"
                for frame in traceback.extract_tb(exc.__traceback__, limit=-16)
            ]
        return json.dumps(event, ensure_ascii=True)


def validation_codes(data):
    # DRF ErrorDetail.code identifies e.g. required, unique, permission_denied.
    fields = {}
    if isinstance(data, dict):
        for key, value in list(data.items())[:12]:
            if not isinstance(key, str) or not re.fullmatch(r"[a-zA-Z_]\w{0,47}", key):
                continue
            if isinstance(value, (tuple, list)) and value:
                value = value[0]
            code = getattr(value, "code", None)
            if isinstance(code, str) and re.fullmatch(r"[a-z_]{1,48}", code):
                fields[key] = code
            elif key in ("lang", "path", "content_json", "detail", "file"):
                fields[key] = "required" if value == "This field is required." else "invalid"
    return fields


class ErrorLogMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def process_exception(self, request, exception):
        request.log_exception = exception

    def __call__(self, request):
        response = self.get_response(request)
        match = request.resolver_match
        if response.status_code < 400 or (match and match.url_name == "frontend-error" and response.status_code < 500):
            return response

        request_id = uuid4().hex[:16]
        response["X-Request-ID"] = request_id
        event = {
            "id": request_id,
            "method": request.method,
            "route": match.url_name if match else "unresolved",
            "status": response.status_code,
        }
        fields = validation_codes(getattr(response, "data", None))
        if fields:
            event["fields"] = fields
        logger.log(
            logging.ERROR if response.status_code >= 500 else logging.WARNING,
            "HTTP failure", extra={"event": event}, exc_info=getattr(request, "log_exception", None),
        )
        return response
