from datetime import datetime, time, timedelta

from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import redirect, render
from django.utils import timezone

from drills.models import Favourite
from training.models import ScheduledSession, SessionRun, TrainingSession

WEEKDAY_LABELS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def landing(request):
    """Public landing page. Signed-in players go straight to their dashboard."""
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "landing.html")


def _greeting(hour):
    if hour < 12:
        return "Good Morning"
    if hour < 17:
        return "Good Afternoon"
    return "Good Evening"


@login_required
def dashboard(request):
    """Player dashboard (interface 5). Every number comes from the database."""
    user = request.user
    now = timezone.localtime()
    today = now.date()

    # ---- last four weeks of completed runs ------------------------------
    window_start = timezone.make_aware(datetime.combine(today - timedelta(days=27), time.min))
    runs = list(SessionRun.objects.filter(user=user, completed_at__gte=window_start))
    seconds_by_day, runs_by_day = {}, {}
    for run in runs:
        day = timezone.localtime(run.completed_at).date()
        seconds_by_day[day] = seconds_by_day.get(day, 0) + run.duration_seconds
        runs_by_day[day] = runs_by_day.get(day, 0) + 1

    active_weeks = 0
    for i in range(4):  # four consecutive 7-day blocks ending today
        end = today - timedelta(days=7 * i)
        start = end - timedelta(days=6)
        if any(start <= day <= end for day in runs_by_day):
            active_weeks += 1

    stats = {
        "training_days": len(runs_by_day),
        "sessions": len(runs),
        "minutes": sum(r.duration_seconds for r in runs) // 60,
        "active_weeks": active_weeks,
        "consistency": round(active_weeks / 4 * 100),
    }

    # ---- this week (Monday to Sunday) -----------------------------------
    monday = today - timedelta(days=today.weekday())
    week = []
    for offset in range(7):
        day = monday + timedelta(days=offset)
        week.append({
            "label": WEEKDAY_LABELS[offset],
            "minutes": seconds_by_day.get(day, 0) // 60,
            "sessions": runs_by_day.get(day, 0),
            "is_today": day == today,
        })
    peak = max((d["minutes"] for d in week), default=0)
    for d in week:
        d["height"] = 0 if not d["minutes"] else max(6, round(d["minutes"] / peak * 100))
    week_total = sum(d["minutes"] for d in week)

    # ---- lists ------------------------------------------------------------
    recent_runs = list(SessionRun.objects.filter(user=user)[:5])
    upcoming = list(
        ScheduledSession.objects.filter(user=user, scheduled_for__gte=today)
        .select_related("session").prefetch_related("session__items__drill")[:3]
    )
    continue_session = (
        TrainingSession.objects.filter(user=user, status=TrainingSession.SAVED)
        .prefetch_related("items__drill").first()
    )
    favourites = list(
        Favourite.objects.filter(user=user)
        .filter(Q(drill__is_published=True, drill__owner__isnull=True) | Q(drill__owner=user))
        .select_related("drill__category")[:4]
    )

    return render(request, "dashboard.html", {
        "greeting": _greeting(now.hour),
        "first_name": user.first_name or user.get_username().split("@")[0],
        "stats": stats,
        "week": week,
        "week_total": week_total,
        "recent_runs": recent_runs,
        "upcoming": upcoming,
        "continue_session": continue_session,
        "favourites": favourites,
    })
