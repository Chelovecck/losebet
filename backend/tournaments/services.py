"""Бизнес-логика модулей сетки, регистрации и результатов.

Здесь собраны операции, которые связывают три модуля:
* генерация сетки (олимпийская система и круговая) по подтверждённым заявкам;
* фиксация результата матча с автоматическим продвижением победителя;
* сброс результата и пересчёт таблицы/победителя.
"""

from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .models import Match, Registration, Team, Tournament


# ---------------------------------------------------------------------------
# Участники
# ---------------------------------------------------------------------------


def approved_participants(tournament):
    """Подтверждённые участники в порядке посева (сеяные — первыми, затем по дате заявки)."""
    regs = list(
        tournament.registrations.filter(status=Registration.Status.APPROVED).select_related("team", "player")
    )
    regs.sort(key=lambda r: (r.seed is None, r.seed if r.seed is not None else 0, r.created_at, r.id))
    return regs


def can_manage_match(match, user):
    """Организатор или участник матча (капитан команды / игрок)."""
    if not user or not user.is_authenticated:
        return False
    if user.is_staff or user.is_superuser:
        return True
    for reg in (match.participant1, match.participant2):
        if reg is not None and reg.is_managed_by(user):
            return True
    return False


# ---------------------------------------------------------------------------
# Генерация сетки
# ---------------------------------------------------------------------------


def _seed_order(size):
    """Порядок сеяных в сетке: 1 и 2 встречаются только в финале (1,8,4,5,2,7,3,6 для size=8)."""
    order = [1]
    while len(order) < size:
        total = len(order) * 2
        order = [x for seed in order for x in (seed, total + 1 - seed)]
    return order


def round_title(fmt, round_number, total_rounds):
    if fmt == Tournament.Format.ROUND_ROBIN:
        return f"Тур {round_number}"
    diff = total_rounds - round_number
    if diff <= 0:
        return "Финал"
    if diff == 1:
        return "1/2 финала"
    if diff == 2:
        return "1/4 финала"
    if diff == 3:
        return "1/8 финала"
    return f"Раунд {round_number}"


def _place_winner(match):
    """Переносит победителя матча в следующий матч сетки."""
    if not match.next_match_id or match.winner_id is None or match.next_slot not in (1, 2):
        return
    nxt = Match.objects.get(pk=match.next_match_id)
    field = "participant1" if match.next_slot == 1 else "participant2"
    if getattr(nxt, f"{field}_id") == match.winner_id:
        return
    setattr(nxt, field, match.winner)
    nxt.save(update_fields=[field, "updated_at"])


def _build_single_elimination(tournament, participants):
    """Олимпийская система: сетка на ближайшую степень двойки, нечётные — с проходами (bye)."""
    count = len(participants)
    size = 1
    rounds_count = 0
    while size < count:
        size *= 2
        rounds_count += 1

    order = _seed_order(size)
    slots = [participants[seed - 1] if seed <= count else None for seed in order]

    rounds = {}
    for round_number in range(1, rounds_count + 1):
        matches_count = size // (2**round_number)
        rounds[round_number] = [
            Match.objects.create(
                tournament=tournament,
                round_number=round_number,
                position=position,
                status=Match.Status.SCHEDULED,
            )
            for position in range(1, matches_count + 1)
        ]

    # Связываем раунды: победитель матча p попадает в следующий раунд на позицию ceil(p / 2)
    for round_number in range(1, rounds_count):
        for index, match in enumerate(rounds[round_number]):
            target = rounds[round_number + 1][index // 2]
            match.next_match = target
            match.next_slot = 1 if index % 2 == 0 else 2
            match.save(update_fields=["next_match", "next_slot", "updated_at"])

    # Первый раунд: распределяем участников и автоматически проводим проходы без игры
    now = timezone.now()
    for index, match in enumerate(rounds[1]):
        first = slots[2 * index]
        second = slots[2 * index + 1]
        match.participant1 = first
        match.participant2 = second
        if first is not None and second is not None:
            match.status = Match.Status.SCHEDULED
        else:
            match.status = Match.Status.BYE
            match.winner = first or second
            match.finished_at = now
        match.save()

    for match in rounds[1]:
        if match.status == Match.Status.BYE:
            _place_winner(match)


def _build_round_robin(tournament, participants):
    """Круговая система (метод круга): каждый участник играет с каждым по одному разу."""
    rotation = list(participants)
    if len(rotation) % 2:
        rotation.append(None)  # фиктивный участник, если число игроков нечётное
    total = len(rotation)

    for round_number in range(1, total):
        position = 0
        for index in range(total // 2):
            first = rotation[index]
            second = rotation[total - 1 - index]
            if first is not None and second is not None:
                position += 1
                Match.objects.create(
                    tournament=tournament,
                    round_number=round_number,
                    position=position,
                    participant1=first,
                    participant2=second,
                    status=Match.Status.SCHEDULED,
                )
        rotation = [rotation[0]] + [rotation[-1]] + rotation[1:-1]


@transaction.atomic
def generate_bracket(tournament):
    """Старт турнира: формирует сетку/календарь по подтверждённым заявкам."""
    if tournament.status == Tournament.Status.CANCELLED:
        raise ValidationError({"detail": "Турнир отменён."})
    if tournament.status in {Tournament.Status.ONGOING, Tournament.Status.COMPLETED}:
        raise ValidationError({"detail": "Турнир уже стартовал. Чтобы пересоздать сетку, сбросьте текущую."})
    if tournament.matches.exists():
        raise ValidationError({"detail": "Сетка уже сформирована."})

    participants = approved_participants(tournament)
    if len(participants) < 2:
        raise ValidationError({"detail": "Для старта нужно минимум 2 подтверждённых участника."})

    if tournament.format == Tournament.Format.SINGLE_ELIMINATION:
        _build_single_elimination(tournament, participants)
    else:
        _build_round_robin(tournament, participants)

    tournament.status = Tournament.Status.ONGOING
    tournament.champion = None
    tournament.save(update_fields=["status", "champion", "updated_at"])
    return tournament


@transaction.atomic
def reset_bracket(tournament):
    """Удаляет матчи и возвращает турнир на этап регистрации (состав участников сохраняется)."""
    if not tournament.matches.exists():
        raise ValidationError({"detail": "Сетка ещё не сформирована."})
    tournament.matches.all().delete()
    tournament.status = Tournament.Status.REGISTRATION
    tournament.champion = None
    tournament.save(update_fields=["status", "champion", "updated_at"])
    return tournament


# ---------------------------------------------------------------------------
# Результаты
# ---------------------------------------------------------------------------


def compute_standings(tournament):
    """Турнирная таблица для круговой системы. Победа — 3 очка, поражение — 0."""
    registrations = approved_participants(tournament)
    table = {
        reg.id: {
            "registration": reg,
            "played": 0,
            "wins": 0,
            "losses": 0,
            "score_for": 0,
            "score_against": 0,
            "diff": 0,
            "points": 0,
        }
        for reg in registrations
    }

    matches = tournament.matches.filter(status=Match.Status.FINISHED)
    for match in matches:
        first = table.get(match.participant1_id)
        second = table.get(match.participant2_id)
        if not first or not second or match.score1 is None or match.score2 is None:
            continue
        first["played"] += 1
        second["played"] += 1
        first["score_for"] += match.score1
        first["score_against"] += match.score2
        second["score_for"] += match.score2
        second["score_against"] += match.score1
        if match.score1 > match.score2:
            first["wins"] += 1
            second["losses"] += 1
            first["points"] += 3
        else:
            second["wins"] += 1
            first["losses"] += 1
            second["points"] += 3

    rows = sorted(
        table.values(),
        key=lambda row: (
            -row["points"],
            -(row["score_for"] - row["score_against"]),
            -row["wins"],
            -row["score_for"],
            row["registration"].display_name.lower(),
        ),
    )
    for place, row in enumerate(rows, start=1):
        row["place"] = place
        row["diff"] = row["score_for"] - row["score_against"]
    return rows


def _apply_completion(tournament):
    """Проверяет, все ли матчи завершены, и определяет победителя турнира."""
    if tournament.format == Tournament.Format.SINGLE_ELIMINATION:
        return
    unfinished = tournament.matches.exclude(status__in=[Match.Status.FINISHED, Match.Status.BYE]).exists()
    if not unfinished and tournament.matches.exists():
        rows = compute_standings(tournament)
        tournament.champion = rows[0]["registration"] if rows else None
        tournament.status = Tournament.Status.COMPLETED
        tournament.save(update_fields=["champion", "status", "updated_at"])


def report_result(match, score1, score2, user):
    """Фиксирует счёт матча, определяет победителя и продвигает его по сетке."""
    if match.status == Match.Status.BYE:
        raise ValidationError({"detail": "Этот матч не проводится: участник прошёл дальше автоматически."})
    if match.status == Match.Status.FINISHED:
        raise ValidationError({"detail": "Результат матча уже зафиксирован. При необходимости сбросьте его."})
    if not match.participant1_id or not match.participant2_id:
        raise ValidationError({"detail": "Участники матча ещё не определены."})

    try:
        first_score = int(score1)
        second_score = int(score2)
    except (TypeError, ValueError):
        raise ValidationError({"detail": "Счёт должен быть целым числом."})
    if first_score < 0 or second_score < 0 or first_score > 99 or second_score > 99:
        raise ValidationError({"detail": "Счёт должен быть в диапазоне от 0 до 99."})
    if first_score == second_score:
        raise ValidationError({"detail": "Ничья невозможна: счёт должен быть разным."})

    winner = match.participant1 if first_score > second_score else match.participant2

    with transaction.atomic():
        match.score1 = first_score
        match.score2 = second_score
        match.winner = winner
        match.status = Match.Status.FINISHED
        match.finished_at = timezone.now()
        match.reported_by = user
        match.save(
            update_fields=["score1", "score2", "winner", "status", "finished_at", "reported_by", "updated_at"]
        )

        tournament = match.tournament
        if tournament.format == Tournament.Format.SINGLE_ELIMINATION:
            if match.next_match_id:
                _place_winner(match)
            else:
                # Финал сыгран — турнир завершён
                tournament.champion = winner
                tournament.status = Tournament.Status.COMPLETED
                tournament.save(update_fields=["champion", "status", "updated_at"])
        else:
            _apply_completion(tournament)

    return match


def _clear_downstream(match, old_winner):
    """Сбрасывает зависимые матчи сетки, в которые уже прошёл победитель."""
    if not match.next_match_id:
        return
    nxt = Match.objects.select_related("participant1", "participant2", "winner").get(pk=match.next_match_id)

    changed = False
    if old_winner is not None:
        if nxt.participant1_id == old_winner.id:
            nxt.participant1 = None
            changed = True
        elif nxt.participant2_id == old_winner.id:
            nxt.participant2 = None
            changed = True

    if nxt.status == Match.Status.FINISHED:
        previous_winner = nxt.winner
        nxt.score1 = None
        nxt.score2 = None
        nxt.winner = None
        nxt.status = Match.Status.SCHEDULED
        nxt.finished_at = None
        nxt.reported_by = None
        nxt.save()
        _clear_downstream(nxt, previous_winner)
    elif changed:
        if nxt.status == Match.Status.LIVE:
            nxt.status = Match.Status.SCHEDULED
        nxt.save()


@transaction.atomic
def reset_result(match, user=None):
    """Сбрасывает результат матча и все зависящие от него матчи плей-офф."""
    if match.status != Match.Status.FINISHED:
        raise ValidationError({"detail": "Сбросить можно только завершённый матч."})

    old_winner = match.winner
    tournament = match.tournament
    match.score1 = None
    match.score2 = None
    match.winner = None
    match.status = Match.Status.SCHEDULED
    match.finished_at = None
    match.reported_by = None
    match.save(
        update_fields=["score1", "score2", "winner", "status", "finished_at", "reported_by", "updated_at"]
    )
    _clear_downstream(match, old_winner)

    if tournament.status == Tournament.Status.COMPLETED:
        tournament.status = Tournament.Status.ONGOING
        tournament.champion = None
        tournament.save(update_fields=["status", "champion", "updated_at"])
    return match


# ---------------------------------------------------------------------------
# Регистрация
# ---------------------------------------------------------------------------


def active_registrations(tournament):
    return tournament.registrations.filter(
        status__in=[Registration.Status.PENDING, Registration.Status.APPROVED]
    )


def register_participant(tournament, user, team_id=None, comment=""):
    """Создаёт (или повторно открывает) заявку на участие."""
    if tournament.status != Tournament.Status.REGISTRATION:
        raise ValidationError({"detail": "Регистрация на этот турнир закрыта."})
    if tournament.registration_deadline and timezone.now() > tournament.registration_deadline:
        raise ValidationError({"detail": "Регистрация завершена: дедлайн прошёл."})

    comment = (comment or "").strip()
    team = None
    player = None

    if tournament.participant_type == Tournament.ParticipantType.TEAM:
        if not team_id:
            raise ValidationError({"detail": "Выберите команду для участия."})
        team = Team.objects.filter(pk=team_id).first()
        if team is None:
            raise ValidationError({"detail": "Команда не найдена."})
        if team.captain_id != user.id:
            raise ValidationError({"detail": "Заявить команду на турнир может только её капитан."})
        existing = tournament.registrations.filter(team=team).first()
    else:
        player = user
        existing = tournament.registrations.filter(player=user).first()

    if existing and existing.status in {Registration.Status.PENDING, Registration.Status.APPROVED}:
        if existing.status == Registration.Status.APPROVED:
            raise ValidationError({"detail": "Участник уже подтверждён на этом турнире."})
        raise ValidationError({"detail": "Заявка уже отправлена и ожидает рассмотрения организатором."})

    if active_registrations(tournament).count() >= tournament.max_participants:
        raise ValidationError({"detail": "Достигнут лимит участников турнира."})

    if existing:
        # Повторная заявка после отклонения или отзыва
        existing.status = Registration.Status.PENDING
        existing.seed = None
        existing.comment = comment
        existing.admin_comment = ""
        existing.reviewed_at = None
        existing.reviewed_by = None
        existing.created_at = timezone.now()
        existing.save()
        return existing, False

    registration = Registration.objects.create(
        tournament=tournament, team=team, player=player, comment=comment
    )
    return registration, True


def approve_registration(registration, user):
    if registration.tournament.status != Tournament.Status.REGISTRATION:
        raise ValidationError({"detail": "Регистрация на турнир уже закрыта."})
    if registration.status != Registration.Status.PENDING:
        raise ValidationError({"detail": "Подтвердить можно только заявку на рассмотрении."})
    if active_registrations(registration.tournament).filter(status=Registration.Status.APPROVED).count() >= (
        registration.tournament.max_participants
    ):
        raise ValidationError({"detail": "Достигнут лимит участников турнира."})
    registration.status = Registration.Status.APPROVED
    registration.reviewed_by = user
    registration.reviewed_at = timezone.now()
    registration.save(update_fields=["status", "reviewed_by", "reviewed_at"])
    return registration


def reject_registration(registration, user, admin_comment=""):
    if registration.tournament.status != Tournament.Status.REGISTRATION:
        raise ValidationError({"detail": "Регистрация на турнир уже закрыта."})
    if registration.status != Registration.Status.PENDING:
        raise ValidationError({"detail": "Отклонить можно только заявку на рассмотрении."})
    registration.status = Registration.Status.REJECTED
    registration.admin_comment = (admin_comment or "").strip()
    registration.reviewed_by = user
    registration.reviewed_at = timezone.now()
    registration.save(update_fields=["status", "admin_comment", "reviewed_by", "reviewed_at"])
    return registration


def withdraw_registration(registration, user):
    if registration.tournament.status != Tournament.Status.REGISTRATION:
        raise ValidationError({"detail": "Отозвать заявку можно только до старта турнира."})
    if registration.status not in {Registration.Status.PENDING, Registration.Status.APPROVED}:
        raise ValidationError({"detail": "Отозвать можно только активную заявку."})
    registration.status = Registration.Status.WITHDRAWN
    registration.reviewed_by = user
    registration.reviewed_at = timezone.now()
    registration.save(update_fields=["status", "reviewed_by", "reviewed_at"])
    return registration
