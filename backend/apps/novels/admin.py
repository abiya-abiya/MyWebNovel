from django.contrib import admin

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


@admin.register(Novel)
class NovelAdmin(admin.ModelAdmin):
    list_display = ["original_title", "original_language", "status", "created_by", "created_at"]
    list_filter = ["status", "original_language"]
    search_fields = ["original_title", "slug"]
    autocomplete_fields = ["created_by"]
    filter_horizontal = ["genres"]
    inlines = [NovelAuthorInline]
    ordering = ["-created_at"]


@admin.register(Edition)
class EditionAdmin(admin.ModelAdmin):
    # Until milestone 4, an admin publishes an edition here by changing its state.
    list_display = ["title", "language", "state", "rights_basis", "owner", "published_at"]
    list_filter = ["state", "rights_basis", "language"]
    list_select_related = ["language", "owner"]
    search_fields = ["title", "novel__original_title"]
    autocomplete_fields = ["novel", "owner"]
    readonly_fields = ["published_at"]
    inlines = [EditionTranslatorInline]
    ordering = ["-created_at"]


@admin.register(Chapter)
class ChapterAdmin(admin.ModelAdmin):
    list_display = ["__str__", "edition", "state", "published_at"]
    list_filter = ["state"]
    list_select_related = ["edition__language"]
    search_fields = ["title", "edition__title"]
    autocomplete_fields = ["edition"]
    readonly_fields = ["published_at", "updated_at"]
