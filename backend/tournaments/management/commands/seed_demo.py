"""Создание демонстрационных пользователей, команд и турниров.

Использование:
    python manage.py seed_demo
"""

from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from tournaments import services
from tournaments.models import Match, Registration, Team, TeamMember, Tournament

USERS = [
    # Организаторы
    {"username": "admin", "password": "admin12345", "first_name": "Главный", "last_name": "Администратор",
     "email": "admin@esports.local", "is_staff": True, "is_superuser": True},
    {"username": "organizer", "password": "organizer12345", "first_name": "Ольга", "last_name": "Организатор",
     "email": "organizer@esports.local", "is_staff": True, "is_superuser": False},
    # Капитаны команд (пароль captain12345)
    {"username": "chopper", "password": "captain12345", "first_name": "Леонид", "last_name": "Вишняков",
     "email": "chopper@esports.local"},
    {"username": "fallen", "password": "captain12345", "first_name": "Габриэл", "last_name": "Толедо",
     "email": "fallen@esports.local"},
    {"username": "brollan", "password": "captain12345", "first_name": "Людвиг", "last_name": "Бролин",
     "email": "brollan@esports.local"},
    # Team Spirit
    {"username": "magixx", "password": "player12345", "first_name": "Борис", "last_name": "Воробьёв",
     "email": "magixx@esports.local"},
    {"username": "donk", "password": "player12345", "first_name": "Данил", "last_name": "Крышковец",
     "email": "donk@esports.local"},
    {"username": "zont1x", "password": "player12345", "first_name": "Мирослав", "last_name": "Плахотя",
     "email": "zont1x@esports.local"},
    {"username": "sh1ro", "password": "player12345", "first_name": "Дмитрий", "last_name": "Соколов",
     "email": "sh1ro@esports.local"},
    # FURIA
    {"username": "yuurih", "password": "player12345", "first_name": "Юрий", "last_name": "Сантос",
     "email": "yuurih@esports.local"},
    {"username": "kscerato", "password": "player12345", "first_name": "Кайке", "last_name": "Серато",
     "email": "kscerato@esports.local"},
    {"username": "molodoy", "password": "player12345", "first_name": "Данил", "last_name": "Голубенко",
     "email": "molodoy@esports.local"},
    {"username": "yekindar", "password": "player12345", "first_name": "Марекс", "last_name": "Галинскис",
     "email": "yekindar@esports.local"},
    # MOUZ
    {"username": "torzsi", "password": "player12345", "first_name": "Адам", "last_name": "Торжаш",
     "email": "torzsi@esports.local"},
    {"username": "xertion", "password": "player12345", "first_name": "Дориан", "last_name": "Берман",
     "email": "xertion@esports.local"},
    {"username": "jimpphat", "password": "player12345", "first_name": "Йими", "last_name": "Сало",
     "email": "jimpphat@esports.local"},
    {"username": "spinx", "password": "player12345", "first_name": "Лотан", "last_name": "Гилади",
     "email": "spinx@esports.local"},
]

TEAMS = [
    {
        "name": "Team Spirit",
        "tag": "SPIRIT",
        "captain": "chopper",
        "description": "Действующие победители осеннего кубка по CS2. Молодая и дерзкая пятёрка.",
        "members": [
            ("chopper", "chopper"),
            ("magixx", "magixx"),
            ("donk", "donk"),
            ("zont1x", "zont1x"),
            ("sh1ro", "sh1ro"),
        ],
    },
    {
        "name": "FURIA",
        "tag": "FURIA",
        "captain": "fallen",
        "description": "Бразильская школа с опытным капитаном FalleN.",
        "members": [
            ("fallen", "FalleN"),
            ("yuurih", "yuurih"),
            ("kscerato", "KSCERATO"),
            ("molodoy", "molodoy"),
            ("yekindar", "YEKINDAR"),
        ],
    },
    {
        "name": "MOUZ",
        "tag": "MOUZ",
        "captain": "brollan",
        "description": "Молодая европейская команда, играет агрессивно и быстро.",
        "members": [
            ("brollan", "Brollan"),
            ("torzsi", "torzsi"),
            ("xertion", "xertioN"),
            ("jimpphat", "Jimpphat"),
            ("spinx", "Spinx"),
        ],
    },
]


class Command(BaseCommand):
    help = "Создаёт демонстрационных пользователей, команды, турниры, сетки и результаты"

    def _add_registration(self, tournament, reviewer, team=None, player=None, status=Registration.Status.APPROVED,
                          seed=None, comment="", admin_comment=""):
        return Registration.objects.create(
            tournament=tournament,
            team=team,
            player=player,
            status=status,
            seed=seed,
            comment=comment,
            admin_comment=admin_comment,
            reviewed_by=reviewer if status != Registration.Status.PENDING else None,
            reviewed_at=timezone.now() if status != Registration.Status.PENDING else None,
        )

    @transaction.atomic
    def handle(self, *args, **options):
        # --- Пользователи ---
        users = {}
        for raw in USERS:
            data = dict(raw)
            password = data.pop("password")
            data.setdefault("is_staff", False)
            data.setdefault("is_superuser", False)
            user, created = User.objects.get_or_create(username=data["username"], defaults=data)
            if created:
                user.set_password(password)
                user.save(update_fields=["password"])
                self.stdout.write(self.style.SUCCESS(f"Создан пользователь {user.username} / {password}"))
            users[user.username] = user

        # --- Команды ---
        teams = {}
        for raw in TEAMS:
            team, created = Team.objects.get_or_create(
                tag=raw["tag"],
                defaults={
                    "name": raw["name"],
                    "captain": users[raw["captain"]],
                    "description": raw["description"],
                },
            )
            if created:
                for username, nickname in raw["members"]:
                    TeamMember.objects.create(
                        team=team,
                        user=users[username],
                        in_game_name=nickname,
                        role=TeamMember.Role.CAPTAIN if username == raw["captain"] else TeamMember.Role.PLAYER,
                    )
                self.stdout.write(self.style.SUCCESS(f"Создана команда [{team.tag}] {team.name}"))
            teams[team.tag] = team

        if Tournament.objects.exists():
            self.stdout.write("Турниры уже есть, демо-данные не добавлены")
            return

        now = timezone.now()
        organizer = users["organizer"]
        admin = users["admin"]
        reviewer = organizer

        # --- Турнир 1: олимпийская система, команды, идёт (финал ещё не сыгран) ---
        cs2_cup = Tournament.objects.create(
            title="CS2: Кубок осени",
            game=Tournament.Game.CS2,
            format=Tournament.Format.SINGLE_ELIMINATION,
            participant_type=Tournament.ParticipantType.TEAM,
            description="Главный командный турнир сезона по Counter-Strike 2. Плей-офф на вылет: "
                        "полуфинал уже сыгран, впереди финал.",
            rules="Формат матчей — до 2 побед (BO3). Победа в полуфинале и финале выводит команду дальше. "
                  "Технические поражения присуждаются за неявку более 10 минут.",
            prize_pool=50000,
            max_participants=8,
            registration_deadline=now - timedelta(days=3),
            starts_at=now - timedelta(days=2),
            created_by=organizer,
        )
        for seed, tag in enumerate(["SPIRIT", "FURIA", "MOUZ"], start=1):
            self._add_registration(cs2_cup, reviewer, team=teams[tag], seed=seed)
        services.generate_bracket(cs2_cup)
        # На 3 команды: Team Spirit проходит в финал автоматически (bye),
        # в полуфинале FURIA обыгрывает MOUZ, впереди финал Team Spirit — FURIA.
        semifinal = cs2_cup.matches.get(round_number=1, position=2)
        services.report_result(semifinal, 2, 1, admin)

        # --- Турнир 2: круговая система, команды, идёт (сыграна часть матчей) ---
        dota_league = Tournament.objects.create(
            title="Dota 2: Лига выходного дня",
            game=Tournament.Game.DOTA2,
            format=Tournament.Format.ROUND_ROBIN,
            participant_type=Tournament.ParticipantType.TEAM,
            description="Круговая лига на три команды: каждый играет с каждым по одному матчу. "
                        "Часть туров уже позади — следите за турнирной таблицей.",
            rules="Матчи BO3. За победу начисляется 3 очка, за поражение — 0. "
                  "При равенстве очков выше идёт участник с лучшей разницей забитых и пропущенных карт.",
            prize_pool=30000,
            max_participants=8,
            registration_deadline=now - timedelta(days=4),
            starts_at=now - timedelta(days=1),
            created_by=organizer,
        )
        for seed, tag in enumerate(["SPIRIT", "FURIA", "MOUZ"], start=1):
            self._add_registration(dota_league, reviewer, team=teams[tag], seed=seed)
        services.generate_bracket(dota_league)
        league_matches = list(dota_league.matches.order_by("round_number", "position"))
        for match, (score1, score2) in zip(league_matches, [(2, 1), (2, 0)]):
            services.report_result(match, score1, score2, admin)

        # --- Турнир 3: олимпийская система, одиночные игроки, открыта регистрация ---
        valorant_cup = Tournament.objects.create(
            title="VALORANT: Solo Cup",
            game=Tournament.Game.VALORANT,
            format=Tournament.Format.SINGLE_ELIMINATION,
            participant_type=Tournament.ParticipantType.SOLO,
            description="Личный турнир для одиночных игроков. Зарегистрируйтесь, дождитесь подтверждения "
                        "организатора — и после старта система построит олимпийскую сетку.",
            rules="Матчи 1 на 1 до 2 побед. Регистрация открыта до 7 дней. "
                  "Организатор подтверждает заявки и может задать посев участников.",
            prize_pool=15000,
            max_participants=8,
            registration_deadline=now + timedelta(days=7),
            starts_at=now + timedelta(days=8),
            created_by=organizer,
        )
        for seed, username in enumerate(["donk", "yuurih", "torzsi", "magixx", "kscerato"], start=1):
            self._add_registration(valorant_cup, reviewer, player=users[username], seed=seed)
        self._add_registration(
            valorant_cup,
            reviewer,
            player=users["molodoy"],
            status=Registration.Status.PENDING,
            comment="Готов играть в любое время после 18:00.",
        )

        # --- Турнир 4: круговая система, одиночные игроки, открыта регистрация ---
        fc_cup = Tournament.objects.create(
            title="EA Sports FC: Зимний кубок",
            game=Tournament.Game.FC,
            format=Tournament.Format.ROUND_ROBIN,
            participant_type=Tournament.ParticipantType.SOLO,
            description="Зимний личный кубок по EA Sports FC. Круговая система: все участники играют друг с другом, "
                        "а таблица обновляется после каждого матча.",
            rules="Матчи из одного тайма (6 минут). Победа — 3 очка, поражение — 0. "
                  "Ничьи не фиксируются: при равном счёте назначается овертайм.",
            prize_pool=10000,
            max_participants=8,
            registration_deadline=now + timedelta(days=14),
            starts_at=now + timedelta(days=15),
            created_by=organizer,
        )
        for seed, username in enumerate(["donk", "torzsi", "sh1ro", "spinx"], start=1):
            self._add_registration(fc_cup, reviewer, player=users[username], seed=seed)

        self.stdout.write(self.style.SUCCESS("Демо-данные созданы:"))
        self.stdout.write(f"  Турниров: {Tournament.objects.count()}")
        self.stdout.write(f"  Команд: {Team.objects.count()}")
        self.stdout.write(f"  Заявок: {Registration.objects.count()}")
        self.stdout.write(f"  Матчей: {Match.objects.count()}")
