from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("exams", views.ExamViewSet, basename="exam")

urlpatterns = [
    path("levels/", views.LevelsView.as_view()),
    path("choices/", views.ChoicesView.as_view()),
    path("sheet/", views.SheetView.as_view()),
    path("exams/<int:pk>/progress/", views.ProgressView.as_view()),
    path("class/", views.ClassResultsView.as_view()),
    path("class/pdf/", views.ClassReportsView.as_view()),
    path("comment/", views.CommentView.as_view()),
    path("children/", views.ChildrenView.as_view()),
    path("report/<int:learner_id>/<int:term_id>/", views.ReportView.as_view()),
] + router.urls
