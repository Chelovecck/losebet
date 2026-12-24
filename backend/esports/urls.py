from pathlib import Path

from django.conf import settings
from django.contrib import admin
from django.http import Http404, JsonResponse
from django.urls import include, path, re_path
from django.views.static import serve


def health(request):
    return JsonResponse({"status": "ok"})


FRONTEND_DIST = Path(settings.BASE_DIR).parent / "frontend" / "dist"


def spa(request, path=""):
    root = FRONTEND_DIST.resolve()
    if path:
        target = (root / path).resolve()
        if root in target.parents and target.is_file():
            return serve(request, path, document_root=str(root))
    if not (root / "index.html").is_file():
        raise Http404("Фронтенд не собран: выполните npm run build в папке frontend.")
    return serve(request, "index.html", document_root=str(root))


urlpatterns = [
    path("health", health, name="health"),
    path("health/", health, name="health-slash"),
    path("admin/", admin.site.urls),
    path("api/auth/", include("tournaments.auth_urls")),
    path("api/", include("tournaments.urls")),
    re_path(r"^(?!api/|admin/|health/?$)(?P<path>.*)$", spa),
]
