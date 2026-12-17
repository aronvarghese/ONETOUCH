from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from training.models import SessionRun

User = get_user_model()


class DashboardTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user("a@example.com", "a@example.com", "pass12345!", first_name="Aron")

    def test_login_required(self):
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 302)

    def test_empty_dashboard_renders_with_zeros(self):
        self.client.force_login(self.user)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["stats"]["sessions"], 0)
        self.assertEqual(response.context["stats"]["consistency"], 0)
        self.assertContains(response, "Aron")

    def test_stats_come_from_completed_runs(self):
        now = timezone.now()
        SessionRun.objects.create(user=self.user, session_name="A", completed_at=now, duration_seconds=1500, drills_completed=3, drills_total=3)
        SessionRun.objects.create(user=self.user, session_name="B", completed_at=now - timedelta(days=8), duration_seconds=900, drills_completed=2, drills_total=2)
        self.client.force_login(self.user)
        stats = self.client.get(reverse("dashboard")).context["stats"]
        self.assertEqual(stats["sessions"], 2)
        self.assertEqual(stats["minutes"], 40)
        self.assertEqual(stats["training_days"], 2)
        self.assertEqual(stats["active_weeks"], 2)
        self.assertEqual(stats["consistency"], 50)

    def test_other_players_activity_is_not_counted(self):
        other = User.objects.create_user("b@example.com", "b@example.com", "pass12345!")
        SessionRun.objects.create(user=other, session_name="X", completed_at=timezone.now(), duration_seconds=600)
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("dashboard")).context["stats"]["sessions"], 0)
