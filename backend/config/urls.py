"""
URL configuration for config project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/6.1/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""

from django.contrib import admin
from django.urls import include, path
from accounts.views import LoginView, MeView, PasswordView, TwoStepView
from accounts.forgot import ForgotView, ResetView
from rest_framework_simplejwt.views import TokenRefreshView

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/login/", LoginView.as_view()),
    path("api/refresh/", TokenRefreshView.as_view()),
    path("api/forgot/", ForgotView.as_view()),
    path("api/forgot/reset/", ResetView.as_view()),
    path("api/me/", MeView.as_view()),
    path("api/me/password/", PasswordView.as_view()),
    path("api/me/two-step/", TwoStepView.as_view()),
    *[
        path(f"api/me/two-step/{what}/", TwoStepView.as_view(), {"what": what})
        for what in ("start", "confirm", "off", "codes")
    ],
    path("api/", include("school.urls")),
    path("api/attendance/", include("attendance.urls")),
    path("api/assignments/", include("assignments.urls")),
    path("api/student/", include("students.urls")),
    path("api/streaks/", include("streaks.urls")),
    path("api/results/", include("results.urls")),
    path("api/fees/", include("fees.urls")),
    path("api/helper/", include("helper.urls")),
    path("api/sms/", include("sms.urls")),
    path("api/timetable/", include("timetable.urls")),
]
