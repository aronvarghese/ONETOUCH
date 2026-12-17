import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Max, Q
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from drills.models import Category, Drill

from . import workload
from .models import SessionDrill, TrainingSession


# ---------------------------------------------------------------- helpers
def _json_error(message, status=400):
    return JsonResponse({"ok": False, "error": message}, status=status)


def _allowed_drills(user, session=None):
    """Drills this player may put in a session: public + own private + ones already in the session."""
    condition = Q(is_published=True, owner__isnull=True) | Q(owner=user)
    if session is not None:
        condition |= Q(pk__in=session.items.values("drill_id"))
    return Drill.objects.filter(condition).select_related("category")


def _catalog_entry(drill):
    return {
        "id": drill.id,
        "name": drill.name,
        "category": drill.category.name,
        "categorySlug": drill.category.slug,
        "minutes": drill.duration_minutes,
        "difficulty": drill.difficulty,
        "difficultyLabel": drill.get_difficulty_display(),
        "thumb": drill.thumb_url,
        "equipment": drill.equipment,
        "url": drill.get_absolute_url(),
        "private": drill.owner_id is not None,
        "retired": drill.owner_id is None and not drill.is_published,
    }


def _int_in_range(value, low, high):
    if isinstance(value, bool) or not isinstance(value, int):
        return None
    return value if low <= value <= high else None


# ---------------------------------------------------------------- builder page
@login_required
def builder(request, pk=None):
    session = None
    if pk is not None:
        session = get_object_or_404(
            TrainingSession.objects.prefetch_related("items__drill"), pk=pk, user=request.user
        )

    drafts = TrainingSession.objects.filter(user=request.user, status=TrainingSession.DRAFT)
    draft = None
    if session is None:
        draft = drafts.prefetch_related("items__drill").first()
        if draft and draft.drill_count == 0:
            draft = None  # an empty draft isn't worth resuming

    catalog = [_catalog_entry(d) for d in _allowed_drills(request.user, session).order_by("category__order", "name")]

    if session is not None:
        state = {
            "id": session.id,
            "status": session.status,
            "name": session.name if session.status == TrainingSession.SAVED or session.name != "Untitled session" else "",
            "workload": session.workload,
            "scale": session.duration_scale,
            "rest": session.rest_seconds,
            "drillIds": [item.drill_id for item in session.items.all()],
        }
    else:
        standard = workload.PRESETS[workload.STANDARD]
        state = {
            "id": None, "status": TrainingSession.DRAFT, "name": "",
            "workload": workload.STANDARD, "scale": standard["scale"], "rest": standard["rest"],
            "drillIds": [],
        }

    config = {
        "state": state,
        "saveUrl": reverse("training:save"),
        "builderUrl": reverse("training:builder"),
        "csrfToken": get_token(request),
        "presets": workload.public_presets(),
        "limits": {
            "maxDrills": workload.MAX_DRILLS, "maxMinutes": workload.MAX_MINUTES,
            "longMinutes": workload.LONG_SESSION_MINUTES,
            "scaleMin": workload.SCALE_MIN, "scaleMax": workload.SCALE_MAX,
            "restMin": workload.REST_MIN, "restMax": workload.REST_MAX,
        },
        "generalSafety": workload.GENERAL_SAFETY,
    }

    saved_sessions = (
        TrainingSession.objects.filter(user=request.user, status=TrainingSession.SAVED)
        .prefetch_related("items__drill")
    )

    return render(request, "session_builder.html", {
        "session": session,
        "draft": draft,
        "catalog": catalog,
        "config": config,
        "categories": Category.objects.all(),
        "saved_sessions": saved_sessions,
    })


# ---------------------------------------------------------------- save (JSON)
@login_required
@require_POST
def save_session(request):
    """Create or update a session from the builder. Drafts autosave; `finalize` saves for good."""
    try:
        data = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return _json_error("That request couldn't be read.")
    if not isinstance(data, dict):
        return _json_error("That request couldn't be read.")

    finalize = data.get("finalize") is True

    # --- which session?
    session = None
    session_id = data.get("id")
    if session_id is not None:
        if not isinstance(session_id, int) or isinstance(session_id, bool):
            return _json_error("Unknown session.", 404)
        session = TrainingSession.objects.filter(pk=session_id, user=request.user).first()
        if session is None:
            return _json_error("Session not found.", 404)
        if session.status == TrainingSession.SAVED and not finalize:
            return _json_error("Saved sessions only change when you press Save.", 409)

    # --- name
    name = str(data.get("name") or "").strip()
    if len(name) > 80:
        return _json_error("Session names can be up to 80 characters.")
    if finalize and not name:
        return _json_error("Give your session a name before saving.")
    name = name or "Untitled session"

    # --- drills
    raw_ids = data.get("drills")
    if not isinstance(raw_ids, list) or any(isinstance(i, bool) or not isinstance(i, int) for i in raw_ids):
        return _json_error("The drill list is invalid.")
    if len(raw_ids) > workload.MAX_DRILLS:
        return _json_error(f"A session can have up to {workload.MAX_DRILLS} drills.")
    drills_by_id = _allowed_drills(request.user, session).in_bulk(set(raw_ids))
    if len(drills_by_id) != len(set(raw_ids)):
        return _json_error("One or more drills are no longer available. Reload the page and try again.")

    # --- workload
    workload_key = data.get("workload")
    if workload_key in workload.PRESETS:
        scale, rest = workload.PRESETS[workload_key]["scale"], workload.PRESETS[workload_key]["rest"]
    elif workload_key == workload.CUSTOM:
        scale = _int_in_range(data.get("scale"), workload.SCALE_MIN, workload.SCALE_MAX)
        rest = _int_in_range(data.get("rest"), workload.REST_MIN, workload.REST_MAX)
        if scale is None or rest is None:
            return _json_error("Custom workload values are out of range.")
    else:
        return _json_error("Choose a workload.")

    minutes = workload.estimate_minutes((drills_by_id[i].duration_minutes for i in raw_ids), scale, rest)
    if finalize:
        if not raw_ids:
            return _json_error("Add at least one drill before saving.")
        if minutes > workload.MAX_MINUTES:
            return _json_error(
                f"This session would take about {minutes} minutes. Sessions can be up to "
                f"{workload.MAX_MINUTES} minutes. Remove a drill or choose a lighter workload."
            )

    with transaction.atomic():
        if session is None:
            session = TrainingSession(user=request.user)
        session.name = name
        session.workload = workload_key
        session.duration_scale = scale
        session.rest_seconds = rest
        if finalize:
            session.status = TrainingSession.SAVED
        session.save()
        session.items.all().delete()
        SessionDrill.objects.bulk_create(
            SessionDrill(session=session, drill=drills_by_id[drill_id], position=index)
            for index, drill_id in enumerate(raw_ids)
        )

    if finalize:
        messages.success(request, f"Saved “{session.name}”.")

    return JsonResponse({
        "ok": True,
        "id": session.id,
        "status": session.status,
        "minutes": minutes,
        "editUrl": reverse("training:edit", args=[session.id]),
        "redirect": reverse("training:builder") if finalize else None,
        "savedAt": timezone.localtime().strftime("%H:%M"),
    })


# ---------------------------------------------------------------- session management
@login_required
@require_POST
def duplicate_session(request, pk):
    original = get_object_or_404(
        TrainingSession.objects.prefetch_related("items"), pk=pk, user=request.user
    )
    with transaction.atomic():
        copy = TrainingSession.objects.create(
            user=request.user,
            name=f"{original.name[:73]} (copy)",
            status=TrainingSession.SAVED,
            workload=original.workload,
            duration_scale=original.duration_scale,
            rest_seconds=original.rest_seconds,
        )
        SessionDrill.objects.bulk_create(
            SessionDrill(session=copy, drill_id=item.drill_id, position=item.position)
            for item in original.items.all()
        )
    messages.success(request, f"Duplicated “{original.name}”. You're editing the copy.")
    return redirect("training:edit", pk=copy.pk)


@login_required
@require_POST
def delete_session(request, pk):
    session = get_object_or_404(TrainingSession, pk=pk, user=request.user)
    name = session.name
    session.delete()
    messages.success(request, f"Deleted “{name}”.")
    return redirect("training:builder")


@login_required
@require_POST
def add_drill(request):
    """Add one drill to the end of a session (or start a new one) from the drill details page."""
    try:
        drill_id = int(request.POST.get("drill", ""))
    except ValueError:
        drill_id = None
    drill = Drill.objects.available_to(request.user).filter(pk=drill_id).first() if drill_id else None
    if drill is None:
        messages.error(request, "That drill isn't available.")
        return redirect("drills:library")

    target = request.POST.get("session", "new")
    with transaction.atomic():
        if target == "new":
            session = TrainingSession.objects.create(user=request.user)  # draft, standard workload
            position = 0
        else:
            try:
                session = TrainingSession.objects.select_for_update().get(pk=int(target), user=request.user)
            except (ValueError, TrainingSession.DoesNotExist):
                messages.error(request, "Choose one of your own sessions.")
                return redirect(drill)
            if session.items.count() >= workload.MAX_DRILLS:
                messages.error(request, f"“{session.name}” already has {workload.MAX_DRILLS} drills, the maximum.")
                return redirect(drill)
            last = session.items.aggregate(m=Max("position"))["m"]
            position = 0 if last is None else last + 1
        SessionDrill.objects.create(session=session, drill=drill, position=position)
        session.save(update_fields=["updated_at"])

    messages.success(request, f"Added {drill.name} to “{session.name}”.")
    return redirect("training:edit", pk=session.pk)
