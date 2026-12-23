from django.urls import path

from . import views

urlpatterns = [path("class/", views.ClassStreaksView.as_view())]
