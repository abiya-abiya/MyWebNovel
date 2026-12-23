from rest_framework.exceptions import ErrorDetail, ValidationError
from rest_framework.views import exception_handler as drf_exception_handler


def _codes(value):
    """Collect the error codes of one field in a flat list."""
    if isinstance(value, ErrorDetail):
        return [value.code]
    if isinstance(value, dict):
        value = value.values()
    return [code for item in value for code in _codes(item)]


def exception_handler(error, context):
    """Answer with error codes. The website turns codes into Uzbek, English or Russian.

    {"code": "invalid", "fields": {"email": ["unique"]}}
    """
    response = drf_exception_handler(error, context)
    if response is None:
        return None
    if isinstance(error, ValidationError):
        fields = error.detail if isinstance(error.detail, dict) else {"non_field_errors": error.detail}
        response.data = {
            "code": "invalid",
            "fields": {name: _codes(value) for name, value in fields.items()},
        }
    else:
        detail = response.data.get("detail")
        response.data = {"code": getattr(detail, "code", "error"), "fields": {}}
    return response
