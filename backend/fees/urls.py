from django.urls import path, re_path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("items", views.FeeItemViewSet, basename="fee-item")

urlpatterns = [
    path("bill/", views.BillView.as_view()),
    path("accounts/", views.AccountsView.as_view()),
    path("accounts/<int:pk>/", views.AccountView.as_view()),
    path("accounts/<int:pk>/pdf/", views.StatementView.as_view()),
    path("payments/", views.PaymentsView.as_view()),
    path("payments/<int:pk>/assign/", views.AssignView.as_view()),
    path("payments/<int:pk>/reverse/", views.ReverseView.as_view()),
    path("payments/<int:pk>/pdf/", views.ReceiptView.as_view()),
    path("children/", views.ChildrenView.as_view()),
    path("pay/", views.PayView.as_view()),
    path("pay/<int:pk>/", views.PayStatusView.as_view()),
    re_path(r"^callback/(?P<secret>[^/]+)/(?P<kind>stk|confirm|validate)/$", views.CallbackView.as_view()),
] + router.urls
