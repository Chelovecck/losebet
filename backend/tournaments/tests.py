from itertools import combinations

from django.contrib.auth.models import User
from django.utils import timezone
from datetime import timedelta
from rest_framework.test import APITestCase

from .models import Match, Registration, Team, TeamMember, Tournament


class BaseAPITestCase(APITestCase):
    def setUp(self):
        self.organizer = User.objects.create_user("org", password="pass12345", first_name="Ольга")
        self.organizer.is_staff = True
        self.organizer.save(update_fields=["is_staff"])

        self.captain = User.objects.create_user("cap1", password="pass12345", first_name="Иван")
        self.captain2 = User.objects.create_user("cap2", password="pass12345", first_name="Пётр")
        self.captain3 = User.objects.create_user("cap3", password="pass12345", first_name="Сергей")
        self.captain4 = User.objects.create_user("cap4", password="pass12345", first_name="Денис")
        self.player = User.objects.create_user("pl1", password="pass12345", first_name="Алексей")
        self.player2 = User.objects.create_user("pl2", password="pass12345", first_name="Олег")
        self.player3 = User.objects.create_user("pl3", password="pass12345", first_name="Роман")
        self.player4 = User.objects.create_user("pl4", password="pass12345", first_name="Егор")
        self.player5 = User.objects.create_user("pl5", password="pass12345", first_name="Никита")

        self.team_a = self._make_team(self.captain, "Альфа", "ALF")
        self.team_b = self._make_team(self.captain2, "Бета", "BET")
        self.team_c = self._make_team(self.captain3, "Гамма", "GAM")
        self.team_d = self._make_team(self.captain4, "Дельта", "DEL")

    def _make_team(self, captain, name, tag):
        team = Team.objects.create(name=name, tag=tag, captain=captain)
        TeamMember.objects.create(
            team=team, user=captain, in_game_name=captain.username, role=TeamMember.Role.CAPTAIN
        )
        return team

    def _create_tournament(self, **overrides):
        payload = {
            "title": "Тестовый турнир",
            "game": "cs2",
            "format": "single_elimination",
            "participant_type": "team",
            "max_participants": 8,
            "description": "Описание",
        }
        payload.update(overrides)
        self.client.force_authenticate(self.organizer)
        response = self.client.post("/api/tournaments/", payload, format="json")
        self.assertEqual(response.status_code, 201, response.data)
        return response.data

    def _approve_teams(self, tournament_id, teams, seeds=True):
        tournament = Tournament.objects.get(pk=tournament_id)
        registrations = []
        for index, team in enumerate(teams, start=1):
            registrations.append(
                Registration.objects.create(
                    tournament=tournament,
                    team=team,
                    status=Registration.Status.APPROVED,
                    seed=index if seeds else None,
                    reviewed_by=self.organizer,
                    reviewed_at=timezone.now(),
                )
            )
        return registrations

    def _approve_players(self, tournament_id, users):
        tournament = Tournament.objects.get(pk=tournament_id)
        registrations = []
        for index, user in enumerate(users, start=1):
            registrations.append(
                Registration.objects.create(
                    tournament=tournament,
                    player=user,
                    status=Registration.Status.APPROVED,
                    seed=index,
                    reviewed_by=self.organizer,
                    reviewed_at=timezone.now(),
                )
            )
        return registrations

    def _start(self, tournament_id):
        self.client.force_authenticate(self.organizer)
        response = self.client.post(f"/api/tournaments/{tournament_id}/start/")
        self.assertEqual(response.status_code, 200, response.data)
        return response.data

    def _bracket(self, tournament_id, user=None):
        self.client.force_authenticate(user or self.organizer)
        response = self.client.get(f"/api/tournaments/{tournament_id}/bracket/")
        self.assertEqual(response.status_code, 200)
        return response.data

    def _report(self, match_id, score1, score2, user=None):
        self.client.force_authenticate(user or self.organizer)
        response = self.client.post(
            f"/api/matches/{match_id}/report/", {"score1": score1, "score2": score2}, format="json"
        )
        return response


class AuthAndAccessTests(BaseAPITestCase):
    def test_anonymous_has_no_access(self):
        self.client.force_authenticate(None)
        response = self.client.get("/api/tournaments/")
        self.assertIn(response.status_code, (401, 403))

    def test_only_organizer_creates_tournament(self):
        payload = {"title": "Турнир", "format": "round_robin", "participant_type": "solo"}

        self.client.force_authenticate(self.player)
        denied = self.client.post("/api/tournaments/", payload, format="json")
        self.assertEqual(denied.status_code, 403)

        self.client.force_authenticate(self.organizer)
        created = self.client.post("/api/tournaments/", payload, format="json")
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["status"], "registration")
        self.assertEqual(created.data["created_by"]["username"], "org")

        stats_for_player = None
        self.client.force_authenticate(self.player)
        stats_for_player = self.client.get("/api/tournaments/stats/")
        self.assertEqual(stats_for_player.status_code, 403)

        self.client.force_authenticate(self.organizer)
        stats = self.client.get("/api/tournaments/stats/")
        self.assertEqual(stats.status_code, 200)
        self.assertEqual(stats.data["tournaments_total"], 1)

    def test_filters_and_validation(self):
        self._create_tournament(title="CS2 Кубок", game="cs2", format="single_elimination")
        self._create_tournament(title="Dota Лига", game="dota2", format="round_robin", participant_type="solo")

        self.client.force_authenticate(self.player)
        response = self.client.get("/api/tournaments/", {"game": "dota2"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["results"][0]["title"], "Dota Лига")

        self.client.force_authenticate(self.organizer)
        bad = self.client.post(
            "/api/tournaments/",
            {
                "title": "Плохой турнир",
                "registration_deadline": (timezone.now() + timedelta(days=5)).isoformat(),
                "starts_at": (timezone.now() + timedelta(days=1)).isoformat(),
            },
            format="json",
        )
        self.assertEqual(bad.status_code, 400)
        self.assertIn("registration_deadline", bad.data)


class TeamTests(BaseAPITestCase):
    def test_team_lifecycle_and_permissions(self):
        self.client.force_authenticate(self.captain3)
        created = self.client.post(
            "/api/teams/", {"name": "Орлы", "tag": "orl", "description": "Новая команда"}, format="json"
        )
        self.assertEqual(created.status_code, 201, created.data)
        team_id = created.data["id"]
        self.assertEqual(created.data["tag"], "ORL")
        self.assertEqual(created.data["members_count"], 1)
        self.assertTrue(created.data["can_manage"])
        self.assertTrue(created.data["is_member"])

        duplicate = self.client.post("/api/teams/", {"name": "Другие", "tag": "ORL"}, format="json")
        self.assertEqual(duplicate.status_code, 400)

        # Чужой капитан не может менять состав
        self.client.force_authenticate(self.captain)
        denied = self.client.post(f"/api/teams/{team_id}/members/", {"username": "pl1"}, format="json")
        self.assertEqual(denied.status_code, 403)

        self.client.force_authenticate(self.captain3)
        added = self.client.post(
            f"/api/teams/{team_id}/members/", {"username": "pl1", "in_game_name": "Eagle"}, format="json"
        )
        self.assertEqual(added.status_code, 201, added.data)
        self.assertEqual(added.data["members_count"], 2)
        member_usernames = {m["user"]["username"] for m in added.data["members"]}
        self.assertEqual(member_usernames, {"cap3", "pl1"})

        again = self.client.post(f"/api/teams/{team_id}/members/", {"username": "pl1"}, format="json")
        self.assertEqual(again.status_code, 400)

        remove_captain = self.client.delete(f"/api/teams/{team_id}/members/{self.captain3.id}/")
        self.assertEqual(remove_captain.status_code, 400)

        removed = self.client.delete(f"/api/teams/{team_id}/members/{self.player.id}/")
        self.assertEqual(removed.status_code, 200)
        self.assertEqual(removed.data["members_count"], 1)

        # Участник не может удалить чужую команду
        self.client.force_authenticate(self.player)
        denied_delete = self.client.delete(f"/api/teams/{team_id}/")
        self.assertEqual(denied_delete.status_code, 403)

        # Активная заявка запрещает удаление команды
        tournament = self._create_tournament()
        self.client.force_authenticate(self.captain3)
        registered = self.client.post(
            f"/api/tournaments/{tournament['id']}/register/", {"team_id": team_id}, format="json"
        )
        self.assertEqual(registered.status_code, 201)
        blocked_delete = self.client.delete(f"/api/teams/{team_id}/")
        self.assertEqual(blocked_delete.status_code, 400)

        self.client.force_authenticate(self.organizer)
        self.assertEqual(self.client.delete(f"/api/teams/{team_id}/").status_code, 400)

    def test_mine_and_users_endpoints(self):
        self.client.force_authenticate(self.captain)
        mine = self.client.get("/api/teams/mine/")
        self.assertEqual(mine.status_code, 200)
        self.assertEqual([team["tag"] for team in mine.data], ["ALF"])

        users = self.client.get("/api/users/", {"search": "pl"})
        self.assertEqual(users.status_code, 200)
        self.assertGreaterEqual(len(users.data), 5)


class RegistrationTests(BaseAPITestCase):
    def test_team_registration_moderation_flow(self):
        tournament = self._create_tournament(participant_type="team")

        self.client.force_authenticate(self.captain)
        registered = self.client.post(
            f"/api/tournaments/{tournament['id']}/register/",
            {"team_id": self.team_a.id, "comment": "Готовы играть"},
            format="json",
        )
        self.assertEqual(registered.status_code, 201, registered.data)
        self.assertEqual(registered.data["status"], "pending")
        self.assertEqual(registered.data["display_name"], "Альфа")
        reg_id = registered.data["id"]

        # Повторная заявка и заявка чужой командой запрещены
        duplicate = self.client.post(
            f"/api/tournaments/{tournament['id']}/register/", {"team_id": self.team_a.id}, format="json"
        )
        self.assertEqual(duplicate.status_code, 400)

        self.client.force_authenticate(self.captain2)
        foreign = self.client.post(
            f"/api/tournaments/{tournament['id']}/register/", {"team_id": self.team_a.id}, format="json"
        )
        self.assertEqual(foreign.status_code, 400)

        # Обычный игрок не видит чужую заявку в статусе pending
        self.client.force_authenticate(self.player)
        hidden = self.client.get("/api/registrations/", {"tournament": tournament["id"]})
        self.assertEqual(hidden.data["count"], 0)

        # Модерация только организатором
        self.client.force_authenticate(self.captain)
        self.assertEqual(self.client.post(f"/api/registrations/{reg_id}/approve/").status_code, 403)

        self.client.force_authenticate(self.organizer)
        approved = self.client.post(f"/api/registrations/{reg_id}/approve/")
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.data["status"], "approved")

        # Подтверждённый участник виден всем
        self.client.force_authenticate(self.player)
        public = self.client.get("/api/registrations/", {"tournament": tournament["id"]})
        self.assertEqual(public.data["count"], 1)
        self.assertEqual(public.data["results"][0]["short_name"], "ALF")

        # Повторная регистрация подтверждённой команды невозможна
        self.client.force_authenticate(self.captain)
        again = self.client.post(
            f"/api/tournaments/{tournament['id']}/register/", {"team_id": self.team_a.id}, format="json"
        )
        self.assertEqual(again.status_code, 400)

        # Капитан может отозвать заявку до старта
        withdrawn = self.client.post(f"/api/registrations/{reg_id}/withdraw/")
        self.assertEqual(withdrawn.status_code, 200)
        self.assertEqual(withdrawn.data["status"], "withdrawn")

        # После отзыва можно заявиться снова
        re_registered = self.client.post(
            f"/api/tournaments/{tournament['id']}/register/", {"team_id": self.team_a.id}, format="json"
        )
        self.assertEqual(re_registered.status_code, 201)
        self.assertEqual(re_registered.data["status"], "pending")

    def test_solo_capacity_reject_and_deadline(self):
        tournament = self._create_tournament(participant_type="solo", max_participants=2)

        self.client.force_authenticate(self.player)
        first = self.client.post(f"/api/tournaments/{tournament['id']}/register/", {}, format="json")
        self.assertEqual(first.status_code, 201)

        self.client.force_authenticate(self.player2)
        second = self.client.post(f"/api/tournaments/{tournament['id']}/register/", {}, format="json")
        self.assertEqual(second.status_code, 201)

        # Лимит учитывает и pending, и approved
        self.client.force_authenticate(self.player3)
        third = self.client.post(f"/api/tournaments/{tournament['id']}/register/", {}, format="json")
        self.assertEqual(third.status_code, 400)
        self.assertIn("лимит", third.data["detail"].lower())

        # Отклонение освобождает место
        self.client.force_authenticate(self.organizer)
        rejected = self.client.post(
            f"/api/registrations/{second.data['id']}/reject/", {"admin_comment": "Не уложился в сетку"}, format="json"
        )
        self.assertEqual(rejected.status_code, 200)
        self.assertEqual(rejected.data["status"], "rejected")
        self.assertEqual(rejected.data["admin_comment"], "Не уложился в сетку")

        self.client.force_authenticate(self.player3)
        third_again = self.client.post(f"/api/tournaments/{tournament['id']}/register/", {}, format="json")
        self.assertEqual(third_again.status_code, 201)

        # Дедлайн в прошлом блокирует регистрацию
        expired = self._create_tournament(
            title="Просроченный",
            participant_type="solo",
            registration_deadline=(timezone.now() - timedelta(hours=1)).isoformat(),
        )
        self.client.force_authenticate(self.player4)
        late = self.client.post(f"/api/tournaments/{expired['id']}/register/", {}, format="json")
        self.assertEqual(late.status_code, 400)
        self.assertIn("дедлайн", late.data["detail"].lower())

    def test_seed_editing_and_conflict(self):
        tournament = self._create_tournament(participant_type="solo")
        regs = self._approve_players(tournament["id"], [self.player, self.player2])

        self.client.force_authenticate(self.organizer)
        updated = self.client.patch(f"/api/registrations/{regs[0].id}/", {"seed": 5}, format="json")
        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["seed"], 5)

        conflict = self.client.patch(f"/api/registrations/{regs[1].id}/", {"seed": 5}, format="json")
        self.assertEqual(conflict.status_code, 400)

        self.client.force_authenticate(self.player)
        forbidden = self.client.patch(f"/api/registrations/{regs[0].id}/", {"seed": 1}, format="json")
        self.assertEqual(forbidden.status_code, 403)

    def test_withdraw_not_allowed_after_start(self):
        tournament = self._create_tournament(participant_type="solo")
        regs = self._approve_players(tournament["id"], [self.player, self.player2])
        self._start(tournament["id"])

        self.client.force_authenticate(self.player)
        response = self.client.post(f"/api/registrations/{regs[0].id}/withdraw/")
        self.assertEqual(response.status_code, 400)


class SingleEliminationTests(BaseAPITestCase):
    def test_start_requires_two_approved(self):
        tournament = self._create_tournament(participant_type="team")
        self._approve_teams(tournament["id"], [self.team_a])

        self.client.force_authenticate(self.organizer)
        denied = self.client.post(f"/api/tournaments/{tournament['id']}/start/")
        self.assertEqual(denied.status_code, 400)

        tournament_obj = Tournament.objects.get(pk=tournament["id"])
        Registration.objects.create(
            tournament=tournament_obj, team=self.team_b, status=Registration.Status.APPROVED, seed=2
        )
        started = self._start(tournament["id"])
        self.assertEqual(started["status"], "ongoing")
        self.assertEqual(started["matches_count"], 1)

    def test_byes_progression_and_champion(self):
        tournament = self._create_tournament(participant_type="team")
        teams = [self.team_a, self.team_b, self.team_c, self.team_d, self._make_team(self.player, "Эпсилон", "EPS")]
        self._approve_teams(tournament["id"], teams)
        self._start(tournament["id"])

        bracket = self._bracket(tournament["id"])
        self.assertEqual(bracket["total_rounds"], 3)  # 5 участников → сетка на 8
        first_round = bracket["rounds"][0]["matches"]
        second_round = bracket["rounds"][1]["matches"]
        self.assertEqual(len(first_round), 4)
        self.assertEqual(len(second_round), 2)

        byes = [m for m in first_round if m["status"] == "bye"]
        played = [m for m in first_round if m["status"] == "scheduled"]
        self.assertEqual(len(byes), 3)
        self.assertEqual(len(played), 1)
        self.assertEqual({m["winner"]["seed"] for m in byes}, {1, 2, 3})
        # Сеяные 1 и 2 разведены по разным полуфиналам
        self.assertEqual(second_round[0]["participant1"]["seed"], 1)
        self.assertEqual(second_round[1]["participant1"]["seed"], 2)
        # В одном полуфинале уже есть победитель прохода, во втором — нет
        self.assertEqual(second_round[0]["participant2"], None)

        # Играем единственный матч первого раунда: сеяный 4 (team_d) против сеяного 5 (EPS)
        quarter = played[0]
        result = self._report(quarter["id"], 2, 1)
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(result.data["winner"]["seed"], 4)

        bracket = self._bracket(tournament["id"])
        semifinal_1 = bracket["rounds"][1]["matches"][0]
        semifinal_2 = bracket["rounds"][1]["matches"][1]
        self.assertEqual(semifinal_1["participant2"]["seed"], 4)

        # Полуфиналы
        self.assertEqual(self._report(semifinal_1["id"], 2, 0).status_code, 200)
        self.assertEqual(self._report(semifinal_2["id"], 1, 2).status_code, 200)

        bracket = self._bracket(tournament["id"])
        final = bracket["rounds"][2]["matches"][0]
        self.assertEqual(final["participant1"]["seed"], 1)
        self.assertEqual(final["participant2"]["seed"], 3)

        # Финал: победа сеяного 1
        final_result = self._report(final["id"], 3, 2)
        self.assertEqual(final_result.status_code, 200, final_result.data)
        self.assertEqual(final_result.data["winner"]["seed"], 1)

        bracket = self._bracket(tournament["id"])
        self.assertEqual(bracket["status"], "completed")
        self.assertEqual(bracket["champion"]["display_name"], "Альфа")
        self.assertEqual(bracket["rounds"][2]["title"], "Финал")
        self.assertEqual(bracket["rounds"][1]["title"], "1/2 финала")

        tournament_obj = Tournament.objects.get(pk=tournament["id"])
        self.assertEqual(tournament_obj.status, Tournament.Status.COMPLETED)
        self.assertEqual(tournament_obj.champion.display_name, "Альфа")

        # Завершённый матч нельзя переиграть без сброса
        self.assertEqual(self._report(final["id"], 0, 3).status_code, 400)

    def test_score_validation_and_report_permissions(self):
        tournament = self._create_tournament(participant_type="team")
        self._approve_teams(tournament["id"], [self.team_a, self.team_b])
        self._start(tournament["id"])
        match = self._bracket(tournament["id"])["rounds"][0]["matches"][0]

        # Посторонний не может фиксировать результат
        denied = self._report(match["id"], 2, 0, user=self.captain3)
        self.assertEqual(denied.status_code, 403)

        # Капитан участника может
        invalid = self._report(match["id"], 2, 2, user=self.captain)
        self.assertEqual(invalid.status_code, 400)
        non_integer = self._report(match["id"], "abc", 1, user=self.captain)
        self.assertEqual(non_integer.status_code, 400)

        started = self._client_post(f"/api/matches/{match['id']}/start/", user=self.captain)
        self.assertEqual(started.status_code, 200)
        self.assertEqual(started.data["status"], "live")

        reported = self._report(match["id"], 1, 2, user=self.captain2)
        self.assertEqual(reported.status_code, 200, reported.data)
        self.assertEqual(reported.data["winner"]["short_name"], "BET")
        self.assertEqual(reported.data["reported_by"]["username"], "cap2")

        # Сброс результата — только организатор
        self.client.force_authenticate(self.captain)
        self.assertEqual(self.client.post(f"/api/matches/{match['id']}/reset/").status_code, 403)

        self.client.force_authenticate(self.organizer)
        reset = self.client.post(f"/api/matches/{match['id']}/reset/")
        self.assertEqual(reset.status_code, 200)
        self.assertEqual(reset.data["status"], "scheduled")
        self.assertIsNone(reset.data["score1"])
        self.assertIsNone(reset.data["winner"])

    def _client_post(self, url, user=None):
        self.client.force_authenticate(user or self.organizer)
        return self.client.post(url)

    def test_reset_result_clears_dependent_matches(self):
        tournament = self._create_tournament(participant_type="team")
        self._approve_teams(tournament["id"], [self.team_a, self.team_b, self.team_c, self.team_d])
        self._start(tournament["id"])

        first_round = self._bracket(tournament["id"])["rounds"][0]["matches"]
        # semi 1: ALF (seed 1) vs DEL (seed 4); semi 2: BET (seed 2) vs GAM (seed 3)
        self.assertEqual(self._report(first_round[0]["id"], 2, 0).status_code, 200)
        self.assertEqual(self._report(first_round[1]["id"], 2, 1).status_code, 200)

        final = self._bracket(tournament["id"])["rounds"][1]["matches"][0]
        self.assertEqual(final["participant1"]["short_name"], "ALF")
        self.assertEqual(final["participant2"]["short_name"], "BET")
        self.assertEqual(self._report(final["id"], 3, 1).status_code, 200)

        t = Tournament.objects.get(pk=tournament["id"])
        self.assertEqual(t.status, Tournament.Status.COMPLETED)

        # Сбрасываем финал — турнир снова идёт
        self.client.force_authenticate(self.organizer)
        reset_final = self.client.post(f"/api/matches/{final['id']}/reset/")
        self.assertEqual(reset_final.status_code, 200)
        t.refresh_from_db()
        self.assertEqual(t.status, Tournament.Status.ONGOING)
        self.assertIsNone(t.champion)

        bracket = self._bracket(tournament["id"])
        final = bracket["rounds"][1]["matches"][0]
        self.assertEqual(final["status"], "scheduled")
        self.assertEqual(final["participant1"]["short_name"], "ALF")
        self.assertEqual(final["participant2"]["short_name"], "BET")
        self.assertIsNone(final["score1"])

        # Сбрасываем полуфинал 1 — участник из него исчезает из финала, второй остаётся
        reset_semi = self.client.post(f"/api/matches/{first_round[0]['id']}/reset/")
        self.assertEqual(reset_semi.status_code, 200)
        bracket = self._bracket(tournament["id"])
        final = bracket["rounds"][1]["matches"][0]
        self.assertIsNone(final["participant1"])
        self.assertEqual(final["participant2"]["short_name"], "BET")
        self.assertEqual(final["status"], "scheduled")

        # Переигрываем полуфинал с другим победителем — в финал проходит DEL
        changed = self._report(first_round[0]["id"], 0, 2)
        self.assertEqual(changed.status_code, 200)
        bracket = self._bracket(tournament["id"])
        final = bracket["rounds"][1]["matches"][0]
        self.assertEqual(final["participant1"]["short_name"], "DEL")
        self.assertEqual(final["participant2"]["short_name"], "BET")

        # Сброс полуфинала 2 при уже сыгранном финале также сбрасывает финал
        self.assertEqual(self._report(final["id"], 2, 0).status_code, 200)
        reset_second_semi = self.client.post(f"/api/matches/{first_round[1]['id']}/reset/")
        self.assertEqual(reset_second_semi.status_code, 200)
        bracket = self._bracket(tournament["id"])
        final = bracket["rounds"][1]["matches"][0]
        self.assertEqual(final["status"], "scheduled")
        self.assertEqual(final["participant1"]["short_name"], "DEL")
        self.assertIsNone(final["participant2"])
        t.refresh_from_db()
        self.assertEqual(t.status, Tournament.Status.ONGOING)


class RoundRobinTests(BaseAPITestCase):
    def test_round_robin_standings_and_completion(self):
        tournament = self._create_tournament(participant_type="team", format="round_robin")
        self._approve_teams(tournament["id"], [self.team_a, self.team_b, self.team_c, self.team_d])
        self._start(tournament["id"])

        bracket = self._bracket(tournament["id"])
        self.assertEqual(bracket["total_rounds"], 3)
        matches = [m for rnd in bracket["rounds"] for m in rnd["matches"]]
        self.assertEqual(len(matches), 6)  # C(4,2)
        pairs = {frozenset([m["participant1"]["id"], m["participant2"]["id"]]) for m in matches}
        self.assertEqual(len(pairs), 6)
        self.assertEqual([rnd["title"] for rnd in bracket["rounds"]], ["Тур 1", "Тур 2", "Тур 3"])

        # Все пары встречаются ровно один раз
        registration_ids = set(Registration.objects.filter(tournament_id=tournament["id"]).values_list("id", flat=True))
        expected_pairs = {frozenset(pair) for pair in combinations(registration_ids, 2)}
        self.assertEqual(pairs, expected_pairs)

        by_tag = {}
        for match in matches:
            by_tag[frozenset([match["participant1"]["short_name"], match["participant2"]["short_name"]])] = match

        def play(tag1, tag2, score1, score2):
            match = by_tag[frozenset([tag1, tag2])]
            if match["participant1"]["short_name"] == tag1:
                result = self._report(match["id"], score1, score2)
            else:
                result = self._report(match["id"], score2, score1)
            self.assertEqual(result.status_code, 200, result.data)

        # Альфа выигрывает все матчи, Бета — два, Гамма — один, Дельта — ни одного
        play("ALF", "BET", 2, 0)
        play("ALF", "GAM", 2, 1)
        play("ALF", "DEL", 2, 0)
        play("BET", "GAM", 2, 1)
        play("BET", "DEL", 2, 1)

        self.client.force_authenticate(self.player)
        standings = self.client.get(f"/api/tournaments/{tournament['id']}/standings/")
        self.assertEqual(standings.status_code, 200)
        rows = standings.data["rows"]
        self.assertEqual([row["registration"]["short_name"] for row in rows], ["ALF", "BET", "GAM", "DEL"])
        self.assertEqual([row["points"] for row in rows], [9, 6, 0, 0])
        self.assertEqual([row["place"] for row in rows], [1, 2, 3, 4])
        self.assertEqual(rows[0]["played"], 3)
        self.assertEqual(rows[0]["diff"], 5)

        # Пока не сыграны все матчи, турнир идёт
        t = Tournament.objects.get(pk=tournament["id"])
        self.assertEqual(t.status, Tournament.Status.ONGOING)
        self.assertIsNone(t.champion)

        # Остался матч Гамма — Дельта
        play("DEL", "GAM", 0, 2)

        t.refresh_from_db()
        self.assertEqual(t.status, Tournament.Status.COMPLETED)
        self.assertEqual(t.champion.display_name, "Альфа")

        bracket = self._bracket(tournament["id"])
        self.assertEqual(bracket["status"], "completed")
        self.assertEqual(bracket["champion"]["display_name"], "Альфа")

        # Сброс любого матча возвращает турнир в игру и убирает победителя
        last_match = by_tag[frozenset(["GAM", "DEL"])]
        self.client.force_authenticate(self.organizer)
        reset = self.client.post(f"/api/matches/{last_match['id']}/reset/")
        self.assertEqual(reset.status_code, 200)
        t.refresh_from_db()
        self.assertEqual(t.status, Tournament.Status.ONGOING)
        self.assertIsNone(t.champion)

    def test_round_robin_with_odd_number_of_players(self):
        tournament = self._create_tournament(participant_type="solo", format="round_robin")
        players = [self.player, self.player2, self.player3, self.player4, self.player5]
        self._approve_players(tournament["id"], players)
        self._start(tournament["id"])

        bracket = self._bracket(tournament["id"])
        self.assertEqual(bracket["total_rounds"], 5)
        matches = [m for rnd in bracket["rounds"] for m in rnd["matches"]]
        self.assertEqual(len(matches), 10)  # C(5,2)
        for rnd in bracket["rounds"]:
            self.assertEqual(len(rnd["matches"]), 2)  # один игрок отдыхает в каждом туре

        registration_ids = set(Registration.objects.filter(tournament_id=tournament["id"]).values_list("id", flat=True))
        pairs = {frozenset([m["participant1"]["id"], m["participant2"]["id"]]) for m in matches}
        expected_pairs = {frozenset(pair) for pair in combinations(registration_ids, 2)}
        self.assertEqual(pairs, expected_pairs)

        # Олимпийская система для кругового турнира не строится
        standings_for_elim = self._create_tournament(title="Плей-офф", participant_type="solo")
        self._approve_players(standings_for_elim["id"], [self.player, self.player2])
        self._start(standings_for_elim["id"])
        response = self.client.get(f"/api/tournaments/{standings_for_elim['id']}/standings/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["rows"], [])


class TournamentFlowTests(BaseAPITestCase):
    def test_edit_after_start_reset_bracket_and_cancel(self):
        tournament = self._create_tournament(participant_type="team")
        tournament_id = tournament["id"]

        self.client.force_authenticate(self.organizer)
        renamed = self.client.patch(
            f"/api/tournaments/{tournament_id}/", {"title": "Новое название"}, format="json"
        )
        self.assertEqual(renamed.status_code, 200)
        self.assertEqual(renamed.data["title"], "Новое название")

        self._approve_teams(tournament_id, [self.team_a, self.team_b])
        self._start(tournament_id)

        locked = self.client.patch(
            f"/api/tournaments/{tournament_id}/", {"title": "Нельзя"}, format="json"
        )
        self.assertEqual(locked.status_code, 400)

        # Сброс сетки возвращает турнир к регистрации и удаляет матчи
        self.client.force_authenticate(self.organizer)
        reset = self.client.post(f"/api/tournaments/{tournament_id}/reset-bracket/")
        self.assertEqual(reset.status_code, 200, reset.data)
        self.assertEqual(reset.data["status"], "registration")
        self.assertEqual(reset.data["matches_count"], 0)
        self.assertEqual(reset.data["approved_count"], 2)

        # Сетку можно построить заново
        self._start(tournament_id)
        self.assertEqual(Match.objects.filter(tournament_id=tournament_id).count(), 1)

        # Отмена турнира
        cancelled = self.client.post(f"/api/tournaments/{tournament_id}/cancel/")
        self.assertEqual(cancelled.status_code, 200)
        self.assertEqual(cancelled.data["status"], "cancelled")
        restart = self.client.post(f"/api/tournaments/{tournament_id}/start/")
        self.assertEqual(restart.status_code, 400)

        # Удалить турнир может только организатор
        self.client.force_authenticate(self.player)
        self.assertEqual(self.client.delete(f"/api/tournaments/{tournament_id}/").status_code, 403)
        self.client.force_authenticate(self.organizer)
        self.assertEqual(self.client.delete(f"/api/tournaments/{tournament_id}/").status_code, 204)

    def test_match_schedule_update_and_complete_validation(self):
        tournament = self._create_tournament(participant_type="team", format="round_robin")
        self._approve_teams(tournament["id"], [self.team_a, self.team_b])
        self._start(tournament["id"])
        bracket = self._bracket(tournament["id"])
        match = bracket["rounds"][0]["matches"][0]

        new_time = (timezone.now() + timedelta(days=1)).replace(microsecond=0).isoformat()
        self.client.force_authenticate(self.player)
        denied = self.client.patch(f"/api/matches/{match['id']}/", {"scheduled_at": new_time}, format="json")
        self.assertEqual(denied.status_code, 403)

        self.client.force_authenticate(self.organizer)
        updated = self.client.patch(f"/api/matches/{match['id']}/", {"scheduled_at": new_time}, format="json")
        self.assertEqual(updated.status_code, 200, updated.data)
        self.assertIsNotNone(updated.data["scheduled_at"])

        # Пока матч не сыгран, турнир нельзя завершить вручную
        cannot_complete = self.client.post(f"/api/tournaments/{tournament['id']}/complete/")
        self.assertEqual(cannot_complete.status_code, 400)
        self.assertIn("незавершённые", cannot_complete.data["detail"])

        # Последний матч кругового турнира завершает турнир автоматически
        self.assertEqual(self._report(match["id"], 2, 1).status_code, 200)
        detail = self.client.get(f"/api/tournaments/{tournament['id']}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["status"], "completed")
        self.assertEqual(detail.data["champion"]["short_name"], "ALF")
        self.assertEqual(detail.data["finished_matches_count"], 1)

        # Расписание завершённого матча менять нельзя
        locked = self.client.patch(f"/api/matches/{match['id']}/", {"scheduled_at": new_time}, format="json")
        self.assertEqual(locked.status_code, 400)


class AuthFlowTests(APITestCase):
    def test_register_login_me_logout(self):
        client = self.client
        csrf = client.get("/api/auth/csrf/")
        self.assertEqual(csrf.status_code, 200)

        registered = client.post(
            "/api/auth/register/",
            {"username": "newbie", "password": "strongpass1", "email": "new@example.com", "first_name": "Новичок"},
            format="json",
        )
        self.assertEqual(registered.status_code, 201, registered.data)
        self.assertEqual(registered.data["full_name"], "Новичок")

        duplicate = client.post(
            "/api/auth/register/", {"username": "newbie", "password": "strongpass1"}, format="json"
        )
        self.assertEqual(duplicate.status_code, 400)

        logged_in = client.post(
            "/api/auth/login/", {"username": "newbie", "password": "strongpass1"}, format="json"
        )
        self.assertEqual(logged_in.status_code, 200)

        me = client.get("/api/auth/me/")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data["username"], "newbie")

        logged_out = client.post("/api/auth/logout/")
        self.assertEqual(logged_out.status_code, 200)
        me_after = client.get("/api/auth/me/")
        self.assertEqual(me_after.status_code, 401)
