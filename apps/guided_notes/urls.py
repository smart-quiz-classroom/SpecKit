from django.urls import path

from apps.guided_notes import views

app_name = "guided_notes"

urlpatterns = [
    path("", views.import_workbook_view, name="import_workbook"),
    path("<str:import_id>/", views.import_detail_view, name="import_detail"),
    path("activities/<int:activity_id>/export/", views.export_activity_view, name="export_activity"),
]
