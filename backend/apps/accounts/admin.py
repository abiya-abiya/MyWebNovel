from django.contrib import admin, messages
from django.contrib.admin.helpers import ACTION_CHECKBOX_NAME
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from django.template.response import TemplateResponse

from apps.core.images import replace_image

from .merge import merge_profiles
from .models import Profile, User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ["username", "email", "is_email_verified", "is_active", "is_staff"]
    list_filter = ["is_email_verified", "is_active", "is_staff"]
    search_fields = ["username", "email"]
    ordering = ["-date_joined"]
    readonly_fields = ["last_login", "date_joined"]
    fieldsets = [
        (None, {"fields": ["email", "username", "password"]}),
        ("Settings", {"fields": ["is_email_verified", "site_language"]}),
        ("Permissions", {"fields": ["is_active", "is_staff", "is_superuser", "groups", "user_permissions"]}),
        ("Dates", {"fields": ["last_login", "date_joined"]}),
    ]
    add_fieldsets = [
        (None, {"fields": ["email", "username", "usable_password", "password1", "password2"]}),
    ]


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    actions = ["remove_avatar", "merge"]
    readonly_fields = ["avatar"]
    list_display = ["display_name", "slug", "user", "created_at"]
    search_fields = ["display_name", "slug"]
    autocomplete_fields = ["user", "created_by"]
    ordering = ["-created_at"]

    @admin.action(description="Remove the picture", permissions=["change"])
    def remove_avatar(self, request, profiles):
        for profile in profiles:
            replace_image(profile, "avatar")

    @admin.action(description="Merge two profiles of one person", permissions=["change", "delete"])
    def merge(self, request, profiles):
        # The profile with an account stays. When neither has one, the older profile stays.
        profiles = sorted(profiles, key=lambda profile: (profile.user_id is None, profile.pk))
        if len(profiles) != 2 or profiles[1].user_id:
            messages.error(request, "Choose exactly two profiles. At most one of them may have an account.")
            return None
        keep, remove = profiles
        if "confirmed" not in request.POST:
            context = {**self.admin_site.each_context(request), "title": "Merge two profiles", "opts": self.opts}
            context |= {"keep": keep, "remove": remove, "action_name": ACTION_CHECKBOX_NAME}
            return TemplateResponse(request, "admin/accounts/profile/merge.html", context)
        merge_profiles(keep, remove)
        self.log_change(request, keep, f"Merged with {remove}.")
        messages.success(request, f"The works of {remove} now belong to {keep}.")
        return None
