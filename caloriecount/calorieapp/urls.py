from django.urls import include, path
from rest_framework.routers import SimpleRouter

from . import views

router = SimpleRouter()
router.register("foods", views.FoodEntryViewSet, basename="food")
router.register("workouts", views.WorkoutViewSet, basename="workout")

api_patterns = [
    path("auth/register/", views.RegisterView.as_view(), name="register"),
    path("auth/login/", views.LoginView.as_view(), name="login"),
    path("auth/logout/", views.LogoutView.as_view(), name="logout"),
    path("auth/me/", views.MeView.as_view(), name="me"),
    path("limit/", views.LimitView.as_view(), name="limit"),
    path("goals/", views.GoalsView.as_view(), name="goals"),
    path("steps/", views.StepsView.as_view(), name="steps"),
    path("activities/", views.ActivitiesView.as_view(), name="activities"),
    path("workouts/import/", views.WorkoutImportView.as_view(), name="workout-import"),
    path("integrations/", views.IntegrationListView.as_view(), name="integrations"),
    path("integrations/<str:provider>/", views.IntegrationDetailView.as_view(), name="integration"),
    path("integrations/<str:provider>/connect/", views.IntegrationConnectView.as_view(), name="integration-connect"),
    path("integrations/<str:provider>/callback/", views.IntegrationCallbackView.as_view(), name="integration-callback"),
    path("integrations/<str:provider>/sync/", views.IntegrationSyncView.as_view(), name="integration-sync"),
    path("summary/", views.SummaryView.as_view(), name="summary"),
    path("history/", views.HistoryView.as_view(), name="history"),
    path("profile/", views.ProfileView.as_view(), name="profile"),
    path("energy/", views.EnergyView.as_view(), name="energy"),
    path("energy/history/", views.EnergyHistoryView.as_view(), name="energy-history"),
    path("lookup/", views.LookupView.as_view(), name="lookup"),
    path("lookup/image/", views.LookupImageView.as_view(), name="lookup-image"),
    path("lookup/<int:fdc_id>/", views.LookupDetailView.as_view(), name="lookup-detail"),
    path("", include(router.urls)),
]

urlpatterns = [
    path("api/", include(api_patterns)),
]
