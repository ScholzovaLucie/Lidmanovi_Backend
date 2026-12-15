"""Import legacy website images into empty CMS locations, never replace assigned photos."""
import json
from pathlib import Path

from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from PIL import Image

from editorial_system.photo.models import Photo, PhotoPlacement

MANIFEST = Path(__file__).resolve().parents[2] / "photo" / "site_images.json"


class Command(BaseCommand):
    help = "Validate legacy images, then populate empty CMS placements with --apply."

    def add_arguments(self, parser):
        parser.add_argument("public_dir", type=Path)
        parser.add_argument("--apply", action="store_true")

    def handle(self, public_dir, **options):
        manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
        occupied = {name.lower() for name in PhotoPlacement.objects.values_list("location", flat=True)}
        pending = {key: paths for key, paths in manifest.items() if key.lower() not in occupied}
        files = {path for paths in pending.values() for path in paths}
        for name in sorted(files):
            try:
                with Image.open(public_dir / name) as image:
                    image.verify()
            except (OSError, ValueError) as exc:
                raise CommandError(f"Invalid image {name}: {exc}") from exc
        self.stdout.write(f"{len(pending)} empty locations, {len(files)} source images")
        if not options["apply"]:
            return

        created = {}
        try:
            with transaction.atomic():
                for location, paths in pending.items():
                    if PhotoPlacement.objects.filter(location__iexact=location).exists():
                        continue
                    for order, name in enumerate(paths):
                        if name not in created:
                            photo = Photo(category=location)
                            with (public_dir / name).open("rb") as source:
                                photo.image.save(Path(name).name, File(source), save=False)
                            created[name] = photo
                            photo.save()
                        PhotoPlacement.objects.create(location=location, photo=created[name], order=order)
        except Exception:
            for photo in created.values():
                photo.image.delete(save=False)
            raise
        self.stdout.write(self.style.SUCCESS(f"Imported {len(created)} images"))
