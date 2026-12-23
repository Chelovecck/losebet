from django.contrib import admin

from .models import Match, Registration, Team, TeamMember, Tournament


class TeamMemberInline(admin.TabularInline):
    model = TeamMember
    extra = 0
    autocomplete_fields = ["user"]


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ["id", "name", "tag", "captain", "created_at"]
    search_fields = ["name", "tag", "captain__username"]
    autocomplete_fields = ["captain"]
    inlines = [TeamMemberInline]


@admin.register(Tournament)
class TournamentAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "title",
        "game",
        "format",
        "participant_type",
        "status",
        "max_participants",
        "starts_at",
        "champion",
    ]
    list_filter = ["status", "format", "participant_type", "game"]
    search_fields = ["title", "description"]
    autocomplete_fields = ["created_by"]
    date_hierarchy = "created_at"


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    list_display = ["id", "tournament", "team", "player", "status", "seed", "created_at", "reviewed_by"]
    list_filter = ["status", "tournament"]
    search_fields = ["tournament__title", "team__name", "player__username"]
    autocomplete_fields = ["tournament", "team", "player", "reviewed_by"]


@admin.register(Match)
class MatchAdmin(admin.ModelAdmin):
    list_display = [
        "id",
        "tournament",
        "round_number",
        "position",
        "participant1",
        "score1",
        "score2",
        "participant2",
        "status",
        "winner",
    ]
    list_filter = ["status", "tournament"]
    search_fields = ["tournament__title", "participant1__team__name", "participant2__team__name"]
    autocomplete_fields = ["tournament", "participant1", "participant2", "winner", "reported_by", "next_match"]
