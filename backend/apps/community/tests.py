from unittest.mock import patch
from uuid import uuid4

from django.core import mail
from django.db import IntegrityError, transaction

from apps.accounts.models import Profile, User
from apps.accounts.test_api import PASSWORD
from apps.community.models import Comment, CommentLike, LibraryItem, Notification, NovelLike, Report
from apps.community.tasks import notify_new_chapter
from apps.novels.models import Chapter, Edition, Novel, Paragraph
from apps.novels.test_reading import ReadingTestCase


class CommunityTestCase(ReadingTestCase):
    def setUp(self):
        super().setUp()
        self.one = self.chapter(1)
        self.text = self.one.paragraphs.get()
        self.path = f"paragraphs/{self.text.pk}/comments"

    def write(self, user, body="Zoʻr", **extra):
        response = self.call("post", self.path, {"body": body, **extra}, user)
        self.assertEqual(response.status_code, 201, response.content)
        return Comment.objects.get(pk=response.json()["id"])

    def rows(self, user=None, path=None):
        return self.call("get", path or self.path, user=user).json()["results"]

    def assertCount(self, expected):
        self.text.refresh_from_db()
        self.assertEqual(self.text.comment_count, expected)
        # The stored number is the same as really counting.
        self.assertEqual(Comment.objects.visible().filter(paragraph=self.text).count(), expected)

    def as_admin(self, path, data):
        self.admin.is_superuser = True
        self.admin.save()
        self.client.force_login(self.admin)
        return self.client.post(f"/admin/community/{path}/", data, follow=True)


class CommentTests(CommunityTestCase):
    def test_count_stays_correct(self):
        first, second = self.write(self.ali), self.write(self.vali)
        reply = self.write(self.vali, parent=first.pk)
        self.assertCount(3)
        path = f"comments/{first.pk}"
        self.assertEqual(self.call("delete", path, user=self.ali).status_code, 204)
        self.assertEqual(self.call("delete", path, user=self.ali).status_code, 404)
        self.assertCount(2)
        # Hidden after it was deleted, and then shown again: it is still deleted.
        for hidden in [True, True, False, False]:
            first.set_visibility(is_hidden=hidden)
            self.assertCount(2)
        second.set_visibility(is_hidden=True)
        second.set_visibility(is_hidden=True)
        self.assertCount(1)
        second.set_visibility(is_hidden=False)
        reply.set_visibility(is_deleted=True)
        self.assertCount(1)

    def test_admin_hides_and_cannot_delete(self):
        comment = self.write(self.ali)
        data = {"action": "hide", "_selected_action": [comment.pk]}
        self.as_admin("comment", data)
        self.assertCount(0)
        self.assertEqual(self.rows(), [])
        self.as_admin("comment", {**data, "action": "show"})
        self.assertCount(1)
        self.as_admin("comment", {**data, "action": "delete_selected", "post": "yes"})
        self.assertEqual(self.client.post(f"/admin/community/comment/{comment.pk}/delete/").status_code, 403)
        self.assertCount(1)

    def test_a_gone_comment_keeps_its_place_but_not_its_text(self):
        parent = self.write(self.ali, "Secret")
        self.write(self.vali, "Reply", parent=parent.pk)
        parent.set_visibility(is_hidden=True)
        [row] = self.rows(self.vali)
        self.assertEqual((row["body"], row["author"], row["is_gone"], row["reply_count"]), ("", None, True, 1))
        self.assertEqual([row["body"] for row in self.rows(path=f"comments/{parent.pk}/replies")], ["Reply"])

    def test_who_may_write_edit_and_delete(self):
        self.assertError(self.call("post", self.path, {"body": "x"}), 401, "not_authenticated")
        comment = self.write(self.ali)
        for method in ["patch", "delete"]:
            self.assertEqual(self.call(method, f"comments/{comment.pk}", {"body": "x"}, self.vali).status_code, 404)
        changed = self.call("patch", f"comments/{comment.pk}", {"body": "New", "like_count": 9}, self.ali).json()
        self.assertEqual((changed["body"], changed["like_count"]), ("New", 0))
        self.assertIsNotNone(changed["edited_at"])
        comment.set_visibility(is_hidden=True)
        self.assertEqual(self.call("patch", f"comments/{comment.pk}", {"body": "x"}, self.ali).status_code, 404)
        User.objects.filter(pk=self.vali.pk).update(is_email_verified=False)
        self.assertError(self.call("post", self.path, {"body": "x"}, self.vali), 403, "email_not_verified")
        for body, code in [("", "blank"), ("  ", "blank"), ("x" * 2001, "max_length")]:
            self.assertError(self.call("post", self.path, {"body": body}, self.ali), 400, code, "body")

    def test_replies_are_one_level_deep_and_on_the_same_paragraph(self):
        parent = self.write(self.ali)
        reply = self.write(self.vali, parent=parent.pk)
        other = Paragraph.objects.create(chapter=self.one, position=1, text="B")
        elsewhere = Comment.objects.create(paragraph=other, user=self.ali, body="x")
        gone = self.write(self.ali)
        gone.set_visibility(is_deleted=True)
        for wrong in [reply.pk, elsewhere.pk, gone.pk, 0]:
            with self.subTest(wrong=wrong):
                answer = self.call("post", self.path, {"body": "x", "parent": wrong}, self.vali)
                self.assertError(answer, 400, "does_not_exist", "parent")

    def test_comments_of_hidden_text_are_a_secret(self):
        comment = self.write(self.ali)
        CommentLike.objects.create(user=self.ali, target=comment)

        def check():
            for method, path in [
                ("get", self.path), ("post", self.path), ("put", f"comments/{comment.pk}/like"),
            ]:  # fmt: skip
                self.assertEqual(self.call(method, path, {"body": "x"}, self.vali).status_code, 404)
            self.assertEqual(self.rows(path=f"comments/{comment.pk}/replies"), [])

        Paragraph.objects.update(is_removed=True)
        check()
        Paragraph.objects.update(is_removed=False)
        Chapter.objects.update(state="hidden")
        check()
        Chapter.objects.update(state="published")
        Edition.objects.update(state="hidden")
        check()
        self.assertEqual(self.call("get", f"paragraphs/{uuid4()}/comments").status_code, 404)

    def test_author_deletes_a_paragraph_that_has_only_hidden_comments(self):
        self.write(self.vali).set_visibility(is_hidden=True)
        other = Paragraph.objects.create(chapter=self.one, position=1, text="B")
        self.one.refresh_from_db()
        data = {
            "number": 1, "title": "", "updated_at": self.one.updated_at.isoformat(),
            "paragraphs": [{"id": str(other.pk), "text": "B"}],
        }  # fmt: skip
        self.assertEqual(self.call("put", f"chapters/{self.one.pk}", data, self.ali).status_code, 200)
        self.assertEqual(Comment.objects.count(), 1)


class LikeTests(CommunityTestCase):
    def test_one_like_per_user(self):
        comment = self.write(self.ali)
        for path, target in [("novels/condor/like", self.novel), (f"comments/{comment.pk}/like", comment)]:
            with self.subTest(path=path):
                for method, expected in [("put", 1), ("put", 1), ("delete", 0), ("delete", 0), ("put", 1)]:
                    self.assertEqual(self.call(method, path, user=self.vali).json()["like_count"], expected)
                self.assertEqual(self.call("put", path, user=self.ali).json(), {"is_liked": True, "like_count": 2})
                self.assertEqual(self.call("put", path).status_code, 401)
                target.refresh_from_db()
                self.assertEqual(target.like_count, 2)
        self.assertEqual([row["is_liked"] for row in self.rows(self.vali)], [True])
        self.assertEqual([row["is_liked"] for row in self.rows()], [False])
        self.assertTrue(self.call("get", "novels/condor/mine", user=self.vali).json()["is_liked"])
        Edition.objects.update(state="hidden")
        self.assertEqual(self.call("put", "novels/condor/like", user=self.vali).status_code, 404)


class LibraryTests(CommunityTestCase):
    def save(self, user=None, method="put", **data):
        return self.call(method, "me/library/condor", {"language": "uz", **data}, user or self.vali)

    def test_save_progress_and_remove(self):
        self.assertEqual(self.save(method="patch").status_code, 404)
        state = self.save().json()["library"]
        self.assertEqual(state, {"language": "uz", "last_chapter_number": None, "notify": True})
        self.publish(self.make_edition("en", self.ali))
        state = self.save(method="patch", language="en", last_chapter_number=7, notify=False).json()["library"]
        self.assertEqual(state, {"language": "en", "last_chapter_number": 7, "notify": False})
        self.assertError(self.save(language="ru"), 400, "does_not_exist", "language")
        [row] = self.call("get", "me/library", user=self.vali).json()["results"]
        self.assertEqual((row["slug"], row["title"], row["last_chapter_number"]), ("condor", "Title en", 7))
        self.assertEqual(self.call("get", "me/library", user=self.ali).json()["results"], [])
        self.assertEqual(self.call("get", "me/library").status_code, 401)
        Edition.objects.update(state="hidden")
        self.assertEqual(self.call("get", "me/library", user=self.vali).json()["results"], [])
        self.assertEqual(self.call("delete", "me/library/condor", user=self.vali).status_code, 204)
        self.assertFalse(LibraryItem.objects.exists())


class NotificationTests(CommunityTestCase):
    def follow(self, user, **extra):
        return LibraryItem.objects.create(user=user, novel=self.novel, edition=self.uz, **extra)

    def unread(self, user):
        return self.call("get", "me/notifications/unread-count", user=user).json()["count"]

    def publish_chapter(self, chapter, step="publish"):
        with self.captureOnCommitCallbacks(execute=True):
            return self.call("post", f"chapters/{chapter.pk}/{step}", user=self.ali)

    def test_each_follower_gets_one_notice(self):
        for user in [self.ali, self.vali]:  # Ali is the owner, so he needs no notice.
            self.follow(user)
        self.follow(self.admin, notify=False)
        chapter = self.chapter(2, state="draft")
        for step in ["publish", "unpublish", "publish"]:
            self.publish_chapter(chapter, step)
        notify_new_chapter(chapter.pk)
        notify_new_chapter(chapter.pk)
        self.assertEqual(list(Notification.objects.values_list("user", "chapter")), [(self.vali.pk, chapter.pk)])
        with self.assertRaises(IntegrityError), transaction.atomic():
            Notification.objects.create(user=self.vali, type="new_chapter", edition=self.uz, chapter=chapter)

    def test_no_notice_without_a_public_chapter(self):
        self.follow(self.vali)
        Edition.objects.update(state="hidden")
        self.publish_chapter(self.chapter(2, state="draft"))
        Edition.objects.update(state="published")
        chapter = self.chapter(3, state="hidden")
        notify_new_chapter(chapter.pk)
        notify_new_chapter(10**9)
        self.assertFalse(Notification.objects.exists())

    def test_followers_in_many_groups(self):
        users = User.objects.bulk_create(User(email=f"{n}@x.uz", username=f"u{n}") for n in range(5))
        LibraryItem.objects.bulk_create(LibraryItem(user=u, novel=self.novel, edition=self.uz) for u in users)
        with patch("apps.community.tasks.batched", lambda rows, size: __import__("itertools").batched(rows, 2)):
            notify_new_chapter(self.one.pk)
        self.assertEqual(Notification.objects.count(), 5)

    def test_reply_notice_disappears_with_the_reply(self):
        parent = self.write(self.ali)
        self.write(self.ali, parent=parent.pk)
        self.assertEqual(self.unread(self.ali), 0)
        reply = self.write(self.vali, parent=parent.pk)
        [row] = self.call("get", "me/notifications", user=self.ali).json()["results"]
        self.assertEqual((row["type"], row["author"], row["number"]), ("comment_reply", "vali", 1))
        self.assertEqual((row["paragraph"], row["is_read"]), (str(self.text.pk), False))
        self.assertEqual(self.unread(self.ali), 1)
        reply.set_visibility(is_hidden=True)
        self.assertEqual(self.unread(self.ali), 0)
        self.assertEqual(self.call("get", "me/notifications", user=self.ali).json()["results"], [])

    def test_read_only_my_own(self):
        notices = [Notification.objects.create(user=u, type="edition_approved", edition=self.uz)
                   for u in [self.ali, self.ali, self.vali]]  # fmt: skip
        data = {"ids": [notices[0].pk, notices[2].pk]}
        self.assertEqual(self.call("post", "me/notifications/read", data, self.ali).status_code, 204)
        self.assertEqual((self.unread(self.ali), self.unread(self.vali)), (1, 1))
        self.call("post", "me/notifications/read", {}, self.ali)
        self.assertEqual((self.unread(self.ali), self.unread(self.vali)), (0, 1))


class ReportTests(CommunityTestCase):
    def report(self, user=None, **data):
        return self.call("post", "reports", {"reason": "spam", **data}, user)

    def test_guests_and_users_report(self):
        self.assertError(self.report(edition=self.uz.pk), 400, "required", "reporter_email")
        self.assertEqual(self.report(edition=self.uz.pk, reporter_email="a@example.com").status_code, 204)
        extra = {"status": "accepted", "admin_note": "x", "reporter": self.ali.pk, "reporter_email": "b@example.com"}
        self.assertEqual(self.report(self.vali, profile="ali", **extra).status_code, 204)
        report = Report.objects.latest("pk")
        self.assertEqual((report.reporter, report.reporter_email, report.status), (self.vali, "", "open"))

    def test_one_public_target(self):
        draft = self.make_edition("en", self.ali)
        hidden = self.chapter(2, state="draft")
        self.assertError(self.report(self.vali, edition=draft.pk), 400, "does_not_exist", "edition")
        self.assertError(self.report(self.vali, chapter=hidden.pk), 400, "does_not_exist", "chapter")
        self.assertError(self.report(self.vali), 400, "one_target", "non_field_errors")
        both = {"edition": self.uz.pk, "profile": "ali"}
        self.assertError(self.report(self.vali, **both), 400, "one_target", "non_field_errors")

    def test_copyright_report_from_start_to_finish(self):
        Edition.objects.update(rights_basis="own_work")  # Without it, "show again" is refused.
        self.report(self.vali, chapter=self.one.pk)
        self.report(reporter_email="writer@example.com", edition=self.uz.pk, reason="copyright", details="Mine!")
        spam, copyright_ = Report.objects.order_by("pk")
        page = self.as_admin("report", {}).content.decode()
        self.assertLess(page.index(f"/report/{copyright_.pk}/"), page.index(f"/report/{spam.pk}/"))

        def act(action):
            self.as_admin("report", {"action": action, "_selected_action": [copyright_.pk]})
            copyright_.refresh_from_db()
            return self.call("get", "novels/condor/uz").status_code

        self.assertEqual(act("hide_content"), 404)
        self.assertEqual(copyright_.status, "open")
        self.assertEqual(act("show_content"), 200)
        self.assertEqual(act("hide_content"), 404)
        self.assertEqual(act("accept"), 404)
        self.assertEqual((copyright_.status, copyright_.handled_by), ("accepted", self.admin))
        self.assertIsNotNone(copyright_.handled_at)
        self.assertEqual(self.client.get(f"/admin/community/report/{copyright_.pk}/change/").status_code, 200)

    def test_hide_a_chapter_and_a_comment(self):
        comment = self.write(self.ali)
        self.report(self.vali, comment=comment.pk)
        self.report(self.vali, chapter=self.one.pk)
        pks = list(Report.objects.values_list("pk", flat=True))
        self.as_admin("report", {"action": "hide_content", "_selected_action": pks})
        self.assertCount(0)
        self.assertEqual(self.call("get", "novels/condor/uz/chapters/1").status_code, 404)
        # The owner cannot bring it back.
        self.assertError(self.call("post", f"chapters/{self.one.pk}/publish", user=self.ali), 403, "hidden_by_admin")


class DeleteAccountTests(CommunityTestCase):
    def setUp(self):
        super().setUp()
        for user in [self.ali, self.vali]:
            user.set_password(PASSWORD)
            user.save()
        self.boss = self.make_user("boss", is_superuser=True, is_staff=True)

    def delete(self, user, password=PASSWORD, **data):
        with self.captureOnCommitCallbacks(execute=True):
            return self.call("delete", "me", {"password": password, "current_password": password, **data}, user)

    def test_wrong_password_and_guest(self):
        self.assertError(self.delete(self.vali, "wrong"), 400, "wrong_password", "current_password")
        self.assertEqual(self.call("delete", "me").status_code, 401)
        self.assertTrue(User.objects.filter(pk=self.vali.pk).exists())

    def test_reader(self):
        comment, theirs = self.write(self.vali), self.write(self.ali)
        self.call("put", f"comments/{theirs.pk}/like", user=self.vali)
        self.call("put", "novels/condor/like", user=self.vali)
        self.assertEqual(self.delete(self.vali).status_code, 204)
        self.assertCount(2)
        row = next(row for row in self.rows(self.ali) if row["id"] == comment.pk)
        self.assertEqual((row["body"], row["author"], row["is_mine"]), ("Zoʻr", None, False))
        theirs.refresh_from_db()
        self.novel.refresh_from_db()
        self.assertEqual((theirs.like_count, self.novel.like_count), (0, 0))
        self.assertFalse(Profile.objects.filter(slug="vali").exists())
        self.assertFalse(NovelLike.objects.exists())

    def test_writer_leaves_published_works(self):
        Profile.objects.filter(slug="ali").update(bio="Private")
        self.make_edition("en", self.ali)  # A draft.
        self.assertEqual(self.delete(self.ali).status_code, 204)
        edition = Edition.objects.get()
        self.assertEqual((edition.owner, edition.state), (self.boss, "published"))
        profile = Profile.objects.get(slug="ali")
        self.assertEqual((profile.user, profile.bio), (None, ""))

    def test_writer_takes_works_away(self):
        self.write(self.vali)
        self.assertEqual(self.delete(self.ali, remove_works=True).status_code, 204)
        self.assertFalse(Edition.objects.exists() or Novel.objects.exists() or Comment.objects.exists())
        self.assertFalse(Profile.objects.filter(slug="ali").exists())

    def test_the_last_admin_stays(self):
        self.boss.set_password(PASSWORD)
        self.boss.save()
        self.assertError(self.delete(self.boss), 400, "last_admin", "non_field_errors")
        User.objects.filter(pk=self.boss.pk).update(is_active=False)
        self.assertError(self.delete(self.ali), 400, "no_admin", "remove_works")
        self.assertEqual(Edition.objects.get().owner, self.ali)


class MergeTests(CommunityTestCase):
    def test_works_move_and_the_other_profile_goes(self):
        self.admin.is_superuser = True
        self.admin.save()
        self.client.force_login(self.admin)
        novel = self.novel_with("Boshqa", "Ali V")
        old = Profile.objects.get(display_name="Ali V")
        # Both names stand on the first novel.
        self.novel.authors.create(profile=old)
        self.novel.authors.create(profile=self.ali.profile)
        data = {"action": "merge", "_selected_action": [old.pk, self.ali.profile.pk]}
        page = self.client.post("/admin/accounts/profile/", data)
        self.assertContains(page, "You cannot undo this")
        self.assertTrue(Profile.objects.filter(pk=old.pk).exists())
        self.client.post("/admin/accounts/profile/", {**data, "confirmed": "yes"})
        self.assertFalse(Profile.objects.filter(pk=old.pk).exists())
        self.assertEqual(novel.authors.get().profile, self.ali.profile)
        self.assertEqual(self.novel.authors.filter(profile=self.ali.profile).count(), 1)

        two = [self.ali.profile.pk, self.vali.profile.pk]
        self.client.post("/admin/accounts/profile/", {**data, "_selected_action": two, "confirmed": "yes"})
        self.assertEqual(Profile.objects.filter(pk__in=two).count(), 2)
        self.assertEqual(mail.outbox, [])
