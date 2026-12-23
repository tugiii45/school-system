from django.urls import path

from . import views

urlpatterns = [
    path("chats/", views.ChatsView.as_view()),
    path("children/", views.ChildrenView.as_view()),
    path("children/<int:link_id>/permission/", views.PermissionView.as_view()),
    path("worries/", views.WorriesView.as_view()),
    path("worries/<int:pk>/follow-up/", views.FollowUpView.as_view()),
    path("settings/", views.HelperSettingsView.as_view()),
]
