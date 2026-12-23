from django.urls import path

from . import views

urlpatterns = [
    path("auth/register", views.RegisterView.as_view()),
    path("auth/login", views.LoginView.as_view()),
    path("auth/refresh", views.RefreshView.as_view()),
    path("auth/logout", views.LogoutView.as_view()),
    path("auth/verify-email", views.VerifyEmailView.as_view()),
    path("auth/verify-email/resend", views.ResendVerifyEmailView.as_view()),
    path("auth/password/forgot", views.ForgotPasswordView.as_view()),
    path("auth/password/reset", views.ResetPasswordView.as_view()),
    path("auth/password/change", views.ChangePasswordView.as_view()),
    path("auth/email/change", views.ChangeEmailView.as_view()),
    path("auth/email/confirm", views.ConfirmEmailView.as_view()),
    path("me", views.MeView.as_view()),
    path("me/profile", views.MyProfileView.as_view()),
    path("me/profile/avatar", views.MyAvatarView.as_view()),
    path("profiles", views.ProfileListView.as_view()),
    path("profiles/<slug:slug>", views.ProfileView.as_view()),
]
