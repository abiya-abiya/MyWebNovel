"""Pictures that users upload: covers and profile pictures."""

from io import BytesIO
from uuid import uuid4

from django.core.files.base import ContentFile
from django.db import transaction
from PIL import Image, ImageOps
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

MAX_SIZE = 5 * 1024 * 1024
MAX_PIXELS = 30_000_000


def clean_image(file, size):
    """A new WebP picture of exactly this size.

    We never keep the file of the user: it may hide a script, or the place where a photo was taken.
    """
    if file is None:
        raise ValidationError({"image": ["No file."]}, code="required")
    if file.size > MAX_SIZE:
        raise ValidationError({"image": ["At most 5 MB."]}, code="file_too_big")
    try:
        with Image.open(file, formats=["JPEG", "PNG", "WEBP"]) as image:
            if image.width * image.height > MAX_PIXELS:
                raise ValidationError({"image": ["Too many pixels."]}, code="image_too_large")
            small = ImageOps.fit(ImageOps.exif_transpose(image).convert("RGBA"), size)
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError) as error:
        raise ValidationError({"image": ["Not a picture."]}, code="image_type") from error
    white = Image.new("RGBA", size, "white")
    result = BytesIO()
    Image.alpha_composite(white, small).convert("RGB").save(result, "WEBP", quality=85)
    return ContentFile(result.getvalue(), f"{uuid4()}.webp")


def replace_image(instance, field, new=None):
    """Save the new picture, or none, and delete the old file."""
    with transaction.atomic():
        row = type(instance)._default_manager.select_for_update(no_key=True).get(pk=instance.pk)
        delete_file_later(getattr(row, field))
        setattr(row, field, "")
        if new:
            getattr(row, field).save(new.name, new, save=False)
        row.save(update_fields=[field])


def delete_file_later(file):
    """After the transaction. Before that, it could still be undone."""
    if file:
        name, storage = file.name, file.storage
        transaction.on_commit(lambda: storage.delete(name))


class ImageAddressField(serializers.CharField):
    """/media/... without the address of Django, because the browser only knows the website."""

    def __init__(self, **kwargs):
        super().__init__(read_only=True, **kwargs)

    def to_representation(self, file):
        return file.url if file else ""
