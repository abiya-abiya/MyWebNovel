from django.contrib import admin, messages
from django.db.models import Case, Value, When
from django.urls import reverse
from django.utils.html import format_html
from rest_framework.exceptions import APIException

from apps.novels import review
from apps.novels.models import Chapter, Edition

from .models import Comment, Report


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    """Comments are hidden, not deleted, so the number next to a paragraph stays correct."""

    list_display = ["__str__", "user", "is_hidden", "is_deleted", "created_at"]
    list_filter = ["is_hidden", "is_deleted"]
    list_select_related = ["user"]
    search_fields = ["body", "user__username"]
    fields = ["body", "user", "chapter", "is_hidden", "is_deleted", "like_count", "created_at", "edited_at"]
    readonly_fields = fields
    ordering = ["-created_at"]
    actions = ["hide", "show"]

    @admin.display
    def chapter(self, comment):
        return comment.paragraph.chapter

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    @admin.action(description="Hide from readers", permissions=["change"])
    def hide(self, request, comments):
        for comment in comments:
            comment.set_visibility(is_hidden=True)

    @admin.action(description="Show again", permissions=["change"])
    def show(self, request, comments):
        for comment in comments:
            comment.set_visibility(is_hidden=False)


def set_hidden(target, hidden):
    """Hide the reported thing from readers, or show it again. True when something changed."""
    if isinstance(target, Comment):
        target.set_visibility(is_hidden=hidden)
        return True
    if isinstance(target, Edition):
        review.move(target.pk, "hidden" if hidden else "published", review.ADMIN_MOVES)
        return True
    if isinstance(target, Chapter):
        old, new = ("published", "hidden") if hidden else ("hidden", "published")
        return bool(Chapter.objects.filter(pk=target.pk, state=old).update(state=new))
    return False  # A profile. The admin suspends its user, or changes the profile.


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    """Open reports come first, and copyright before all others."""

    list_display = ["reason", "target_link", "status", "created_at", "handled_by"]
    list_filter = ["status", "reason"]
    list_select_related = ["edition__language", "chapter", "comment", "profile", "handled_by"]
    fields = [
        "reason", "target_link", "details", "reporter", "reporter_email", "status", "admin_note", "handled_by",
        "handled_at", "created_at",
    ]  # fmt: skip
    readonly_fields = [name for name in fields if name != "admin_note"]
    ordering = [
        Case(When(status="open", then=Value(0)), default=Value(1)),
        Case(When(reason="copyright", then=Value(0)), default=Value(1)),
        "-created_at",
    ]
    actions = ["hide_content", "show_content", "accept", "decline"]

    def has_add_permission(self, request):
        return False

    @admin.display(description="Reported")
    def target_link(self, report):
        target = report.target
        url = reverse(f"admin:{target._meta.app_label}_{target._meta.model_name}_change", args=[target.pk])
        return format_html('{}: <a href="{}">{}</a>', target._meta.verbose_name.capitalize(), url, target)

    def change_content(self, request, reports, hidden):
        for report in reports:
            try:
                changed = set_hidden(report.target, hidden)
            except APIException as error:
                messages.error(request, f"{report}: {error.detail}")
            else:
                if changed:
                    self.log_change(request, report, "Content hidden." if hidden else "Content shown again.")
                    messages.success(request, f"{report}: {'hidden from readers' if hidden else 'shown again'}.")
                else:
                    messages.warning(request, f"{report}: nothing changed. Open it and change it by hand.")

    @admin.action(description="1. Hide the content while you check it", permissions=["change"])
    def hide_content(self, request, reports):
        self.change_content(request, reports, True)

    @admin.action(description="2. Accept the report (the content stays as it is now)", permissions=["change"])
    def accept(self, request, reports):
        self.close(request, reports, Report.Status.ACCEPTED)

    @admin.action(description="2. Decline the report (the content stays as it is now)", permissions=["change"])
    def decline(self, request, reports):
        self.close(request, reports, Report.Status.DECLINED)

    @admin.action(description="3. Show the content again", permissions=["change"])
    def show_content(self, request, reports):
        self.change_content(request, reports, False)

    def close(self, request, reports, status):
        for report in reports:
            report.close(status, request.user)
            self.log_change(request, report, f"Report {status}.")
