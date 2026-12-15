import logging

from django.http import HttpResponse
from rest_framework import serializers
from rest_framework.decorators import api_view, authentication_classes, permission_classes, throttle_classes, parser_classes
from rest_framework.parsers import JSONParser
from rest_framework.permissions import AllowAny
from rest_framework.throttling import AnonRateThrottle
from drf_spectacular.utils import extend_schema

logger = logging.getLogger("frontend.errors")


class ReportThrottle(AnonRateThrottle):
    scope = "frontend_errors"
    rate = "30/min"


class ErrorReport(serializers.Serializer):
    # Accept only bounded diagnostic identifiers, never free text or arbitrary URLs.
    id = serializers.RegexField(r"^[a-f0-9]{16}$")
    operation = serializers.RegexField(r"^[a-zA-Z][a-zA-Z0-9_.]{0,63}$")
    page = serializers.RegexField(r"^/[a-zA-Z0-9_-]{0,60}$")
    status = serializers.RegexField(r"^(?:[1-5]\d\d|[A-Z_]{1,24})$")
    kind = serializers.RegexField(r"^[a-zA-Z][a-zA-Z0-9_]{0,47}$")
    lang = serializers.RegexField(r"^[a-z]{2}$", required=False)
    cms = serializers.RegexField(r"^/[a-zA-Z0-9_-]{0,60}$", required=False)
    frames = serializers.ListField(
        child=serializers.RegexField(r"^[a-zA-Z0-9_.-]{1,96}:[0-9]{1,9}:[0-9]{1,9}$"),
        max_length=6, required=False,
    )


@extend_schema(exclude=True)
@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@throttle_classes([ReportThrottle])
@parser_classes([JSONParser])
def frontend_error(request):
    length = request.META.get("CONTENT_LENGTH") or ""
    if not length.isascii() or not length.isdigit() or len(length) > 4 or int(length) > 2048:
        return HttpResponse(status=413)
    report = ErrorReport(data=request.data)
    if not report.is_valid():
        return HttpResponse(status=400)
    logger.error("Browser failure", extra={"event": dict(report.validated_data)})
    return HttpResponse(status=204)
