"""Root URL configuration."""
from django.contrib import admin
from django.urls import include, path

from apps.accounts.views import home

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),
    path("manage/", include("apps.accounts.urls")),
    path("manage/guided-notes/", include("apps.guided_notes.urls")),
    path("", include("apps.activities.urls")),
    path("", include("apps.submissions.urls")),
    path("", include("apps.results.urls")),
    path("", home, name="home"),
]
