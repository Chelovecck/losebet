from django.urls import path

from .views import AuthViewSet, RegisterViewSet

auth_login = AuthViewSet.as_view({"post": "login"})
auth_logout = AuthViewSet.as_view({"post": "logout"})
auth_me = AuthViewSet.as_view({"get": "me"})
auth_csrf = AuthViewSet.as_view({"get": "csrf"})
auth_register = RegisterViewSet.as_view({"post": "create"})

urlpatterns = [
    path("login/", auth_login, name="auth-login"),
    path("logout/", auth_logout, name="auth-logout"),
    path("me/", auth_me, name="auth-me"),
    path("csrf/", auth_csrf, name="auth-csrf"),
    path("register/", auth_register, name="auth-register"),
]
