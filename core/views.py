from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render


def landing(request):
    """Public landing page. Signed-in players go straight to their dashboard."""
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "landing.html")


@login_required
def dashboard(request):
    """TEMPORARY STUB so login/signup have somewhere to land.

    Batch 2 replaces this with the real player dashboard (interface 5).
    """
    return render(request, "dashboard_stub.html")
