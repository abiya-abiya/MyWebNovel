from uuid import uuid4

from apps.novels.models import Chapter, Edition, Paragraph
from apps.novels.tests import NovelTestCase


class ChapterTestCase(NovelTestCase):
    def setUp(self):
        super().setUp()
        self.chapter = Chapter.objects.create(edition=self.uz, number=1)
        self.path = f"chapters/{self.chapter.pk}"
        self.a, self.b, self.c = (self.paragraph(text, n) for n, text in enumerate(["A", "B", "C"]))

    def paragraph(self, text, position=0, chapter=None, **extra):
        chapter = chapter or self.chapter
        return Paragraph.objects.create(chapter=chapter, position=position, text=text, **extra).id

    def comment_on(self, *ids):
        Paragraph.objects.filter(id__in=ids).update(comment_count=2)

    def save(self, *rows, user=None, **extra):
        """Save the chapter with these (id, text) rows."""
        self.chapter.refresh_from_db()
        data = {
            "number": 1, "title": "T", "updated_at": self.chapter.updated_at.isoformat(),
            "paragraphs": [{"id": str(id), "text": text} for id, text in rows], **extra,
        }  # fmt: skip
        return self.call("put", self.path, data, user or self.ali)

    def assertText(self, response, *rows):
        self.assertEqual(response.status_code, 200, response.content)
        expected = [{"id": str(id), "text": text} for id, text in rows]
        self.assertEqual(response.json()["paragraphs"], expected)
        self.assertEqual(self.call("get", self.path, user=self.ali).json()["paragraphs"], expected)

    def comments(self, id):
        return Paragraph.objects.get(id=id).comment_count


class ParagraphTableTests(ChapterTestCase):
    """One test for each row of the table in docs/02, section 4."""

    def test_text_edited_or_paragraph_moved(self):
        self.comment_on(self.a)
        rows = [(self.c, "C"), (self.a, "A changed"), (self.b, "B")]
        self.assertText(self.save(*rows), *rows)
        self.assertEqual(self.comments(self.a), 2)

    def test_new_paragraph(self):
        new = uuid4()
        self.comment_on(self.a)
        rows = [(new, "New at the top"), (self.a, "A"), (self.b, "B"), (self.c, "C")]
        self.assertText(self.save(*rows), *rows)
        self.assertEqual((self.comments(new), self.comments(self.a)), (0, 2))

    def test_paragraph_split_in_two(self):
        # The editor sends the old ID with the first half. frontend/src/lib/paragraphs.test.ts checks that.
        second = uuid4()
        Paragraph.objects.filter(id=self.a).update(text="One two", comment_count=2)
        rows = [(self.a, "One"), (second, "two"), (self.b, "B"), (self.c, "C")]
        self.assertText(self.save(*rows), *rows)
        self.assertEqual((self.comments(self.a), self.comments(second)), (2, 0))

    def test_two_paragraphs_joined(self):
        self.comment_on(self.a, self.b)
        rows = [(self.a, "A B"), (self.c, "C")]
        self.assertText(self.save(*rows), *rows)
        self.assertEqual(self.comments(self.a), 2)
        self.assertTrue(Paragraph.objects.get(id=self.b).is_removed)

    def test_paragraph_deleted_without_comments(self):
        rows = [(self.a, "A"), (self.c, "C")]
        self.assertText(self.save(*rows), *rows)
        self.assertFalse(Paragraph.objects.filter(id=self.b).exists())

    def test_paragraph_deleted_with_comments(self):
        self.comment_on(self.b)
        rows = [(self.a, "A"), (self.c, "C")]
        self.assertText(self.save(*rows), *rows)
        removed = Paragraph.objects.get(id=self.b)
        self.assertEqual((removed.is_removed, removed.text, removed.comment_count), (True, "B", 2))
        # The author presses "undo" and saves again.
        rows.insert(1, (self.b, "B"))
        self.assertText(self.save(*rows), *rows)
        self.assertEqual(self.comments(self.b), 2)


class SaveTests(ChapterTestCase):
    def test_paragraph_of_another_chapter_is_refused_and_not_changed(self):
        other_edition = Chapter.objects.create(edition=self.make_edition("en", self.vali), number=1)
        same_edition = Chapter.objects.create(edition=self.uz, number=2)
        for chapter in [other_edition, same_edition]:
            for is_removed in [False, True]:
                with self.subTest(chapter=chapter, is_removed=is_removed):
                    foreign = self.paragraph("Not yours", chapter=chapter, is_removed=is_removed)
                    response = self.save((self.a, "Changed"), (foreign, "Stolen"))
                    self.assertError(response, 400, "wrong_chapter", "paragraphs")
                    row = Paragraph.objects.get(id=foreign)
                    self.assertEqual((row.text, row.chapter), ("Not yours", chapter))
        self.assertEqual(Paragraph.objects.get(id=self.a).text, "A")
        self.assertEqual(self.chapter.paragraphs.count(), 3)

    def test_second_tab_cannot_overwrite_the_first(self):
        old = self.call("get", self.path, user=self.ali).json()["updated_at"]
        self.assertEqual(self.save((self.a, "First tab"), updated_at=old).status_code, 200)
        self.assertError(self.save((self.a, "Second tab"), updated_at=old), 409, "chapter_changed")
        self.assertEqual(Paragraph.objects.get(id=self.a).text, "First tab")

    def test_publishing_does_not_open_a_way_to_overwrite(self):
        old = self.call("get", self.path, user=self.ali).json()["updated_at"]
        new = self.save((self.a, "First tab"), updated_at=old).json()["updated_at"]
        for step in ["publish", "unpublish"]:
            answer = self.call("post", f"{self.path}/{step}", user=self.ali).json()
            self.assertEqual(answer["updated_at"], new)
            self.assertError(self.save((self.a, "Second tab"), updated_at=old), 409, "chapter_changed")
        self.assertEqual(Paragraph.objects.get(id=self.a).text, "First tab")

    def test_the_answer_of_each_change_can_be_used_for_the_next_save(self):
        stamp = self.save((self.a, "A")).json()["updated_at"]
        for step in ["publish", "unpublish"]:
            stamp = self.call("post", f"{self.path}/{step}", user=self.ali).json()["updated_at"]
            stamp = self.save((self.a, step), updated_at=stamp).json()["updated_at"]

    def test_wrong_data_is_refused_with_codes(self):
        Chapter.objects.create(edition=self.uz, number=2)
        cases = [
            ("paragraphs", [{"id": str(self.a), "text": "A"}] * 2, "unique"),
            ("paragraphs", [{"id": "5", "text": "A"}], "invalid"),
            ("paragraphs", [{"id": str(self.a), "text": " "}], "blank"),
            ("paragraphs", [{"id": str(self.a), "text": "a" * 10_001}], "max_length"),
            ("paragraphs", [{"text": "A"}], "required"),
            ("paragraphs", "A", "not_a_list"),
            ("number", 2, "unique"),
            ("number", -1, "min_value"),
            ("number", 100_001, "max_value"),
            ("updated_at", None, "null"),
        ]
        for field, value, code in cases:
            with self.subTest(field=field, code=code):
                self.assertError(self.save((self.a, "Changed"), **{field: value}), 400, code, field)
        self.assertEqual(Paragraph.objects.get(id=self.a).text, "A")

    def test_owner_cannot_send_protected_values(self):
        row = {"id": str(self.a), "text": "A", "comment_count": 99, "is_removed": True, "chapter": 5}
        other = self.make_edition("en", self.vali)
        response = self.save(paragraphs=[row], state="published", published_at="2026-01-01", edition=other.pk)
        self.assertEqual((response.json()["state"], response.json()["published_at"]), ("draft", None))
        paragraph = Paragraph.objects.get(id=self.a)
        self.assertEqual((paragraph.comment_count, paragraph.is_removed), (0, False))
        self.chapter.refresh_from_db()
        self.assertEqual(self.chapter.edition, self.uz)


class ChapterTests(ChapterTestCase):
    def test_others_cannot_do_anything_with_a_chapter(self):
        Edition.objects.update(state="published")
        Chapter.objects.update(state="published")
        calls = [
            ("get", self.path), ("put", self.path), ("delete", self.path), ("post", f"{self.path}/publish"),
            ("post", f"{self.path}/unpublish"), ("get", f"editions/{self.uz.pk}/chapters"),
            ("post", f"editions/{self.uz.pk}/chapters"),
        ]  # fmt: skip
        for method, path in calls:
            with self.subTest(method=method, path=path):
                self.assertEqual(self.call(method, path, {}, self.vali).status_code, 404)
                self.assertEqual(self.call(method, path, {}).status_code, 401)
        self.assertEqual(self.call("get", self.path, user=self.admin).status_code, 200)

    def test_new_chapters_get_the_next_number(self):
        path = f"editions/{self.uz.pk}/chapters"
        self.assertEqual(self.call("post", path, {}, self.ali).json()["number"], 2)
        self.assertEqual(self.call("post", path, {"number": 0, "title": "Prolog"}, self.ali).json()["number"], 0)
        self.assertError(self.call("post", path, {"number": 1}, self.ali), 400, "unique", "number")
        rows = self.call("get", path, user=self.ali).json()
        self.assertEqual([row["number"] for row in rows], [0, 1, 2])
        self.assertNotIn("paragraphs", rows[0])

    def test_publish_and_unpublish(self):
        first = self.call("post", f"{self.path}/publish", user=self.ali).json()
        self.assertEqual(first["state"], "published")
        self.assertError(self.save(), 400, "empty", "paragraphs")
        self.assertEqual(self.call("post", f"{self.path}/unpublish", user=self.ali).json()["state"], "draft")
        again = self.call("post", f"{self.path}/publish", user=self.ali).json()
        self.assertEqual(again["published_at"], first["published_at"])
        # The edition is still a draft, so readers see nothing.
        self.assertEqual(self.call("get", "novels/condor").status_code, 404)

    def test_empty_chapter_is_not_published(self):
        self.comment_on(self.a)
        self.assertText(self.save())
        self.assertError(self.call("post", f"{self.path}/publish", user=self.ali), 400, "empty", "paragraphs")

    def test_owner_cannot_bring_back_or_delete_a_hidden_chapter(self):
        Chapter.objects.update(state="hidden")
        for step in ["publish", "unpublish"]:
            self.assertError(self.call("post", f"{self.path}/{step}", user=self.ali), 403, "hidden_by_admin")
        self.assertEqual(self.save((self.a, "A")).json()["state"], "hidden")
        self.assertError(self.call("delete", self.path, user=self.ali), 403, "already_published")

    def test_delete_only_before_first_publication(self):
        self.call("post", f"{self.path}/publish", user=self.ali)
        self.call("post", f"{self.path}/unpublish", user=self.ali)
        self.assertError(self.call("delete", self.path, user=self.ali), 403, "already_published")
        # The same when an admin publishes it in the admin panel.
        by_admin = Chapter.objects.create(edition=self.uz, number=9, state="published")
        self.assertIsNotNone(by_admin.published_at)
        Chapter.objects.update(published_at=None)
        self.assertEqual(self.call("delete", self.path, user=self.ali).status_code, 204)
        self.assertFalse(self.chapter.paragraphs.exists())

    def test_admin_page_opens(self):
        self.admin.is_superuser = True
        self.admin.save()
        self.client.force_login(self.admin)
        for page in ["", "add/", f"{self.chapter.pk}/change/"]:
            self.assertEqual(self.client.get(f"/admin/novels/chapter/{page}").status_code, 200)
