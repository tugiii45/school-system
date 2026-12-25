from django.urls import path

from . import views

urlpatterns = [
    path("settings/", views.SettingsView.as_view()),
    path("messages/", views.MessagesView.as_view()),
    path("messages/<int:pk>/retry/", views.RetryView.as_view()),
    path("reminders/", views.RemindersView.as_view()),
]
