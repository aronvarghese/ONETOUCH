from django.contrib import admin

from .models import ScheduledSession, SessionDrill, SessionRun, TrainingSession


class SessionDrillInline(admin.TabularInline):
    model = SessionDrill
    extra = 0
    raw_id_fields = ("drill",)


@admin.register(TrainingSession)
class TrainingSessionAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "status", "workload", "updated_at")
    list_filter = ("status", "workload")
    search_fields = ("name", "user__email")
    raw_id_fields = ("user",)
    inlines = [SessionDrillInline]


@admin.register(SessionRun)
class SessionRunAdmin(admin.ModelAdmin):
    """Handy for adding test activity until Training Mode (Batch 3) exists."""

    list_display = ("session_name", "user", "completed_at", "duration_seconds", "drills_completed", "drills_total")
    raw_id_fields = ("user", "session")


@admin.register(ScheduledSession)
class ScheduledSessionAdmin(admin.ModelAdmin):
    list_display = ("session", "user", "scheduled_for", "start_time")
    raw_id_fields = ("user", "session")
