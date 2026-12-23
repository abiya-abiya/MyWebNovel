import re

APOSTROPHES = "['`ʻʼ‘’]"


def loose_pattern(text):
    """A regular expression for a search. "o'tkan", "oʻtkan" and "otkan" all find "Oʻtkan"."""
    # PostgreSQL does not accept the zero character.
    letters = re.sub(APOSTROPHES, "", text.replace("\0", "").strip()[:100])
    return "".join(re.escape(letter) + f"{APOSTROPHES}?" * letter.isalpha() for letter in letters)
