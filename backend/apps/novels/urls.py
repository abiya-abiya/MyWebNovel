from django.urls import path

from . import views

urlpatterns = [
    path("languages", views.LanguageListView.as_view()),
    path("genres", views.GenreListView.as_view()),
    path("profiles/<slug:slug>/works", views.WorkListView.as_view()),
    path("novels", views.NovelCreateView.as_view()),
    path("novels/<slug:slug>", views.NovelView.as_view()),
    # This one stands before <lang>, so "editions" is not read as a language.
    path("novels/<slug:slug>/editions", views.EditionCreateView.as_view()),
    path("novels/<slug:slug>/<slug:lang>", views.EditionView.as_view()),
    path("me/editions", views.MyEditionListView.as_view()),
    path("editions/<int:pk>", views.MyEditionView.as_view()),
    path("editions/<int:pk>/chapters", views.MyChapterListView.as_view()),
    path("chapters/<int:pk>", views.MyChapterView.as_view()),
    path("chapters/<int:pk>/publish", views.PublishChapterView.as_view()),
    path("chapters/<int:pk>/unpublish", views.UnpublishChapterView.as_view()),
]
