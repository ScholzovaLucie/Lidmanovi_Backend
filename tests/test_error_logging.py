import json
import logging
from unittest.mock import patch

import pytest
from django.core.cache import cache
from rest_framework.test import APIClient

from common.error_logging import ErrorFormatter


@pytest.fixture
def events():
    records = {"backend": [], "frontend": []}

    class Capture(logging.Handler):
        def emit(self, record):
            records[record.name.split(".")[0]].append(json.loads(self.format(record)))

    handler = Capture()
    handler.setFormatter(ErrorFormatter())
    loggers = [logging.getLogger(f"{name}.errors") for name in records]
    old = [logger.handlers for logger in loggers]
    for logger in loggers:
        logger.handlers = [handler]
    cache.clear()
    yield records
    for logger, handlers in zip(loggers, old):
        logger.handlers = handlers
    cache.clear()


@pytest.mark.django_db
def test_editor_failure_and_frontend_report(events, admin_user):
    client = APIClient()
    client.force_authenticate(admin_user)
    response = client.put("/editorial_system/pages/upsert/?secret=hidden",
                          {"lang": "cs", "content_json": {"private": "hidden"}}, format="json")
    assert response.status_code == 400
    key = response["X-Request-ID"]
    assert events["backend"][0]["fields"] == {"path": "required"}
    assert events["backend"][0]["id"] == key
    assert not events["frontend"]
    client.force_authenticate(None)
    report = {"id": key, "status": "400", "operation": "upsertCmsPage", "kind": "Error",
              "page": "/kontakt", "lang": "cs", "cms": "/kontakt", "body": "hidden"}
    assert client.post("/editorial_system/frontend-errors/", report, format="json").status_code == 204
    assert events["frontend"][0]["id"] == key
    assert len(events["backend"]) == len(events["frontend"]) == 1
    assert "hidden" not in str(events)


@pytest.mark.django_db
def test_exception_trace(events, admin_user):
    client = APIClient()
    client.raise_request_exception = False
    client.force_authenticate(admin_user)
    with patch("editorial_system.page.views.PageViewSet.upsert", side_effect=ValueError("hidden")):
        response = client.put("/editorial_system/pages/upsert/", {}, format="json")
    assert response.status_code == 500
    event, = events["backend"]
    assert event["exception"] == "ValueError"
    assert event["frames"]
    assert event["id"] == response["X-Request-ID"]
    assert "hidden" not in str(event)


def test_invalid_and_oversized_reports(events):
    client = APIClient()
    url = "/editorial_system/frontend-errors/"
    assert client.post(url, {"operation": "fake\nentry"}, format="json").status_code == 400
    assert client.post(url, {"body": "a" * 2049}, format="json").status_code == 413
    assert not any(events.values())
