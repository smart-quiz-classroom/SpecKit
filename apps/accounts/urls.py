from django.urls import path

from apps.accounts import views

app_name = "accounts"

urlpatterns = [
    path("teacher/", views.teacher_dashboard, name="teacher_dashboard"),
    path("teacher/teams/new/", views.create_team_view, name="create_team"),
    path("teacher/students/new/", views.create_student_view, name="create_student"),
    path("teacher/assign-team/", views.assign_team_view, name="assign_team"),
    path("student/", views.student_dashboard, name="student_dashboard"),
]
