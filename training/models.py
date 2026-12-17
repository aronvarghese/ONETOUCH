from django.conf import settings
from django.db import models

from drills.models import Drill

from . import workload as rules


class TrainingSession(models.Model):
    """A session a player has built: an ordered list of drills plus a workload."""

    DRAFT, SAVED = "draft", "saved"
    STATUS_CHOICES = [(DRAFT, "Draft"), (SAVED, "Saved")]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="training_sessions")
    name = models.CharField(max_length=80, default="Untitled session")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=DRAFT)
    workload = models.CharField(max_length=12, choices=rules.WORKLOAD_CHOICES, default=rules.STANDARD)
    duration_scale = models.PositiveSmallIntegerField(default=100, help_text="Percent of each drill's suggested time.")
    rest_seconds = models.PositiveSmallIntegerField(default=60, help_text="Rest between drills.")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [models.Index(fields=["user", "status", "-updated_at"])]

    def __str__(self):
        return f"{self.name} ({self.user})"

    @property
    def drill_count(self):
        return len(self.items.all())

    @property
    def estimated_minutes(self):
        return rules.estimate_minutes(
            (item.drill.duration_minutes for item in self.items.all()),
            self.duration_scale,
            self.rest_seconds,
        )

    @property
    def workload_label(self):
        return self.get_workload_display()


class SessionDrill(models.Model):
    """One drill inside a session. The same drill may appear more than once."""

    session = models.ForeignKey(TrainingSession, on_delete=models.CASCADE, related_name="items")
    drill = models.ForeignKey(Drill, on_delete=models.CASCADE, related_name="session_items")
    position = models.PositiveSmallIntegerField()

    class Meta:
        ordering = ["position"]
        constraints = [
            models.UniqueConstraint(fields=["session", "position"], name="unique_position_per_session"),
        ]

    def __str__(self):
        return f"{self.session_id}#{self.position}: {self.drill}"


class SessionRun(models.Model):
    """A completed training run. Written by Training Mode (Batch 3); read by the dashboard."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="session_runs")
    session = models.ForeignKey(TrainingSession, null=True, blank=True, on_delete=models.SET_NULL, related_name="runs")
    session_name = models.CharField(max_length=80)
    completed_at = models.DateTimeField()
    duration_seconds = models.PositiveIntegerField(default=0)
    drills_completed = models.PositiveSmallIntegerField(default=0)
    drills_total = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["-completed_at"]
        indexes = [models.Index(fields=["user", "-completed_at"])]

    def __str__(self):
        return f"{self.session_name} on {self.completed_at:%Y-%m-%d}"

    @property
    def minutes(self):
        return self.duration_seconds // 60


class ScheduledSession(models.Model):
    """A session planned for a day. Created by the Calendar (Batch 4); read by the dashboard."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="scheduled_sessions")
    session = models.ForeignKey(TrainingSession, on_delete=models.CASCADE, related_name="schedules")
    scheduled_for = models.DateField()
    start_time = models.TimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["scheduled_for", "start_time"]
        indexes = [models.Index(fields=["user", "scheduled_for"])]

    def __str__(self):
        return f"{self.session.name} on {self.scheduled_for}"
