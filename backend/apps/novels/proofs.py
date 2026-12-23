"""The file that shows the permission of an author."""

from uuid import uuid4

from django.http import FileResponse, Http404
from rest_framework.serializers import ValidationError

MAX_SIZE = 5 * 1024 * 1024
# The first bytes of a file cannot lie as easily as its name.
TYPES = {b"%PDF-": "pdf", b"\xff\xd8\xff": "jpg", b"\x89PNG\r\n\x1a\n": "png"}


def new_name(file):
    """Checks an uploaded file and gives it a random name."""
    if file is None:
        raise ValidationError({"rights_proof": ["No file."]}, code="required")
    if file.size > MAX_SIZE:
        raise ValidationError({"rights_proof": ["At most 5 MB."]}, code="file_too_big")
    start = file.read(16)
    file.seek(0)
    for signature, extension in TYPES.items():
        if start.startswith(signature):
            return f"{uuid4()}.{extension}"
    raise ValidationError({"rights_proof": ["Only PDF, JPG and PNG."]}, code="file_type")


def download(edition):
    """Always a download, so a file never opens as a page of our website."""
    try:
        file = edition.rights_proof.open()
    except (ValueError, FileNotFoundError) as error:
        raise Http404 from error
    extension = edition.rights_proof.name.rsplit(".", 1)[-1]
    response = FileResponse(file, as_attachment=True, filename=f"rights-{edition.pk}.{extension}")
    response["Cache-Control"] = "private, no-store"
    return response
