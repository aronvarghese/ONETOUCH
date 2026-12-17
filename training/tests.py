import json

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from drills.models import Category, Drill

from . import workload
from .models import SessionDrill, TrainingSession

User = get_user_model()


class WorkloadMathTests(SimpleTestCase):
    def test_standard_three_drills(self):
        # 15 min of drills + 2 rests of 60 s
        self.assertEqual(workload.estimate_minutes([5, 5, 5], 100, 60), 17)

    def test_light_is_shorter(self):
        # 15 * 0.75 = 11.25, + 2 * 90 s = 3 -> 14.25 -> 14
        self.assertEqual(workload.estimate_minutes([5, 5, 5], 75, 90), 14)

    def test_empty_session_is_zero(self):
        self.assertEqual(workload.estimate_minutes([], 100, 60), 0)


class BuilderTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cat, _ = Category.objects.get_or_create(slug="passing", defaults={"name": "Passing", "order": 2})
        cls.user = User.objects.create_user("a@example.com", "a@example.com", "pass12345!")
        cls.other = User.objects.create_user("b@example.com", "b@example.com", "pass12345!")
        cls.d1 = Drill.objects.create(category=cat, name="One", short_description="x", duration_minutes=5, is_published=True)
        cls.d2 = Drill.objects.create(category=cat, name="Two", short_description="x", duration_minutes=10, is_published=True)
        cls.long = Drill.objects.create(category=cat, name="Long", short_description="x", duration_minutes=60, is_published=True)
        cls.private = Drill.objects.create(category=cat, name="Theirs", short_description="x", owner=cls.other)

    def post_save(self, **overrides):
        payload = {"id": None, "name": "My Session", "workload": "standard", "drills": [self.d1.id, self.d2.id], "finalize": True}
        payload.update(overrides)
        return self.client.post(reverse("training:save"), data=json.dumps(payload), content_type="application/json")


class SaveApiTests(BuilderTestBase):
    def setUp(self):
        self.client.force_login(self.user)

    def test_requires_login(self):
        self.client.logout()
        response = self.post_save()
        self.assertEqual(response.status_code, 302)

    def test_save_keeps_order_and_allows_duplicates(self):
        response = self.post_save(drills=[self.d2.id, self.d1.id, self.d2.id])
        self.assertEqual(response.status_code, 200, response.content)
        session = TrainingSession.objects.get(pk=response.json()["id"])
        self.assertEqual(session.status, TrainingSession.SAVED)
        self.assertEqual([i.drill_id for i in session.items.all()], [self.d2.id, self.d1.id, self.d2.id])

    def test_autosave_creates_a_draft(self):
        response = self.post_save(finalize=False, name="")
        self.assertEqual(response.status_code, 200)
        session = TrainingSession.objects.get(pk=response.json()["id"])
        self.assertEqual(session.status, TrainingSession.DRAFT)
        self.assertEqual(session.name, "Untitled session")

    def test_finalize_needs_name_and_drills(self):
        self.assertEqual(self.post_save(name="  ").status_code, 400)
        self.assertEqual(self.post_save(drills=[]).status_code, 400)

    def test_cannot_use_someone_elses_private_drill(self):
        self.assertEqual(self.post_save(drills=[self.private.id]).status_code, 400)

    def test_cannot_touch_someone_elses_session(self):
        theirs = TrainingSession.objects.create(user=self.other, name="Theirs", status=TrainingSession.SAVED)
        self.assertEqual(self.post_save(id=theirs.id).status_code, 404)

    def test_saved_sessions_do_not_autosave(self):
        saved = self.post_save().json()["id"]
        self.assertEqual(self.post_save(id=saved, finalize=False).status_code, 409)

    def test_limits(self):
        self.assertEqual(self.post_save(drills=[self.d1.id] * 21).status_code, 400)  # more than 20 drills
        # three 60-minute drills at Standard is about 182 minutes, over the 120 minute cap
        self.assertEqual(self.post_save(drills=[self.long.id] * 3).status_code, 400)
        # but a draft may be saved while the player is still editing
        self.assertEqual(self.post_save(drills=[self.long.id] * 3, finalize=False).status_code, 200)

    def test_preset_overrides_posted_numbers(self):
        response = self.post_save(workload="light", scale=150, rest=15)
        session = TrainingSession.objects.get(pk=response.json()["id"])
        self.assertEqual((session.duration_scale, session.rest_seconds), (75, 90))

    def test_custom_values_are_range_checked(self):
        self.assertEqual(self.post_save(workload="custom", scale=500, rest=60).status_code, 400)
        self.assertEqual(self.post_save(workload="custom", scale=110, rest=30).status_code, 200)


class ManagementTests(BuilderTestBase):
    def setUp(self):
        self.client.force_login(self.user)
        self.session = TrainingSession.objects.create(user=self.user, name="Mine", status=TrainingSession.SAVED)
        SessionDrill.objects.create(session=self.session, drill=self.d1, position=0)
        SessionDrill.objects.create(session=self.session, drill=self.d2, position=1)

    def test_duplicate_copies_drills(self):
        response = self.client.post(reverse("training:duplicate", args=[self.session.pk]))
        copy = TrainingSession.objects.exclude(pk=self.session.pk).get(user=self.user)
        self.assertRedirects(response, reverse("training:edit", args=[copy.pk]))
        self.assertEqual(copy.name, "Mine (copy)")
        self.assertEqual([i.drill_id for i in copy.items.all()], [self.d1.id, self.d2.id])

    def test_other_users_cannot_edit_duplicate_or_delete(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(reverse("training:edit", args=[self.session.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("training:duplicate", args=[self.session.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("training:delete", args=[self.session.pk])).status_code, 404)
        self.assertTrue(TrainingSession.objects.filter(pk=self.session.pk).exists())

    def test_delete(self):
        self.client.post(reverse("training:delete", args=[self.session.pk]))
        self.assertFalse(TrainingSession.objects.filter(pk=self.session.pk).exists())

    def test_add_drill_to_existing_and_new_session(self):
        self.client.post(reverse("training:add_drill"), {"drill": self.d1.id, "session": self.session.pk})
        self.assertEqual([i.drill_id for i in self.session.items.all()], [self.d1.id, self.d2.id, self.d1.id])
        self.client.post(reverse("training:add_drill"), {"drill": self.d2.id, "session": "new"})
        draft = TrainingSession.objects.get(user=self.user, status=TrainingSession.DRAFT)
        self.assertEqual([i.drill_id for i in draft.items.all()], [self.d2.id])

    def test_builder_pages_render(self):
        self.assertEqual(self.client.get(reverse("training:builder")).status_code, 200)
        self.assertEqual(self.client.get(reverse("training:edit", args=[self.session.pk])).status_code, 200)
