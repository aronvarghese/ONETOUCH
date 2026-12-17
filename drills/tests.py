from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse

from .models import Category, Drill, Favourite, extract_youtube_id

User = get_user_model()


class YouTubeParsingTests(SimpleTestCase):
    def test_accepts_common_link_shapes(self):
        vid = "dQw4w9WgXcQ"
        for url in (
            f"https://www.youtube.com/watch?v={vid}",
            f"https://youtu.be/{vid}",
            f"https://www.youtube.com/embed/{vid}",
            f"https://www.youtube.com/shorts/{vid}",
            f"https://m.youtube.com/watch?v={vid}&t=10s",
        ):
            self.assertEqual(extract_youtube_id(url), vid, url)

    def test_rejects_everything_else(self):
        for url in ("", "https://example.com/watch?v=dQw4w9WgXcQ", "https://www.youtube.com/watch?v=short",
                    "javascript:alert(1)", "https://www.youtube.com/"):
            self.assertEqual(extract_youtube_id(url), "", url)


class DrillTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.passing, _ = Category.objects.get_or_create(slug="passing", defaults={"name": "Passing", "order": 2})
        cls.dribbling, _ = Category.objects.get_or_create(slug="dribbling", defaults={"name": "Dribbling", "order": 3})
        cls.user = User.objects.create_user("a@example.com", "a@example.com", "pass12345!")
        cls.other = User.objects.create_user("b@example.com", "b@example.com", "pass12345!")
        cls.public = Drill.objects.create(category=cls.passing, name="Wall Pass", short_description="x", is_published=True)
        cls.cones = Drill.objects.create(category=cls.dribbling, name="Cone Weave", short_description="x", is_published=True)
        cls.hidden = Drill.objects.create(category=cls.passing, name="Unpublished Drill", short_description="x", is_published=False)
        cls.private = Drill.objects.create(category=cls.passing, name="My Secret Drill", short_description="x", owner=cls.other)


class LibraryTests(DrillTestBase):
    def test_login_required(self):
        response = self.client.get(reverse("drills:library"))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("accounts:login"), response.url)

    def test_only_published_public_drills_are_listed(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("drills:library"))
        names = [d.name for d in response.context["page"].object_list]
        self.assertCountEqual(names, ["Wall Pass", "Cone Weave"])

    def test_search_by_name(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("drills:library"), {"q": "weave"})
        self.assertEqual([d.name for d in response.context["page"].object_list], ["Cone Weave"])

    def test_filter_by_category(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("drills:library"), {"category": "passing"})
        self.assertEqual([d.name for d in response.context["page"].object_list], ["Wall Pass"])


class DetailAndFavouriteTests(DrillTestBase):
    def test_detail_hides_other_users_private_drill(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(self.private.get_absolute_url()).status_code, 404)
        self.assertEqual(self.client.get(self.hidden.get_absolute_url()).status_code, 404)

    def test_owner_can_open_own_private_drill(self):
        self.client.force_login(self.other)
        self.assertEqual(self.client.get(self.private.get_absolute_url()).status_code, 200)

    def test_favourite_toggles_and_is_per_user(self):
        self.client.force_login(self.user)
        url = reverse("drills:favourite", args=[self.public.slug])
        response = self.client.post(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.json(), {"favourited": True})
        self.assertTrue(Favourite.objects.filter(user=self.user, drill=self.public).exists())
        self.assertFalse(Favourite.objects.filter(user=self.other).exists())
        response = self.client.post(url, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.json(), {"favourited": False})

    def test_favourite_requires_post(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("drills:favourite", args=[self.public.slug]))
        self.assertEqual(response.status_code, 405)


class ModelRuleTests(DrillTestBase):
    def test_private_drills_cannot_be_published(self):
        drill = Drill(category=self.passing, name="X", short_description="x", owner=self.user, is_published=True)
        with self.assertRaises(ValidationError):
            drill.full_clean()

    def test_bad_youtube_link_is_rejected(self):
        drill = Drill(category=self.passing, name="Y", short_description="x", youtube_url="https://example.com/v")
        with self.assertRaises(ValidationError):
            drill.full_clean()

    def test_slug_is_unique(self):
        a = Drill.objects.create(category=self.passing, name="Same Name", short_description="x")
        b = Drill.objects.create(category=self.passing, name="Same Name", short_description="x")
        self.assertNotEqual(a.slug, b.slug)
