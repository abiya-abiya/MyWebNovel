from django.db import DatabaseError, connection
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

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
