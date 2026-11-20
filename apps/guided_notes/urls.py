from django.urls import path

from apps.guided_notes import views

app_name = "guided_notes"

urlpatterns = [
    path("", views.import_workbook_view, name="import_workbook"),
    path("<str:import_id>/", views.import_detail_view, name="import_detail"),
]
