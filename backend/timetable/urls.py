from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("periods", views.PeriodViewSet, basename="period")

urlpatterns = [
    path("", views.OverviewView.as_view()),
    path("pdf/", views.AllPdfView.as_view()),
    path("classes/<int:pk>/", views.ClassView.as_view()),
    path("classes/<int:pk>/pdf/", views.ClassPdfView.as_view()),
    path("teachers/<int:pk>/", views.TeacherView.as_view()),
    path("teachers/<int:pk>/pdf/", views.TeacherPdfView.as_view()),
    path("mine/", views.MineView.as_view()),
    path("mine/pdf/", views.TeacherPdfView.as_view()),
    path("children/", views.ChildrenView.as_view()),
] + router.urls
