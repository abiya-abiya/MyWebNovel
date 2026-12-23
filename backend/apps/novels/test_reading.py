from io import BytesIO

from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test.client import BOUNDARY, MULTIPART_CONTENT, encode_multipart
from PIL import Image

from apps.accounts.models import Profile
from apps.accounts.tokens import start_login
from apps.core.images import MAX_SIZE
from apps.novels.models import Chapter, Edition, Genre, Novel, NovelAuthor, Paragraph
from apps.novels.tests import NovelTestCase


class ReadingTestCase(NovelTestCase):
    def setUp(self):
        super().setUp()
        self.publish(self.uz)

    def chapter(self, number, edition=None, state="published", text="Salom"):
        chapter = Chapter.objects.create(edition=edition or self.uz, number=number, state=state, title=f"T{number}")
        Paragraph.objects.create(chapter=chapter, position=0, text=text)
        return chapter

    def novel_with(self, title, author="Kimdir", state="published", language="uz", **extra):
        novel = Novel.objects.create(original_title=title, original_language=self.lang("uz"), **extra)
        NovelAuthor.objects.create(novel=novel, profile=Profile.objects.create(display_name=author))
        Edition.objects.create(
            novel=novel, language=self.lang(language), title=f"{title} {language}", owner=self.ali, state=state,
            rights_basis="own_work",
        )  # fmt: skip
        return novel


class CatalogueTests(ReadingTestCase):
    def slugs(self, query=""):
        response = self.call("get", f"novels{query}")
        self.assertEqual(response.status_code, 200, response.content)
        return [row["slug"] for row in response.json()["results"]]

    def test_drafts_are_a_secret_in_every_search(self):
        for state in ["draft", "pending", "rejected", "hidden"]:
            Edition.objects.update(state=state)
            for query in ["", "?search=Title", "?search=Yong", "?language=uz", "?sort=updated"]:
                with self.subTest(state=state, query=query):
                    self.assertEqual(self.slugs(query), [])
        # The Uzbek edition is public. The title of the English draft must not be found.
        Edition.objects.update(state="published")
        self.make_edition("en", self.vali)
        self.assertEqual(self.slugs("?search=Title en"), [])
        self.assertEqual(self.slugs("?language=en"), [])
        self.assertEqual(self.slugs("?search=Title uz"), ["condor"])

    def test_search_by_title_and_author(self):
        self.novel_with("Oʻtkan kunlar", "Abdulla Qodiriy")
        self.novel_with("Война и мир", "Лев Толстой")
        cases = {
            "o'tkan": "otkan-kunlar", "OʻTKAN": "otkan-kunlar", "o’tkan": "otkan-kunlar", "otkan kun": "otkan-kunlar",
            "qodiriy": "otkan-kunlar", "война": "voyna-i-mir", "толст": "voyna-i-mir", "tolstoy": "voyna-i-mir",
            "射鵰": "condor",
        }  # fmt: skip
        for search, slug in cases.items():
            with self.subTest(search=search):
                response = self.client.get("/api/v1/novels", {"search": search})
                self.assertEqual([row["slug"] for row in response.json()["results"]], [slug])
        for search in [".*", "(", "[x", "\\", "%", "_", "x|a", "{1,9}"]:
            with self.subTest(search=search):
                self.assertEqual(self.client.get("/api/v1/novels", {"search": search}).json()["results"], [])

    def test_filters_and_each_novel_once(self):
        self.publish(self.make_edition("en", self.vali))
        NovelAuthor.objects.create(novel=self.novel, profile=Profile.objects.create(display_name="Title Yong"))
        self.novel.genres.set(Genre.objects.filter(slug__in=["drama", "fantasy"]))
        self.novel_with("Boshqa", status="completed")
        self.assertEqual(self.slugs("?search=Title"), ["condor"])
        self.assertEqual(self.slugs("?genre=drama&language=en&status=ongoing"), ["condor"])
        self.assertEqual(self.slugs("?status=completed"), ["boshqa"])
        self.assertEqual(self.slugs("?genre=nothing"), [])
        for query, field in [("?sort=best", "sort"), ("?status=x", "status")]:
            self.assertError(self.call("get", f"novels{query}"), 400, "invalid_choice", field)

    def test_sorting(self):
        second = self.novel_with("Ikkinchi", like_count=5)
        self.novel_with("Uchinchi")
        self.assertEqual(self.slugs(), ["uchinchi", "ikkinchi", "condor"])
        self.assertEqual(self.slugs("?sort=likes"), ["ikkinchi", "uchinchi", "condor"])
        self.chapter(1, second.editions.get())
        self.chapter(1)
        # A draft chapter is not an update.
        self.chapter(2, second.editions.get(), state="draft")
        self.assertEqual(self.slugs("?sort=updated"), ["condor", "ikkinchi", "uchinchi"])


class ReaderTests(ReadingTestCase):
    def read(self, number, lang="uz"):
        return self.call("get", f"novels/condor/{lang}/chapters/{number}")

    def test_guest_reads_and_switches_language(self):
        en = self.make_edition("en", self.vali)
        self.publish(en)
        first = self.chapter(1, text="**Salom**")
        Paragraph.objects.create(chapter=first, position=1, text="Removed", is_removed=True)
        self.chapter(2, state="draft")
        self.chapter(3, state="hidden")
        self.chapter(4)
        self.chapter(1, en)
        self.chapter(4, en, state="draft")

        chapter = self.read(1).json()
        self.assertEqual((chapter["previous"], chapter["next"], chapter["languages"]), (None, 4, ["uz", "en"]))
        self.assertEqual([row["text"] for row in chapter["paragraphs"]], ["**Salom**"])
        chapter = self.read(4).json()
        self.assertEqual((chapter["previous"], chapter["next"], chapter["languages"]), (1, None, ["uz"]))
        rows = self.call("get", "novels/condor/uz/chapters").json()
        self.assertEqual([row["number"] for row in rows], [1, 4])
        for number, lang in [(2, "uz"), (3, "uz"), (4, "en"), (1, "ru"), (99999999999999999999, "uz")]:
            with self.subTest(number=number, lang=lang):
                self.assertEqual(self.read(number, lang).status_code, 404)

    def test_chapters_of_a_closed_edition_are_a_secret(self):
        self.chapter(1)
        for state in ["draft", "pending", "rejected", "hidden"]:
            Edition.objects.update(state=state)
            with self.subTest(state=state):
                self.assertEqual(self.read(1).status_code, 404)
                self.assertEqual(self.call("get", "novels/condor/uz/chapters").status_code, 404)


def picture(size=(40, 30), kind="PNG", **extra):
    file = BytesIO()
    Image.new("RGB", size, "red").save(file, kind, **extra)
    return file.getvalue()


class PictureTests(NovelTestCase):
    def send(self, path, content, user, name="a.png"):
        headers = {"Authorization": f"Bearer {start_login(user).access}"}
        body = encode_multipart(BOUNDARY, {"image": SimpleUploadedFile(name, content)})
        with self.captureOnCommitCallbacks(execute=True):
            return self.client.put(f"/api/v1/{path}", body, content_type=MULTIPART_CONTENT, headers=headers)

    def test_every_picture_is_made_new(self):
        exif = Image.Exif()
        exif[0x010E] = "secret place"
        response = self.send("me/profile/avatar", picture(kind="JPEG", exif=exif), self.ali, "../../x.html")
        first = response.json()["image"]
        self.assertRegex(first, r"^/media/avatars/[0-9a-f-]{36}\.webp$")
        saved = default_storage.open(first.removeprefix("/media/")).read()
        self.assertNotIn(b"secret", saved)
        self.assertEqual(Image.open(BytesIO(saved)).size, (256, 256))
        self.assertEqual(self.call("get", "profiles/ali").json()["avatar"], first)

        second = self.send("me/profile/avatar", picture(), self.ali).json()["image"]
        self.assertFalse(default_storage.exists(first.removeprefix("/media/")))
        with self.captureOnCommitCallbacks(execute=True):
            self.assertEqual(self.call("delete", "me/profile/avatar", user=self.ali).status_code, 204)
        self.assertFalse(default_storage.exists(second.removeprefix("/media/")))
        self.assertEqual(self.call("get", "me", user=self.ali).json()["profile"]["avatar"], "")

    def test_wrong_files_are_refused(self):
        svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
        cases = [
            (svg, "image_type"), (b"\x89PNG\r\n\x1a\n broken", "image_type"), (picture()[:60], "image_type"),
            (picture(kind="GIF"), "image_type"), (picture((6000, 5001)), "image_too_large"),
            (picture() + b"x" * MAX_SIZE, "file_too_big"),
        ]  # fmt: skip
        for content, code in cases:
            with self.subTest(code=code, start=content[:8]):
                self.assertError(self.send("me/profile/avatar", content, self.ali), 400, code, "image")

    def test_only_the_creator_changes_the_cover(self):
        path = "novels/condor/cover"
        self.assertEqual(self.send(path, picture(), self.vali).status_code, 404)  # Not public yet.
        self.publish(self.uz)
        self.assertEqual(self.send(path, picture(), self.vali).status_code, 403)
        self.assertEqual(self.call("delete", path, user=self.vali).status_code, 403)
        self.assertEqual(self.call("put", path).status_code, 401)
        cover = self.send(path, picture(), self.ali).json()["image"]
        self.assertEqual(self.call("get", "novels").json()["results"][0]["cover"], cover)
        self.novel.refresh_from_db()
        with self.captureOnCommitCallbacks(execute=True):
            self.novel.delete()
        self.assertFalse(default_storage.exists(cover.removeprefix("/media/")))
