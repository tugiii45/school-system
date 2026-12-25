from django.urls import path

from assignments import student_views
from helper.views import MyHelperView
from streaks.views import MyStreakView
from timetable.views import MyWeekView

from . import views

urlpatterns = [
    # Used by a parent
    path("children/<int:link_id>/pin/", views.SetPinView.as_view()),
    path("children/<int:link_id>/enter/", views.EnterView.as_view()),
    # Used by the child, with a student token
    path("me/", views.StudentMeView.as_view()),
    path("streak/", MyStreakView.as_view()),
    path("timetable/", MyWeekView.as_view()),
    path("assignments/", student_views.MyAssignmentsView.as_view()),
    path("assignments/<int:pk>/submit/", student_views.SubmitView.as_view()),
    path("assignments/<int:pk>/pdf/", student_views.QuestionPdfView.as_view()),
    path("assignments/<int:pk>/helper/", MyHelperView.as_view()),
    path("submissions/<int:pk>/pdf/", student_views.MyPdfView.as_view()),
]
