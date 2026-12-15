import json
from io import BytesIO

import pytest
from django.core.management import call_command
from PIL import Image

from editorial_system.management.commands import import_site_images
from editorial_system.photo.models import Photo, PhotoPlacement

pytestmark = pytest.mark.django_db


def test_import_placements_and_resized_images(client, tmp_path, settings, monkeypatch):
    settings.MEDIA_ROOT = tmp_path / "media"
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"hero": ["test.png"], "cover": ["test.png"]}))
    monkeypatch.setattr(import_site_images, "MANIFEST", manifest)
    Image.new("RGB", (1600, 900), "blue").save(tmp_path / "test.png")
    call_command("import_site_images", str(tmp_path))
    assert not Photo.objects.exists()
    for _ in range(2):
        call_command("import_site_images", str(tmp_path), apply=True)
    assert PhotoPlacement.objects.count() == 2
    assert Photo.objects.count() == 1
    for size, dimensions in [("card", (960, 540)), ("share", (1200, 630)), ("thumbnail", (360, 203))]:
        response = client.get(f"/editorial_system/image/hero/{size}/")
        assert response.status_code == 200
        assert Image.open(BytesIO(b"".join(response.streaming_content))).size == dimensions
    assert client.get("/editorial_system/image/missing/card/").status_code == 404
    assert client.get("/editorial_system/image/hero/unknown/").status_code == 404


def test_grouped_placements(client):
    photo = Photo.objects.create(category="home", image="example.webp")
    for location in ("hero", "cover", "other"):
        PhotoPlacement.objects.create(photo=photo, location=location)
    endpoint = "/editorial_system/photo-placements/"
    response = client.get(endpoint, {"locations": "hero,cover"})
    assert [item["location"] for item in response.json()["results"]] == ["cover", "hero"]
    assert client.get(endpoint, {"locations": ",".join(["x"] * 17)}).status_code == 400
