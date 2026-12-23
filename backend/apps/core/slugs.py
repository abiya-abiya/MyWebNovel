import secrets

from django.utils.text import slugify

# Django's slugify drops Cyrillic letters, so Russian names are written in Latin first.
CYRILLIC = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo", "ж": "zh", "з": "z", "и": "i", "й": "y",
    "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u", "ф": "f",
    "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch", "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    "ў": "o", "қ": "q", "ғ": "g", "ҳ": "h",
}  # fmt: skip


def to_slug(text):
    return slugify(text.lower().translate(str.maketrans(CYRILLIC)))


def free_slug(model, text):
    """A slug for a new row. Adds a random end when the slug is empty (Chinese, for example) or taken."""
    base = to_slug(text)[:60].strip("-_")
    slug = base or f"{model._meta.model_name}-{secrets.token_hex(4)}"
    while model._default_manager.filter(slug=slug).exists():
        slug = f"{base or model._meta.model_name}-{secrets.token_hex(4)}"
    return slug
