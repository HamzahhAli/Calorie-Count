from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("foods", views.FoodEntryViewSet, basename="food")

api_patterns = [
    path("auth/register/", views.RegisterView.as_view(), name="register"),
    path("auth/login/", views.LoginView.as_view(), name="login"),
    path("auth/logout/", views.LogoutView.as_view(), name="logout"),
    path("auth/me/", views.MeView.as_view(), name="me"),
    path("limit/", views.LimitView.as_view(), name="limit"),
    path("summary/", views.SummaryView.as_view(), name="summary"),
    path("history/", views.HistoryView.as_view(), name="history"),
    path("profile/", views.ProfileView.as_view(), name="profile"),
    path("energy/", views.EnergyView.as_view(), name="energy"),
    path("energy/history/", views.EnergyHistoryView.as_view(), name="energy-history"),
    path("lookup/", views.LookupView.as_view(), name="lookup"),
    path("lookup/<int:fdc_id>/", views.LookupDetailView.as_view(), name="lookup-detail"),
    path("", include(router.urls)),
]

urlpatterns = [
    path("api/", include(api_patterns)),
]
