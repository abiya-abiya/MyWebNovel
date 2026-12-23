from django.urls import path

from . import views

urlpatterns = [
    path("paragraphs/<uuid:pk>/comments", views.CommentListView.as_view()),
    path("comments/<int:pk>", views.CommentView.as_view()),
    path("comments/<int:pk>/replies", views.ReplyListView.as_view()),
    path("comments/<int:pk>/like", views.CommentLikeView.as_view()),
    path("novels/<slug:slug>/like", views.NovelLikeView.as_view()),
    path("novels/<slug:slug>/mine", views.MineView.as_view()),
    path("me/library", views.LibraryView.as_view()),
    path("me/library/<slug:slug>", views.LibraryItemView.as_view()),
    path("me/notifications", views.NotificationListView.as_view()),
    path("me/notifications/unread-count", views.UnreadCountView.as_view()),
    path("me/notifications/read", views.ReadView.as_view()),
    path("reports", views.ReportView.as_view()),
]
