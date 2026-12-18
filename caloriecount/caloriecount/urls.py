from django.contrib import admin
from django.urls import include, path, re_path

from calorieapp.views import web_app

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("calorieapp.urls")),
    # Everything else is handled by the single-page web app.
    re_path(r"^(?!api/|admin/|static/).*$", web_app, name="web-app"),
]
