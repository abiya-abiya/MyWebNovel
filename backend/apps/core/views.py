from django.db import DatabaseError, connection
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.throttles import UploadThrottle

from .images import clean_image, replace_image

HealthAnswer = inline_serializer("Health", {"status": serializers.ChoiceField(["ok", "error"])})


class HealthView(APIView):
    """Says whether the API and its database are working."""

    permission_classes = [AllowAny]

    @extend_schema(responses={200: HealthAnswer, 503: HealthAnswer})
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT 1")
        except DatabaseError:
            return Response({"status": "error"}, status=503)
        return Response({"status": "ok"})


class ImageView(APIView):
    """Base for one picture: PUT a form with the file `image`, or DELETE it."""

    parser_classes = [MultiPartParser]
    throttle_classes = [UploadThrottle]
    field = None
    size = None

    @extend_schema(
        request={"multipart/form-data": inline_serializer("Image", {"image": serializers.FileField()})},
        responses=inline_serializer("ImageAnswer", {"image": serializers.CharField()}),
    )
    def put(self, request, **kwargs):
        row = self.get_object()
        replace_image(row, self.field, clean_image(request.FILES.get("image"), self.size))
        row.refresh_from_db(fields=[self.field])
        return Response({"image": getattr(row, self.field).url})

    @extend_schema(responses={204: None})
    def delete(self, request, **kwargs):
        replace_image(self.get_object(), self.field)
        return Response(status=204)
