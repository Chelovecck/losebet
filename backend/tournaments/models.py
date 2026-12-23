from django.contrib.auth.models import User
from django.db import models
from django.db.models import Q


class Team(models.Model):
    """Команда участников турнира."""

    name = models.CharField("Название", max_length=80, unique=True)
    tag = models.CharField("Тег", max_length=12, unique=True)
    captain = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="captained_teams",
        verbose_name="Капитан",
    )
    description = models.TextField("Описание", blank=True, default="")
    created_at = models.DateTimeField("Создана", auto_now_add=True)

    class Meta:
        verbose_name = "Команда"
        verbose_name_plural = "Команды"
        ordering = ["name"]

    def __str__(self):
        return f"[{self.tag}] {self.name}"


class TeamMember(models.Model):
    """Игрок в составе команды."""

    class Role(models.TextChoices):
        CAPTAIN = "captain", "Капитан"
        PLAYER = "player", "Игрок"

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="memberships", verbose_name="Команда")
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="team_memberships", verbose_name="Игрок")
    in_game_name = models.CharField("Игровой ник", max_length=60)
    role = models.CharField("Роль", max_length=16, choices=Role.choices, default=Role.PLAYER)
    joined_at = models.DateTimeField("Вступил", auto_now_add=True)

    class Meta:
        verbose_name = "Игрок команды"
        verbose_name_plural = "Состав команд"
        ordering = ["role", "joined_at", "id"]
        constraints = [
            models.UniqueConstraint(fields=["team", "user"], name="uniq_team_member"),
        ]

    def __str__(self):
        return f"{self.in_game_name} ({self.team.tag})"


class Tournament(models.Model):
    """Киберспортивный турнир."""

    class Game(models.TextChoices):
        CS2 = "cs2", "Counter-Strike 2"
        DOTA2 = "dota2", "Dota 2"
        VALORANT = "valorant", "VALORANT"
        FC = "fc", "EA Sports FC"
        BRAWL = "brawl", "Brawl Stars"
        OTHER = "other", "Другая игра"

    class Format(models.TextChoices):
        SINGLE_ELIMINATION = "single_elimination", "Олимпийская (плей-офф)"
        ROUND_ROBIN = "round_robin", "Круговая"

    class ParticipantType(models.TextChoices):
        TEAM = "team", "Команды"
        SOLO = "solo", "Отдельные игроки"

    class Status(models.TextChoices):
        DRAFT = "draft", "Черновик"
        REGISTRATION = "registration", "Регистрация"
        ONGOING = "ongoing", "Идёт"
        COMPLETED = "completed", "Завершён"
        CANCELLED = "cancelled", "Отменён"

    title = models.CharField("Название", max_length=140)
    game = models.CharField("Дисциплина", max_length=20, choices=Game.choices, default=Game.CS2)
    format = models.CharField("Формат сетки", max_length=24, choices=Format.choices, default=Format.SINGLE_ELIMINATION)
    participant_type = models.CharField(
        "Тип участников", max_length=12, choices=ParticipantType.choices, default=ParticipantType.TEAM
    )
    status = models.CharField("Статус", max_length=16, choices=Status.choices, default=Status.REGISTRATION)
    description = models.TextField("Описание", blank=True, default="")
    rules = models.TextField("Правила", blank=True, default="")
    prize_pool = models.PositiveIntegerField("Призовой фонд, ₽", default=0)
    max_participants = models.PositiveSmallIntegerField("Максимум участников", default=8)
    registration_deadline = models.DateTimeField("Дедлайн регистрации", null=True, blank=True)
    starts_at = models.DateTimeField("Дата начала", null=True, blank=True)

    champion = models.ForeignKey(
        "Registration",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="champion_tournaments",
        verbose_name="Победитель",
    )
    created_by = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="organized_tournaments",
        verbose_name="Организатор",
    )
    created_at = models.DateTimeField("Создан", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлён", auto_now=True)

    class Meta:
        verbose_name = "Турнир"
        verbose_name_plural = "Турниры"
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return self.title


class Registration(models.Model):
    """Заявка на участие в турнире: команда (для командных) или игрок (для личных)."""

    class Status(models.TextChoices):
        PENDING = "pending", "На рассмотрении"
        APPROVED = "approved", "Подтверждена"
        REJECTED = "rejected", "Отклонена"
        WITHDRAWN = "withdrawn", "Отозвана"

    tournament = models.ForeignKey(
        Tournament, on_delete=models.CASCADE, related_name="registrations", verbose_name="Турнир"
    )
    team = models.ForeignKey(
        Team, on_delete=models.CASCADE, null=True, blank=True, related_name="registrations", verbose_name="Команда"
    )
    player = models.ForeignKey(
        User, on_delete=models.CASCADE, null=True, blank=True, related_name="registrations", verbose_name="Игрок"
    )
    status = models.CharField("Статус", max_length=16, choices=Status.choices, default=Status.PENDING)
    seed = models.PositiveSmallIntegerField("Посев", null=True, blank=True)
    comment = models.TextField("Комментарий участника", blank=True, default="")
    admin_comment = models.TextField("Комментарий организатора", blank=True, default="")
    created_at = models.DateTimeField("Создана", auto_now_add=True)
    reviewed_at = models.DateTimeField("Рассмотрена", null=True, blank=True)
    reviewed_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_registrations",
        verbose_name="Рассмотрел",
    )

    class Meta:
        verbose_name = "Заявка на участие"
        verbose_name_plural = "Заявки на участие"
        ordering = ["created_at", "id"]
        constraints = [
            models.UniqueConstraint(
                fields=["tournament", "team"],
                condition=Q(team__isnull=False),
                name="uniq_registration_team",
            ),
            models.UniqueConstraint(
                fields=["tournament", "player"],
                condition=Q(player__isnull=False),
                name="uniq_registration_player",
            ),
            models.CheckConstraint(
                condition=(
                    Q(team__isnull=False, player__isnull=True) | Q(team__isnull=True, player__isnull=False)
                ),
                name="registration_exactly_one_participant",
            ),
        ]

    def __str__(self):
        return f"{self.display_name} → {self.tournament.title} ({self.get_status_display()})"

    @property
    def kind(self):
        return "team" if self.team_id else "player"

    @property
    def display_name(self):
        if self.team_id:
            return self.team.name
        if self.player_id:
            # В личных турнирах основной идентификатор — никнейм игрока
            return self.player.username
        return "—"

    @property
    def short_name(self):
        if self.team_id:
            return self.team.tag
        if self.player_id:
            return self.player.get_full_name() or self.player.username
        return "—"

    def is_managed_by(self, user):
        """Капитан команды или сам игрок."""
        if not user or not user.is_authenticated:
            return False
        if self.player_id and self.player_id == user.id:
            return True
        return bool(self.team_id and self.team.captain_id == user.id)


class Match(models.Model):
    """Матч сетки (плей-офф) или календаря (круговая система)."""

    class Status(models.TextChoices):
        SCHEDULED = "scheduled", "Запланирован"
        LIVE = "live", "В эфире"
        FINISHED = "finished", "Завершён"
        BYE = "bye", "Проход без игры"

    tournament = models.ForeignKey(
        Tournament, on_delete=models.CASCADE, related_name="matches", verbose_name="Турнир"
    )
    round_number = models.PositiveSmallIntegerField("Раунд / тур")
    position = models.PositiveSmallIntegerField("Позиция в раунде", default=1)

    participant1 = models.ForeignKey(
        Registration,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="matches_as_first",
        verbose_name="Участник 1",
    )
    participant2 = models.ForeignKey(
        Registration,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="matches_as_second",
        verbose_name="Участник 2",
    )
    score1 = models.PositiveSmallIntegerField("Счёт 1", null=True, blank=True)
    score2 = models.PositiveSmallIntegerField("Счёт 2", null=True, blank=True)
    winner = models.ForeignKey(
        Registration,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="matches_won",
        verbose_name="Победитель",
    )
    status = models.CharField("Статус", max_length=12, choices=Status.choices, default=Status.SCHEDULED)

    scheduled_at = models.DateTimeField("Время матча", null=True, blank=True)
    finished_at = models.DateTimeField("Завершён", null=True, blank=True)
    reported_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reported_matches",
        verbose_name="Зафиксировал результат",
    )

    next_match = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="feeders",
        verbose_name="Следующий матч",
    )
    next_slot = models.PositiveSmallIntegerField("Слот в следующем матче", null=True, blank=True)

    created_at = models.DateTimeField("Создан", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлён", auto_now=True)

    class Meta:
        verbose_name = "Матч"
        verbose_name_plural = "Матчи"
        ordering = ["round_number", "position", "id"]
        indexes = [models.Index(fields=["tournament", "round_number", "position"])]

    def __str__(self):
        return f"{self.tournament.title}: раунд {self.round_number}, матч {self.position}"
