from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from django.template.response import TemplateResponse
from django.urls import path, reverse
from django.utils.html import format_html, format_html_join
from rest_framework.exceptions import APIException, ValidationError

from apps.core.images import replace_image

from . import proofs, review
from .models import Chapter, Edition, EditionTranslator, Genre, Language, Novel, NovelAuthor


class NovelAuthorInline(admin.TabularInline):
    model = NovelAuthor
    autocomplete_fields = ["profile"]
    extra = 0
    min_num = 1
    validate_min = True


class EditionTranslatorInline(admin.TabularInline):
    model = EditionTranslator
    autocomplete_fields = ["profile"]
    extra = 0


@admin.register(Language)
class LanguageAdmin(admin.ModelAdmin):
    list_display = ["name", "code", "is_active"]


@admin.register(Genre)
class GenreAdmin(admin.ModelAdmin):
    list_display = ["name_en", "name_uz", "name_ru", "slug"]


@admin.action(description="Remove the cover", permissions=["change"])
def remove_cover(modeladmin, request, novels):
    for novel in novels:
        replace_image(novel, "cover")


@admin.register(Novel)
class NovelAdmin(admin.ModelAdmin):
    actions = [remove_cover]
    readonly_fields = ["cover", "like_count"]
    list_display = ["original_title", "original_language", "status", "created_by", "created_at"]
    list_filter = ["status", "original_language"]
    search_fields = ["original_title", "slug"]
    autocomplete_fields = ["created_by"]
    filter_horizontal = ["genres"]
    inlines = [NovelAuthorInline]
    ordering = ["-created_at"]


@admin.register(Edition)
class EditionAdmin(admin.ModelAdmin):
    """The state changes only on the review page, so the rules in review.py always work."""

    list_display = ["title", "language", "state", "rights_basis", "owner", "published_at", "review_link"]
    list_filter = ["state", "rights_basis", "language"]
    list_select_related = ["language", "owner"]
    search_fields = ["title", "novel__original_title"]
    autocomplete_fields = ["novel", "owner"]
    readonly_fields = ["state", "review_link", "rejection_reason", "published_at"]
    inlines = [EditionTranslatorInline]
    ordering = ["-created_at"]

    def get_urls(self):
        return [
            path("<int:pk>/review/", self.admin_site.admin_view(self.review), name="novels_edition_review"),
            path("<int:pk>/proof/", self.admin_site.admin_view(self.proof), name="novels_edition_proof"),
            *super().get_urls(),
        ]

    @admin.display(description="Review")
    def review_link(self, edition):
        if not edition.pk:
            return "-"
        url = reverse("admin:novels_edition_review", args=[edition.pk])
        return format_html('<a href="{}">Open the review page</a>', url)

    def find(self, request, pk):
        edition = self.get_object(request, str(pk))
        # admin_view only checks that the person may open the admin panel.
        if not self.has_change_permission(request, edition):
            raise PermissionDenied
        return edition

    def proof(self, request, pk):
        edition = self.find(request, pk)
        return proofs.download(edition) if edition else self.gone(request, pk)

    def gone(self, request, pk):
        return self._get_obj_does_not_exist_redirect(request, self.opts, str(pk))

    def review(self, request, pk):
        edition = self.find(request, pk)
        if edition is None:
            return self.gone(request, pk)
        if request.method == "POST":
            self.decide(request, edition)
            return redirect("admin:novels_edition_review", pk)
        moves = {
            "published": ("Approve and publish" if edition.state == "pending" else "Show again", "default"),
            "rejected": ("Reject", ""),
            "hidden": ("Hide from readers", ""),
        }
        context = {
            **self.admin_site.each_context(request),
            "title": f"Review: {edition}",
            "opts": self.opts,
            "edition": edition,
            "chapters": edition.chapters.all(),
            "decisions": [
                {"state": new, "label": moves[new][0], "css": moves[new][1]}
                for old, new in sorted(review.ADMIN_MOVES)
                if old == edition.state
            ],
            "needs_reason": edition.state == "pending",
        }
        return TemplateResponse(request, "admin/novels/edition/review.html", context)

    def decide(self, request, edition):
        decision = request.POST.get("decision", "")
        try:
            review.move(edition.pk, decision, review.ADMIN_MOVES, request.POST.get("reason", ""))
        except ValidationError as error:
            for texts in error.detail.values():
                messages.error(request, " ".join(texts))
        except APIException as error:
            messages.error(request, error.detail)
        else:
            self.log_change(request, edition, f"Changed the state to {decision}.")
            messages.success(request, f"The state is now: {decision}.")


@admin.register(Chapter)
class ChapterAdmin(admin.ModelAdmin):
    list_display = ["__str__", "edition", "state", "published_at"]
    list_filter = ["state"]
    list_select_related = ["edition__language"]
    search_fields = ["title", "edition__title"]
    autocomplete_fields = ["edition"]
    readonly_fields = ["text", "published_at", "updated_at"]

    @admin.display
    def text(self, chapter):
        paragraphs = chapter.paragraphs.filter(is_removed=False) if chapter.pk else []
        return format_html_join("", "<p>{}</p>", ([paragraph.text] for paragraph in paragraphs)) or "-"
