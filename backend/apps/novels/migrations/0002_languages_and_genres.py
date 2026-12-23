from django.db import migrations

# The first rows. After this, admins change them in the admin panel.
LANGUAGES = [
    ("uz", "Oʻzbekcha", True),
    ("en", "English", True),
    ("ru", "Русский", True),
    # Only as the original language of a novel.
    ("zh", "中文", False),
    ("ja", "日本語", False),
    ("ko", "한국어", False),
]
GENRES = [
    ("fantasy", "Fentezi", "Fantasy", "Фэнтези"),
    ("romance", "Romantika", "Romance", "Романтика"),
    ("adventure", "Sarguzasht", "Adventure", "Приключения"),
    ("science-fiction", "Ilmiy fantastika", "Science fiction", "Научная фантастика"),
    ("mystery", "Detektiv", "Mystery", "Детектив"),
    ("historical", "Tarixiy", "Historical", "Историческое"),
    ("drama", "Drama", "Drama", "Драма"),
    ("comedy", "Komediya", "Comedy", "Комедия"),
    ("horror", "Dahshat", "Horror", "Ужасы"),
    ("slice-of-life", "Kundalik hayot", "Slice of life", "Повседневность"),
]


def add_rows(apps, schema_editor):
    Language = apps.get_model("novels", "Language")
    Genre = apps.get_model("novels", "Genre")
    for code, name, is_active in LANGUAGES:
        Language.objects.create(code=code, name=name, is_active=is_active)
    for slug, uz, en, ru in GENRES:
        Genre.objects.create(slug=slug, name_uz=uz, name_en=en, name_ru=ru)


class Migration(migrations.Migration):
    dependencies = [("novels", "0001_initial")]

    operations = [migrations.RunPython(add_rows, migrations.RunPython.noop)]
