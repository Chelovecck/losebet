from rest_framework import permissions


def is_organizer(user):
    return bool(user and user.is_authenticated and (user.is_staff or user.is_superuser))


class IsOrganizer(permissions.BasePermission):
    """Только организатор турниров (staff / суперпользователь)."""

    message = "Недостаточно прав: действие доступно только организатору турниров."

    def has_permission(self, request, view):
        return is_organizer(request.user)


class IsCaptainOrOrganizer(permissions.BasePermission):
    """Капитан команды или организатор."""

    message = "Недостаточно прав: управлять командой может только её капитан или организатор."

    def has_object_permission(self, request, view, obj):
        if is_organizer(request.user):
            return True
        return obj.captain_id == request.user.id
