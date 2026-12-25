from django.urls import path
from rest_framework.routers import DefaultRouter

from accounts.views import UserViewSet

from . import views

router = DefaultRouter()
router.register("users", UserViewSet, basename="user")
router.register("terms", views.TermViewSet, basename="term")
router.register("subjects", views.SubjectViewSet, basename="subject")
router.register("classes", views.ClassroomViewSet, basename="classroom")
router.register("learners", views.LearnerViewSet, basename="learner")
router.register("guardianships", views.GuardianshipViewSet, basename="guardianship")
router.register("children", views.ChildViewSet, basename="child")
router.register("notices", views.NoticeViewSet, basename="notice")

urlpatterns = [
    path("school/", views.SchoolView.as_view()),
    path("summary/", views.SummaryView.as_view()),
    path("school/logo/", views.LogoView.as_view()),
    path("brand/", views.BrandView.as_view()),
    path("brand/logo/", views.BrandLogoView.as_view()),
    path("learners/admit/", views.AdmitView.as_view()),
    path("learners/import/", views.ImportView.as_view()),
] + router.urls
