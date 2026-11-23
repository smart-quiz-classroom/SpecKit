from django.urls import path

from apps.activities import views

app_name = "activities"

urlpatterns = [
    path("teacher/activities/", views.teacher_activities, name="teacher_activities"),
    path("teacher/activities/<int:activity_id>/start/", views.set_activity_state,
         {"target_state": "started"}, name="start_activity"),
    path("teacher/activities/<int:activity_id>/end/", views.set_activity_state,
         {"target_state": "ended"}, name="end_activity"),
    path("teacher/activities/<int:activity_id>/next/", views.next_question, name="next_question"),
    path("teacher/activities/<int:activity_id>/monitor/",views.teacher_monitor, name="monitor"),
    path("teacher/activities/<int:activity_id>/submissions/", views.teacher_submission_status, name="submission_status"),
    path("activities/", views.student_activities, name="student_activities"),
    path("activities/<int:activity_id>/state/", views.activity_state, name="activity_state"),
]
