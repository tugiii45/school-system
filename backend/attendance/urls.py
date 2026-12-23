from django.urls import path

from . import views

urlpatterns = [
    path("classes/", views.ClassesView.as_view()),
    path("register/", views.RegisterView.as_view()),
    path("children/", views.ChildrenView.as_view()),
]
