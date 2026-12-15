"""Public, bounded image sizes for CMS placements and individual photos."""
import hashlib
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from django.conf import settings
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_safe
from PIL import Image, ImageOps

from .models import Photo, PhotoPlacement

SIZES = {"thumbnail": (360, 360), "card": (960, 960), "banner": (1920, 1440), "share": (1200, 630)}


def render_variant(photo, size):
    if size not in SIZES or not photo.image:
        raise Http404
    source = Path(photo.image.path)
    try:
        version = f"{source.name}:{source.stat().st_mtime_ns}:{size}:v1"
        key = hashlib.sha256(version.encode()).hexdigest()
        directory = Path(settings.MEDIA_ROOT) / "editorial" / "variants"
        suffix = ".jpg" if size == "share" else ".webp"
        target = directory / (key + suffix)
        if not target.is_file():
            directory.mkdir(parents=True, exist_ok=True)
            with Image.open(source) as original:
                image = ImageOps.exif_transpose(original)
                if size == "share":
                    image = ImageOps.fit(image.convert("RGB"), SIZES[size], Image.Resampling.LANCZOS)
                else:
                    image.thumbnail(SIZES[size], Image.Resampling.LANCZOS)
                # Concurrent requests must never read a partially encoded file.
                with NamedTemporaryFile(dir=directory, delete=False) as tmp:
                    try:
                        image.save(tmp, format="JPEG" if size == "share" else "WEBP", quality=83)
                        tmp.close()
                        os.replace(tmp.name, target)
                    finally:
                        Path(tmp.name).unlink(missing_ok=True)
        return FileResponse(target.open("rb"), content_type="image/jpeg" if size == "share" else "image/webp")
    except (FileNotFoundError, Image.UnidentifiedImageError, Image.DecompressionBombError) as exc:
        raise Http404 from exc


@require_safe
@cache_control(public=True, max_age=86400)
def photo_variant(request, pk, size):
    return render_variant(get_object_or_404(Photo, pk=pk), size)


@require_safe
@cache_control(public=True, max_age=300)
def placement_image(request, location, size):
    placement = (
        PhotoPlacement.objects.select_related("photo")
        .filter(location=location)
        .order_by("order", "pk")
        .first()
    )
    if placement is None:
        raise Http404
    return render_variant(placement.photo, size)
