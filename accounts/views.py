from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login
from django.contrib.auth.views import PasswordResetConfirmView
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.utils.http import url_has_allowed_host_and_scheme

from .forms import ForgotPasswordForm, LoginForm, NewPasswordForm, SignupForm

User = get_user_model()


def _safe_next(request):
    """Return the ?next= target only if it points back at this site."""
    target = request.POST.get("next") or request.GET.get("next") or ""
    if target and url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        return target
    return ""


def signup(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    form = SignupForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Welcome to ONETOUCH! Your account is ready.")
        return redirect("dashboard")
    return render(request, "signup.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    form = LoginForm(request.POST or None)
    next_url = _safe_next(request)

    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].strip().lower()
        password = form.cleaned_data["password"]

        # Players log in with email. Accounts made with `createsuperuser`
        # have a plain username, so fall back to looking the user up by email.
        user = authenticate(request, username=email, password=password)
        if user is None:
            match = User.objects.filter(email__iexact=email).first()
            if match is not None:
                user = authenticate(request, username=match.get_username(), password=password)

        if user is not None:
            login(request, user)
            if form.cleaned_data["remember_me"]:
                request.session.set_expiry(settings.REMEMBER_ME_SECONDS)
            else:
                request.session.set_expiry(0)  # ends when the browser closes
            return redirect(next_url or settings.LOGIN_REDIRECT_URL)

        form.add_error(None, "Incorrect email or password.")

    return render(request, "login.html", {"form": form, "next": next_url})


def forgot_password(request):
    """Send a reset link. The response never reveals whether the email exists."""
    if request.method == "POST":
        form = ForgotPasswordForm(request.POST)
        if form.is_valid():
            form.save(
                request=request,
                use_https=request.is_secure(),
                from_email=settings.DEFAULT_FROM_EMAIL,
                subject_template_name="emails/password_reset_subject.txt",
                email_template_name="emails/password_reset_email.txt",
            )
            return redirect(f"{request.path}?sent=1")
    else:
        form = ForgotPasswordForm()

    return render(
        request,
        "forgot_password.html",
        {"form": form, "sent": request.GET.get("sent") == "1"},
    )


class ResetConfirmView(PasswordResetConfirmView):
    """Page the emailed link opens, where the player chooses a new password."""

    template_name = "reset_confirm.html"
    form_class = NewPasswordForm
    success_url = reverse_lazy("accounts:login")

    def form_valid(self, form):
        messages.success(self.request, "Password updated. You can log in now.")
        return super().form_valid(form)
