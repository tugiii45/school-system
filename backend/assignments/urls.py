from django.urls import path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("", views.AssignmentViewSet, basename="assignment")

urlpatterns = [
    path("children/", views.ChildrenView.as_view()),
    path("<int:pk>/pdf/", views.QuestionPdfView.as_view()),
    path("submissions/<int:pk>/mark/", views.MarkView.as_view()),
    path("submissions/<int:pk>/pdf/", views.PdfView.as_view()),
] + router.urls
