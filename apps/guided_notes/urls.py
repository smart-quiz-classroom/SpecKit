from django.urls import path

from apps.guided_notes import views

app_name = "guided_notes"

urlpatterns = [
    path("", views.import_sheet_view, name="import_sheet"),
    path("google/connect/", views.google_connect_view, name="google_connect"),
    path("google/callback/", views.google_callback_view, name="google_callback"),
    path("google/disconnect/", views.google_disconnect_view, name="google_disconnect"),
    path("activities/<int:activity_id>/export/", views.export_activity_view, name="export_activity"),
    path("<str:import_id>/", views.import_detail_view, name="import_detail"),
]
