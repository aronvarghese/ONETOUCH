from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from training.models import TrainingSession

from .models import Category, Drill, Favourite

PAGE_SIZE = 12


def _with_favourite_flag(queryset, user):
    return queryset.annotate(
        is_favourite=Exists(Favourite.objects.filter(user=user, drill=OuterRef("pk")))
    )


@login_required
def library(request):
    """Browse published drills. Search by name, filter by skill category."""
    query = request.GET.get("q", "").strip()[:80]
    category_slug = request.GET.get("category", "").strip()

    categories = list(Category.objects.all())
    active_category = next((c for c in categories if c.slug == category_slug), None)

    drills = _with_favourite_flag(Drill.objects.published().select_related("category"), request.user)
    if active_category:
        drills = drills.filter(category=active_category)
    if query:
        drills = drills.filter(name__icontains=query)

    paginator = Paginator(drills, PAGE_SIZE)
    page = paginator.get_page(request.GET.get("page"))

    params = request.GET.copy()
    params.pop("page", None)

    return render(request, "drill_library.html", {
        "page": page,
        "categories": categories,
        "active_category": active_category,
        "q": query,
        "total": paginator.count,
        "has_filters": bool(query or active_category),
        "querystring": params.urlencode(),
    })


@login_required
def detail(request, slug):
    drill = get_object_or_404(
        _with_favourite_flag(Drill.objects.available_to(request.user).select_related("category"), request.user),
        slug=slug,
    )
    sessions = TrainingSession.objects.filter(user=request.user).order_by("-updated_at")[:20]
    return render(request, "drill_details.html", {"drill": drill, "sessions": sessions})


@login_required
@require_POST
def toggle_favourite(request, slug):
    drill = get_object_or_404(Drill.objects.available_to(request.user), slug=slug)
    favourite, created = Favourite.objects.get_or_create(user=request.user, drill=drill)
    if not created:
        favourite.delete()
    favourited = created

    if request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({"favourited": favourited})

    messages.success(
        request,
        f"Saved {drill.name} to your favourites." if favourited else f"Removed {drill.name} from your favourites.",
    )
    target = request.POST.get("next", "")
    if not (target and url_has_allowed_host_and_scheme(target, {request.get_host()}, request.is_secure())):
        target = drill.get_absolute_url()
    return redirect(target)
