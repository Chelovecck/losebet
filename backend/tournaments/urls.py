from rest_framework.routers import DefaultRouter

from .views import (
    MatchViewSet,
    RegistrationViewSet,
    TeamViewSet,
    TournamentViewSet,
    UserViewSet,
)

router = DefaultRouter()
router.register("tournaments", TournamentViewSet, basename="tournament")
router.register("registrations", RegistrationViewSet, basename="registration")
router.register("matches", MatchViewSet, basename="match")
router.register("teams", TeamViewSet, basename="team")
router.register("users", UserViewSet, basename="user")

urlpatterns = router.urls
