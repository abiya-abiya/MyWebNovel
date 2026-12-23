from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("apps.core.urls")),
    path("api/v1/", include("apps.accounts.urls")),
    # Before the novels: novels/<slug>/like must not be read as novels/<slug>/<language>.
    path("api/v1/", include("apps.community.urls")),
    path("api/v1/", include("apps.novels.urls")),
]

# The API documentation page is only for development.
if settings.DEBUG:
    urlpatterns += [
        path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
        path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
        *static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT),
    ]
