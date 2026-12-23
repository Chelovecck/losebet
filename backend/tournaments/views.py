from django.contrib.auth import authenticate
from django.contrib.auth import login as django_login
from django.contrib.auth import logout as django_logout
from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Count, Q
from django.middleware.csrf import get_token
from django.utils import timezone
from rest_framework import permissions, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from .models import Match, Registration, Team, TeamMember, Tournament
from .permissions import IsCaptainOrOrganizer, IsOrganizer, is_organizer
from .serializers import (
    MatchSerializer,
    MatchUpdateSerializer,
    RegistrationBriefSerializer,
    RegistrationSerializer,
    RegistrationUpdateSerializer,
    TeamSerializer,
    TournamentSerializer,
    UserSerializer,
)
from . import services


# ---------------------------------------------------------------------------
# Аутентификация
# ---------------------------------------------------------------------------


class AuthViewSet(viewsets.ViewSet):
    """Аутентификация через сессии (login/logout/me/csrf)."""

    permission_classes = []

    @action(detail=False, methods=["post"], url_path="login", permission_classes=[])
    def login(self, request):
        username = request.data.get("username")
        password = request.data.get("password")
        user = authenticate(request, username=username, password=password)
        if user is None:
            return Response(
                {"detail": "Неверное имя пользователя или пароль."}, status=status.HTTP_401_UNAUTHORIZED
            )
        django_login(request, user)
        return Response(UserSerializer(user).data, status=status.HTTP_200_OK)

    @action(detail=False, methods=["post"], url_path="logout", permission_classes=[])
    def logout(self, request):
        django_logout(request)
        return Response({"detail": "Вы вышли из системы."}, status=status.HTTP_200_OK)

    @action(detail=False, methods=["get"], url_path="me")
    def me(self, request):
        if not request.user.is_authenticated:
            return Response({"detail": "Не аутентифицирован."}, status=status.HTTP_401_UNAUTHORIZED)
        return Response(UserSerializer(request.user).data, status=status.HTTP_200_OK)

    @action(detail=False, methods=["get"], url_path="csrf", permission_classes=[])
    def csrf(self, request):
        """Выдаёт CSRF-токен и устанавливает cookie для SPA-клиента."""
        return Response({"csrfToken": get_token(request)}, status=status.HTTP_200_OK)


class RegisterViewSet(viewsets.ViewSet):
    """Регистрация обычного пользователя (игрока / капитана)."""

    permission_classes = []

    def create(self, request):
        username = (request.data.get("username") or "").strip()
        password = request.data.get("password") or ""
        email = (request.data.get("email") or "").strip()
        first_name = (request.data.get("first_name") or "").strip()
        last_name = (request.data.get("last_name") or "").strip()

        if not username or not password:
            return Response({"detail": "Укажите имя пользователя и пароль."}, status=status.HTTP_400_BAD_REQUEST)
        if len(password) < 8:
            return Response({"detail": "Пароль должен содержать минимум 8 символов."}, status=status.HTTP_400_BAD_REQUEST)
        if User.objects.filter(username__iexact=username).exists():
            return Response(
                {"detail": "Пользователь с таким именем уже существует."}, status=status.HTTP_400_BAD_REQUEST
            )

        user = User.objects.create_user(
            username=username, password=password, email=email, first_name=first_name, last_name=last_name
        )
        return Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)


class UserViewSet(viewsets.ReadOnlyModelViewSet):
    """Список игроков (для добавления в состав команды)."""

    serializer_class = UserSerializer
    pagination_class = None

    def get_queryset(self):
        qs = User.objects.filter(is_active=True).order_by("username")
        search = self.request.query_params.get("search")
        if search:
            qs = qs.filter(
                Q(username__icontains=search) | Q(first_name__icontains=search) | Q(last_name__icontains=search)
            )
        return qs


# ---------------------------------------------------------------------------
# Команды
# ---------------------------------------------------------------------------


class TeamViewSet(viewsets.ModelViewSet):
    """Команды: создание, состав, редактирование капитаном."""

    queryset = Team.objects.select_related("captain").prefetch_related("memberships__user").all()
    serializer_class = TeamSerializer

    def get_permissions(self):
        if self.action in {"update", "partial_update", "destroy", "add_member", "remove_member"}:
            return [IsCaptainOrOrganizer()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = super().get_queryset()
        params = self.request.query_params
        search = params.get("search")
        if search:
            qs = qs.filter(
                Q(name__icontains=search) | Q(tag__icontains=search) | Q(captain__username__icontains=search)
            )
        if params.get("my") in {"1", "true"}:
            qs = qs.filter(Q(captain=self.request.user) | Q(memberships__user=self.request.user)).distinct()
        return qs

    def destroy(self, request, *args, **kwargs):
        team = self.get_object()
        if team.registrations.filter(
            status__in=[Registration.Status.PENDING, Registration.Status.APPROVED]
        ).exists():
            return Response(
                {"detail": "Нельзя удалить команду: есть активные заявки на турниры."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        team.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=["get"], url_path="mine")
    def mine(self, request):
        """Команды, в которых пользователь состоит (включая капитанство)."""
        qs = (
            self.get_queryset()
            .filter(Q(captain=request.user) | Q(memberships__user=request.user))
            .distinct()
        )
        return Response(TeamSerializer(qs, many=True, context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="members")
    def add_member(self, request, pk=None):
        team = self.get_object()
        username = (request.data.get("username") or "").strip()
        user_id = request.data.get("user_id")
        in_game_name = (request.data.get("in_game_name") or "").strip()

        member_user = None
        if user_id:
            member_user = User.objects.filter(pk=user_id, is_active=True).first()
        elif username:
            member_user = User.objects.filter(username__iexact=username, is_active=True).first()
        if member_user is None:
            return Response({"detail": "Игрок с таким логином не найден."}, status=status.HTTP_404_NOT_FOUND)
        if team.memberships.filter(user=member_user).exists():
            return Response({"detail": "Этот игрок уже в составе команды."}, status=status.HTTP_400_BAD_REQUEST)

        TeamMember.objects.create(
            team=team,
            user=member_user,
            in_game_name=(in_game_name or member_user.username)[:60],
            role=TeamMember.Role.PLAYER,
        )
        team = self.get_queryset().get(pk=team.pk)
        return Response(
            TeamSerializer(team, context={"request": request}).data, status=status.HTTP_201_CREATED
        )

    @action(detail=True, methods=["delete"], url_path=r"members/(?P<user_id>\d+)")
    def remove_member(self, request, pk=None, user_id=None):
        team = self.get_object()
        membership = team.memberships.filter(user_id=user_id).first()
        if membership is None:
            return Response({"detail": "Игрок не найден в составе команды."}, status=status.HTTP_404_NOT_FOUND)
        if membership.user_id == team.captain_id:
            return Response(
                {"detail": "Нельзя исключить капитана команды."}, status=status.HTTP_400_BAD_REQUEST
            )
        membership.delete()
        team = self.get_queryset().get(pk=team.pk)
        return Response(TeamSerializer(team, context={"request": request}).data)


# ---------------------------------------------------------------------------
# Заявки на участие
# ---------------------------------------------------------------------------


class RegistrationViewSet(viewsets.ReadOnlyModelViewSet):
    """Заявки на участие: модерация организатором, отзыв участником, посев."""

    serializer_class = RegistrationSerializer

    def get_permissions(self):
        if self.action in {"approve", "reject", "partial_update", "update"}:
            return [IsOrganizer()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = Registration.objects.select_related(
            "tournament", "team__captain", "player", "reviewed_by"
        ).all()
        user = self.request.user
        if not is_organizer(user):
            # Одобренные участники видны всем, остальные заявки — только свои (капитан команды / игрок)
            qs = qs.filter(Q(status=Registration.Status.APPROVED) | Q(player=user) | Q(team__captain=user))

        params = self.request.query_params
        tournament = params.get("tournament")
        if tournament:
            qs = qs.filter(tournament_id=tournament)
        status_value = params.get("status")
        if status_value:
            qs = qs.filter(status=status_value)
        if params.get("mine") in {"1", "true"}:
            qs = qs.filter(Q(player=user) | Q(team__captain=user))
        return qs

    def _serialize(self, registration):
        registration = self.get_queryset().get(pk=registration.pk)
        return RegistrationSerializer(registration, context={"request": self.request}).data

    @action(detail=True, methods=["post"], url_path="approve")
    def approve(self, request, pk=None):
        registration = self.get_object()
        try:
            services.approve_registration(registration, request.user)
        except ValidationError as exc:
            return Response(exc.detail, status=status.HTTP_400_BAD_REQUEST)
        return Response(self._serialize(registration))

    @action(detail=True, methods=["post"], url_path="reject")
    def reject(self, request, pk=None):
        registration = self.get_object()
        try:
            services.reject_registration(registration, request.user, request.data.get("admin_comment", ""))
        except ValidationError as exc:
            return Response(exc.detail, status=status.HTTP_400_BAD_REQUEST)
        return Response(self._serialize(registration))

    @action(detail=True, methods=["post"], url_path="withdraw")
    def withdraw(self, request, pk=None):
        registration = self.get_object()
        if not (is_organizer(request.user) or registration.is_managed_by(request.user)):
            return Response(
                {"detail": "Отозвать заявку может только участник (капитан команды) или организатор."},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            services.withdraw_registration(registration, request.user)
        except ValidationError as exc:
            return Response(exc.detail, status=status.HTTP_400_BAD_REQUEST)
        return Response(self._serialize(registration))

    def partial_update(self, request, pk=None):
        registration = self.get_object()
        serializer = RegistrationUpdateSerializer(registration, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(self._serialize(registration))


# ---------------------------------------------------------------------------
# Турниры
# ---------------------------------------------------------------------------


class TournamentViewSet(viewsets.ModelViewSet):
    """Турниры: создание организатором, регистрация, запуск сетки, статистика."""

    serializer_class = TournamentSerializer

    def get_permissions(self):
        if self.action in {
            "create",
            "update",
            "partial_update",
            "destroy",
            "start",
            "complete",
            "cancel",
            "reset_bracket",
            "stats",
        }:
            return [IsOrganizer()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = (
            Tournament.objects.select_related("created_by", "champion__team", "champion__player")
            .annotate(
                _approved_count=Count(
                    "registrations",
                    filter=Q(registrations__status=Registration.Status.APPROVED),
                    distinct=True,
                ),
                _pending_count=Count(
                    "registrations",
                    filter=Q(registrations__status=Registration.Status.PENDING),
                    distinct=True,
                ),
                _matches_count=Count("matches", distinct=True),
                _finished_matches_count=Count(
                    "matches", filter=Q(matches__status=Match.Status.FINISHED), distinct=True
                ),
            )
        )
        if not is_organizer(self.request.user):
            # Черновики видит только организатор
            qs = qs.exclude(status=Tournament.Status.DRAFT)
        params = self.request.query_params
        for field in ("status", "format", "participant_type", "game"):
            value = params.get(field)
            if value:
                qs = qs.filter(**{field: value})
        search = params.get("search")
        if search:
            qs = qs.filter(Q(title__icontains=search) | Q(description__icontains=search))
        ordering = params.get("ordering")
        if ordering in {"created_at", "-created_at", "starts_at", "-starts_at", "title", "-title", "prize_pool", "-prize_pool"}:
            qs = qs.order_by(ordering, "-id")
        return qs

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def _fresh(self, tournament):
        return self.get_queryset().get(pk=tournament.pk)

    def _detail(self, tournament):
        return Response(TournamentSerializer(self._fresh(tournament), context={"request": self.request}).data)

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        if instance.status not in {Tournament.Status.DRAFT, Tournament.Status.REGISTRATION}:
            return Response(
                {"detail": "Редактировать турнир можно только до его начала."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        return super().update(request, *args, **kwargs)

    @action(detail=True, methods=["post"], url_path="register")
    def register(self, request, pk=None):
        """Регистрация команды (капитан) или игрока (для личных турниров)."""
        tournament = self.get_object()
        try:
            registration, created = services.register_participant(
                tournament,
                request.user,
                team_id=request.data.get("team_id") or request.data.get("team"),
                comment=request.data.get("comment", ""),
            )
        except ValidationError as exc:
            return Response(exc.detail, status=status.HTTP_400_BAD_REQUEST)
        data = self._registration_data(registration)
        return Response(data, status=status.HTTP_201_CREATED)

    def _registration_data(self, registration):
        registration = (
            Registration.objects.select_related("tournament", "team__captain", "player", "reviewed_by")
            .get(pk=registration.pk)
        )
        return RegistrationSerializer(registration, context={"request": self.request}).data

    @action(detail=True, methods=["post"], url_path="start")
    def start(self, request, pk=None):
        """Старт турнира и автоматическое построение сетки/календаря."""
        tournament = self.get_object()
        try:
            services.generate_bracket(tournament)
        except ValidationError as exc:
            return Response(exc.detail, status=status.HTTP_400_BAD_REQUEST)
        return self._detail(tournament)

    @action(detail=True, methods=["post"], url_path="reset-bracket")
    def reset_bracket(self, request, pk=None):
        """Сброс сетки: турнир возвращается к этапу регистрации."""
        tournament = self.get_object()
        try:
            services.reset_bracket(tournament)
        except ValidationError as exc:
            return Response(exc.detail, status=status.HTTP_400_BAD_REQUEST)
        return self._detail(tournament)

    @action(detail=True, methods=["post"], url_path="complete")
    def complete(self, request, pk=None):
        """Досрочное завершение турнира, если все матчи уже сыграны."""
        tournament = self.get_object()
        if tournament.status != Tournament.Status.ONGOING:
            return Response({"detail": "Завершить можно только идущий турнир."}, status=status.HTTP_400_BAD_REQUEST)
        unfinished = tournament.matches.exclude(status__in=[Match.Status.FINISHED, Match.Status.BYE]).exists()
        if unfinished:
            return Response(
                {"detail": "Нельзя завершить турнир: есть незавершённые матчи."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        with transaction.atomic():
            if tournament.format == Tournament.Format.ROUND_ROBIN and not tournament.champion_id:
                rows = services.compute_standings(tournament)
                tournament.champion = rows[0]["registration"] if rows else None
            tournament.status = Tournament.Status.COMPLETED
            tournament.save(update_fields=["status", "champion", "updated_at"])
        return self._detail(tournament)

    @action(detail=True, methods=["post"], url_path="cancel")
    def cancel(self, request, pk=None):
        tournament = self.get_object()
        if tournament.status not in {
            Tournament.Status.DRAFT,
            Tournament.Status.REGISTRATION,
            Tournament.Status.ONGOING,
        }:
            return Response({"detail": "Этот турнир уже нельзя отменить."}, status=status.HTTP_400_BAD_REQUEST)
        tournament.status = Tournament.Status.CANCELLED
        tournament.champion = None
        tournament.save(update_fields=["status", "champion", "updated_at"])
        return self._detail(tournament)

    @action(detail=True, methods=["get"], url_path="bracket")
    def bracket(self, request, pk=None):
        """Сетка плей-офф или календарь круговой системы, сгруппированные по раундам."""
        tournament = self.get_object()
        matches = list(
            tournament.matches.select_related(
                "participant1__team",
                "participant1__player",
                "participant2__team",
                "participant2__player",
                "winner__team",
                "winner__player",
                "reported_by",
            ).order_by("round_number", "position", "id")
        )
        grouped = {}
        for match in matches:
            grouped.setdefault(match.round_number, []).append(match)
        round_numbers = sorted(grouped)
        total_rounds = max(round_numbers) if round_numbers else 0
        rounds = []
        for number in round_numbers:
            rounds.append(
                {
                    "round_number": number,
                    "title": services.round_title(tournament.format, number, total_rounds),
                    "matches": MatchSerializer(grouped[number], many=True, context={"request": request}).data,
                }
            )
        return Response(
            {
                "format": tournament.format,
                "status": tournament.status,
                "total_rounds": total_rounds,
                "champion": RegistrationBriefSerializer(tournament.champion).data
                if tournament.champion_id
                else None,
                "rounds": rounds,
            }
        )

    @action(detail=True, methods=["get"], url_path="standings")
    def standings(self, request, pk=None):
        """Турнирная таблица (только для круговой системы)."""
        tournament = self.get_object()
        if tournament.format != Tournament.Format.ROUND_ROBIN:
            return Response({"format": tournament.format, "rows": []})
        rows = services.compute_standings(tournament)
        data = [
            {
                "place": row["place"],
                "registration": RegistrationBriefSerializer(row["registration"]).data,
                "played": row["played"],
                "wins": row["wins"],
                "losses": row["losses"],
                "score_for": row["score_for"],
                "score_against": row["score_against"],
                "diff": row["diff"],
                "points": row["points"],
            }
            for row in rows
        ]
        return Response({"format": tournament.format, "rows": data})

    @action(detail=False, methods=["get"], url_path="stats", permission_classes=[IsOrganizer])
    def stats(self, request):
        """Сводка для дашборда организатора."""
        tournaments = Tournament.objects.all()
        pending_qs = Registration.objects.filter(
            status=Registration.Status.PENDING, tournament__status=Tournament.Status.REGISTRATION
        ).select_related("tournament", "team__captain", "player", "reviewed_by")
        pending_count = pending_qs.count()
        pending = pending_qs.order_by("created_at", "id")[:20]
        upcoming = (
            Tournament.objects.select_related("created_by", "champion__team", "champion__player")
            .filter(status__in=[Tournament.Status.REGISTRATION, Tournament.Status.ONGOING])
            .order_by("starts_at", "-created_at")[:10]
        )
        data = {
            "tournaments_total": tournaments.count(),
            "registration": tournaments.filter(status=Tournament.Status.REGISTRATION).count(),
            "ongoing": tournaments.filter(status=Tournament.Status.ONGOING).count(),
            "completed": tournaments.filter(status=Tournament.Status.COMPLETED).count(),
            "teams": Team.objects.count(),
            "pending_registrations": pending_count,
            "matches_total": Match.objects.count(),
            "matches_finished": Match.objects.filter(status=Match.Status.FINISHED).count(),
            "pending": RegistrationSerializer(pending, many=True, context={"request": request}).data,
            "tournaments": TournamentSerializer(upcoming, many=True, context={"request": request}).data,
        }
        return Response(data)


# ---------------------------------------------------------------------------
# Матчи и результаты
# ---------------------------------------------------------------------------


class MatchViewSet(viewsets.ReadOnlyModelViewSet):
    """Матчи: просмотр, время проведения, старт, фиксация и сброс результата."""

    serializer_class = MatchSerializer

    def get_permissions(self):
        if self.action in {"partial_update", "reset"}:
            return [IsOrganizer()]
        return [permissions.IsAuthenticated()]

    def get_queryset(self):
        qs = Match.objects.select_related(
            "participant1__team",
            "participant1__player",
            "participant2__team",
            "participant2__player",
            "winner__team",
            "winner__player",
            "reported_by",
        ).all()
        params = self.request.query_params
        tournament = params.get("tournament")
        if tournament:
            qs = qs.filter(tournament_id=tournament)
        status_value = params.get("status")
        if status_value:
            qs = qs.filter(status=status_value)
        return qs.order_by("round_number", "position", "id")

    def _fresh(self, match):
        return self.get_queryset().get(pk=match.pk)

    def partial_update(self, request, pk=None):
        match = self.get_object()
        if match.status in {Match.Status.FINISHED, Match.Status.BYE}:
            return Response(
                {"detail": "Нельзя менять расписание завершённого матча или прохода без игры."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        serializer = MatchUpdateSerializer(match, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(MatchSerializer(self._fresh(match), context={"request": request}).data)

    def _check_participant(self, request, match):
        if services.can_manage_match(match, request.user):
            return None
        return Response(
            {"detail": "Только организатор или участник этого матча может выполнить действие."},
            status=status.HTTP_403_FORBIDDEN,
        )

    @action(detail=True, methods=["post"], url_path="start")
    def start(self, request, pk=None):
        match = self.get_object()
        denied = self._check_participant(request, match)
        if denied:
            return denied
        if match.status != Match.Status.SCHEDULED:
            return Response(
                {"detail": "Начать можно только запланированный матч."}, status=status.HTTP_400_BAD_REQUEST
            )
        if not (match.participant1_id and match.participant2_id):
            return Response(
                {"detail": "Участники матча ещё не определены."}, status=status.HTTP_400_BAD_REQUEST
            )
        match.status = Match.Status.LIVE
        match.save(update_fields=["status", "updated_at"])
        return Response(MatchSerializer(self._fresh(match), context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="report")
    def report(self, request, pk=None):
        match = self.get_object()
        denied = self._check_participant(request, match)
        if denied:
            return denied
        try:
            services.report_result(match, request.data.get("score1"), request.data.get("score2"), request.user)
        except ValidationError as exc:
            return Response(exc.detail, status=status.HTTP_400_BAD_REQUEST)
        return Response(MatchSerializer(self._fresh(match), context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="reset")
    def reset(self, request, pk=None):
        match = self.get_object()
        try:
            services.reset_result(match, request.user)
        except ValidationError as exc:
            return Response(exc.detail, status=status.HTTP_400_BAD_REQUEST)
        return Response(MatchSerializer(self._fresh(match), context={"request": request}).data)
