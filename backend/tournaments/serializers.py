import re

from django.contrib.auth.models import User
from rest_framework import serializers

from .models import Match, Registration, Team, TeamMember, Tournament
from .permissions import is_organizer


# ---------------------------------------------------------------------------
# Пользователи
# ---------------------------------------------------------------------------


class UserSerializer(serializers.ModelSerializer):
    full_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = User
        fields = ["id", "username", "email", "first_name", "last_name", "full_name", "is_staff", "is_superuser"]
        read_only_fields = ["id", "is_staff", "is_superuser"]

    def get_full_name(self, obj):
        return obj.get_full_name() or obj.username


# ---------------------------------------------------------------------------
# Команды
# ---------------------------------------------------------------------------


class TeamMemberSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    role_display = serializers.CharField(source="get_role_display", read_only=True)

    class Meta:
        model = TeamMember
        fields = ["id", "user", "in_game_name", "role", "role_display", "joined_at"]


class TeamBriefSerializer(serializers.ModelSerializer):
    captain_name = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Team
        fields = ["id", "name", "tag", "captain_name"]

    def get_captain_name(self, obj):
        return obj.captain.get_full_name() or obj.captain.username


class TeamSerializer(serializers.ModelSerializer):
    captain = UserSerializer(read_only=True)
    members = TeamMemberSerializer(source="memberships", many=True, read_only=True)
    members_count = serializers.SerializerMethodField(read_only=True)
    is_member = serializers.SerializerMethodField(read_only=True)
    can_manage = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Team
        fields = [
            "id",
            "name",
            "tag",
            "description",
            "captain",
            "members",
            "members_count",
            "is_member",
            "can_manage",
            "created_at",
        ]
        read_only_fields = ["id", "captain", "created_at"]

    def validate_name(self, value):
        value = (value or "").strip()
        if len(value) < 2:
            raise serializers.ValidationError("Название команды должно содержать минимум 2 символа.")
        qs = Team.objects.filter(name__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Команда с таким названием уже существует.")
        return value

    def validate_tag(self, value):
        value = (value or "").strip().upper()
        if len(value) < 2:
            raise serializers.ValidationError("Тег команды должен содержать минимум 2 символа.")
        if not re.fullmatch(r"[A-Z0-9_\-]+", value):
            raise serializers.ValidationError("Тег может содержать только латинские буквы, цифры, дефис и подчёркивание.")
        qs = Team.objects.filter(tag__iexact=value)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Команда с таким тегом уже существует.")
        return value

    def create(self, validated_data):
        user = self.context["request"].user
        team = Team.objects.create(captain=user, **validated_data)
        TeamMember.objects.create(
            team=team,
            user=user,
            role=TeamMember.Role.CAPTAIN,
            in_game_name=user.username,
        )
        return team

    def get_members_count(self, obj):
        return len(obj.memberships.all())

    def get_is_member(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        if obj.captain_id == request.user.id:
            return True
        return any(membership.user_id == request.user.id for membership in obj.memberships.all())

    def get_can_manage(self, obj):
        request = self.context.get("request")
        if not request:
            return False
        return is_organizer(request.user) or obj.captain_id == request.user.id


# ---------------------------------------------------------------------------
# Турниры
# ---------------------------------------------------------------------------


class RegistrationBriefSerializer(serializers.ModelSerializer):
    """Краткие данные участника для сетки, таблицы и матчей."""

    kind = serializers.CharField(read_only=True)
    display_name = serializers.CharField(read_only=True)
    short_name = serializers.CharField(read_only=True)

    class Meta:
        model = Registration
        fields = ["id", "kind", "display_name", "short_name", "seed"]


class TournamentBriefSerializer(serializers.ModelSerializer):
    game_display = serializers.CharField(source="get_game_display", read_only=True)
    format_display = serializers.CharField(source="get_format_display", read_only=True)
    participant_type_display = serializers.CharField(source="get_participant_type_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Tournament
        fields = [
            "id",
            "title",
            "game",
            "game_display",
            "format",
            "format_display",
            "participant_type",
            "participant_type_display",
            "status",
            "status_display",
            "starts_at",
            "registration_deadline",
            "max_participants",
            "prize_pool",
        ]


class TournamentSerializer(serializers.ModelSerializer):
    created_by = UserSerializer(read_only=True)
    champion = RegistrationBriefSerializer(read_only=True)
    status = serializers.ChoiceField(
        choices=[
            (Tournament.Status.DRAFT, "Черновик"),
            (Tournament.Status.REGISTRATION, "Регистрация"),
        ],
        default=Tournament.Status.REGISTRATION,
        required=False,
    )
    game_display = serializers.CharField(source="get_game_display", read_only=True)
    format_display = serializers.CharField(source="get_format_display", read_only=True)
    participant_type_display = serializers.CharField(source="get_participant_type_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    approved_count = serializers.SerializerMethodField(read_only=True)
    pending_count = serializers.SerializerMethodField(read_only=True)
    matches_count = serializers.SerializerMethodField(read_only=True)
    finished_matches_count = serializers.SerializerMethodField(read_only=True)
    can_edit = serializers.SerializerMethodField(read_only=True)
    can_manage = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Tournament
        fields = [
            "id",
            "title",
            "game",
            "game_display",
            "format",
            "format_display",
            "participant_type",
            "participant_type_display",
            "status",
            "status_display",
            "description",
            "rules",
            "prize_pool",
            "max_participants",
            "registration_deadline",
            "starts_at",
            "champion",
            "created_by",
            "created_at",
            "updated_at",
            "approved_count",
            "pending_count",
            "matches_count",
            "finished_matches_count",
            "can_edit",
            "can_manage",
        ]
        read_only_fields = ["id", "champion", "created_by", "created_at", "updated_at"]

    def validate_max_participants(self, value):
        if value < 2:
            raise serializers.ValidationError("Минимум 2 участника.")
        if value > 64:
            raise serializers.ValidationError("Максимум 64 участника.")
        return value

    def validate(self, attrs):
        instance = self.instance
        deadline = attrs.get("registration_deadline", getattr(instance, "registration_deadline", None))
        starts_at = attrs.get("starts_at", getattr(instance, "starts_at", None))
        if deadline and starts_at and deadline > starts_at:
            raise serializers.ValidationError(
                {"registration_deadline": "Дедлайн регистрации должен быть раньше даты начала турнира."}
            )
        if instance:
            new_type = attrs.get("participant_type", instance.participant_type)
            if new_type != instance.participant_type and instance.registrations.exists():
                raise serializers.ValidationError(
                    {"participant_type": "Нельзя сменить тип участников, когда уже есть заявки."}
                )
            new_format = attrs.get("format", instance.format)
            if new_format != instance.format and instance.matches.exists():
                raise serializers.ValidationError(
                    {"format": "Нельзя сменить формат, когда сетка уже сформирована."}
                )
        return attrs

    def _registration_count(self, obj, attr, status):
        value = getattr(obj, attr, None)
        if value is not None:
            return value
        return obj.registrations.filter(status=status).count()

    def get_approved_count(self, obj):
        return self._registration_count(obj, "_approved_count", Registration.Status.APPROVED)

    def get_pending_count(self, obj):
        return self._registration_count(obj, "_pending_count", Registration.Status.PENDING)

    def get_matches_count(self, obj):
        value = getattr(obj, "_matches_count", None)
        if value is not None:
            return value
        return obj.matches.count()

    def get_finished_matches_count(self, obj):
        value = getattr(obj, "_finished_matches_count", None)
        if value is not None:
            return value
        return obj.matches.filter(status=Match.Status.FINISHED).count()

    def get_can_edit(self, obj):
        request = self.context.get("request")
        if not request or not is_organizer(request.user):
            return False
        return obj.status in {Tournament.Status.DRAFT, Tournament.Status.REGISTRATION}

    def get_can_manage(self, obj):
        request = self.context.get("request")
        return bool(request and is_organizer(request.user))


class RegistrationSerializer(serializers.ModelSerializer):
    tournament = TournamentBriefSerializer(read_only=True)
    team = TeamBriefSerializer(read_only=True)
    player = UserSerializer(read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    kind = serializers.CharField(read_only=True)
    display_name = serializers.CharField(read_only=True)
    short_name = serializers.CharField(read_only=True)
    reviewed_by = UserSerializer(read_only=True)
    can_withdraw = serializers.SerializerMethodField(read_only=True)
    can_moderate = serializers.SerializerMethodField(read_only=True)
    is_mine = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Registration
        fields = [
            "id",
            "tournament",
            "team",
            "player",
            "kind",
            "display_name",
            "short_name",
            "status",
            "status_display",
            "seed",
            "comment",
            "admin_comment",
            "created_at",
            "reviewed_at",
            "reviewed_by",
            "can_withdraw",
            "can_moderate",
            "is_mine",
        ]

    def _user(self):
        request = self.context.get("request")
        return request.user if request else None

    def get_can_withdraw(self, obj):
        user = self._user()
        if not user or not user.is_authenticated:
            return False
        if obj.tournament.status != Tournament.Status.REGISTRATION:
            return False
        if obj.status not in {Registration.Status.PENDING, Registration.Status.APPROVED}:
            return False
        return is_organizer(user) or obj.is_managed_by(user)

    def get_can_moderate(self, obj):
        user = self._user()
        return bool(
            user
            and is_organizer(user)
            and obj.status == Registration.Status.PENDING
            and obj.tournament.status == Tournament.Status.REGISTRATION
        )

    def get_is_mine(self, obj):
        user = self._user()
        return bool(user and obj.is_managed_by(user))


class RegistrationUpdateSerializer(serializers.ModelSerializer):
    """Изменение посева и комментария организатором."""

    class Meta:
        model = Registration
        fields = ["seed", "admin_comment"]

    def validate_seed(self, value):
        if value is None:
            return value
        if value < 1 or value > 999:
            raise serializers.ValidationError("Посев должен быть числом от 1 до 999.")
        qs = (
            Registration.objects.filter(tournament=self.instance.tournament, seed=value)
            .exclude(pk=self.instance.pk)
            .exclude(status=Registration.Status.WITHDRAWN)
        )
        if qs.exists():
            raise serializers.ValidationError("Этот номер посева уже занят другим участником.")
        return value


# ---------------------------------------------------------------------------
# Матчи
# ---------------------------------------------------------------------------


class MatchSerializer(serializers.ModelSerializer):
    participant1 = RegistrationBriefSerializer(read_only=True)
    participant2 = RegistrationBriefSerializer(read_only=True)
    winner = RegistrationBriefSerializer(read_only=True)
    winner_id = serializers.IntegerField(read_only=True, allow_null=True)
    next_match = serializers.IntegerField(source="next_match_id", read_only=True, allow_null=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    reported_by = UserSerializer(read_only=True)
    can_report = serializers.SerializerMethodField(read_only=True)
    can_reset = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = Match
        fields = [
            "id",
            "tournament",
            "round_number",
            "position",
            "status",
            "status_display",
            "participant1",
            "participant2",
            "score1",
            "score2",
            "winner",
            "winner_id",
            "scheduled_at",
            "finished_at",
            "reported_by",
            "next_match",
            "next_slot",
            "can_report",
            "can_reset",
        ]

    def get_can_report(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        if obj.status not in {Match.Status.SCHEDULED, Match.Status.LIVE}:
            return False
        if not (obj.participant1_id and obj.participant2_id):
            return False
        user = request.user
        if is_organizer(user):
            return True
        return any(reg is not None and reg.is_managed_by(user) for reg in (obj.participant1, obj.participant2))

    def get_can_reset(self, obj):
        request = self.context.get("request")
        if not request:
            return False
        return is_organizer(request.user) and obj.status == Match.Status.FINISHED


class MatchUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Match
        fields = ["scheduled_at"]
