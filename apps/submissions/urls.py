from django.urls import path

from apps.submissions import views

app_name = "submissions"

urlpatterns = [
    path("activities/<int:activity_id>/answer/", views.answer_page, name="answer_page"),
    path("activities/<int:activity_id>/answers/", views.submit_answer_view, name="submit_answer"),
]
