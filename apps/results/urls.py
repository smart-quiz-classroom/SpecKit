from django.urls import path
from apps.results.views import activity_results_view

app_name = "results"
urlpatterns = [path("activities/<int:activity_id>/results/", activity_results_view, name="activity_results")]
