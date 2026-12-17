import re
from urllib.parse import parse_qs, urlparse

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Q
from django.templatetags.static import static
from django.urls import reverse
from django.utils.text import slugify

_YOUTUBE_ID = re.compile(r"^[A-Za-z0-9_-]{11}$")
_YOUTUBE_HOSTS = {
    "youtube.com", "www.youtube.com", "m.youtube.com",
    "youtube-nocookie.com", "www.youtube-nocookie.com", "youtu.be",
}


def extract_youtube_id(url):
    """Return the 11-character video id from a YouTube link, or '' if it isn't one."""
    if not url:
        return ""
    try:
        parsed = urlparse(url.strip())
    except ValueError:
        return ""
    if parsed.scheme not in ("http", "https") or parsed.netloc.lower() not in _YOUTUBE_HOSTS:
        return ""

    candidate = ""
    if parsed.netloc.lower() == "youtu.be":
        candidate = parsed.path.strip("/").split("/")[0]
    elif parsed.path == "/watch":
        candidate = (parse_qs(parsed.query).get("v") or [""])[0]
    else:
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) >= 2 and parts[0] in ("embed", "shorts", "live", "v"):
            candidate = parts[1]
    return candidate if _YOUTUBE_ID.match(candidate) else ""


class Category(models.Model):
    name = models.CharField(max_length=60, unique=True)
    slug = models.SlugField(max_length=60, unique=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order", "name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class DrillQuerySet(models.QuerySet):
    def published(self):
        """Public drills: published by an administrator (no owner)."""
        return self.filter(is_published=True, owner__isnull=True)

    def available_to(self, user):
        """Public drills plus the user's own private drills."""
        return self.filter(Q(is_published=True, owner__isnull=True) | Q(owner=user))


class Drill(models.Model):
    DIFFICULTY_CHOICES = [
        (1, "Gentle"),
        (2, "Moderate"),
        (3, "Demanding"),
    ]

    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="drills")
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, blank=True)
    short_description = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    instructions = models.TextField(blank=True, help_text="One step per line.")
    equipment = models.CharField(max_length=200, blank=True, help_text="Comma-separated, e.g. Ball, 4 cones")
    difficulty = models.PositiveSmallIntegerField(choices=DIFFICULTY_CHOICES, default=1)
    difficulty_note = models.CharField(max_length=160, blank=True, help_text="Plain-language description of how hard this feels.")
    duration_minutes = models.PositiveSmallIntegerField(
        default=5, validators=[MinValueValidator(1), MaxValueValidator(60)]
    )
    sets = models.PositiveSmallIntegerField(null=True, blank=True)
    reps = models.CharField(max_length=60, blank=True, help_text='e.g. "10 each foot"')
    safety_notes = models.TextField(blank=True)
    youtube_url = models.URLField(blank=True, help_text="One YouTube demonstration video (watch, youtu.be or embed link).")
    image = models.ImageField(upload_to="drills/", blank=True)

    # Public drills have no owner and are published by an administrator.
    # Private custom drills (Batch 4) have an owner and are never published.
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.CASCADE, related_name="private_drills",
    )
    is_published = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = DrillQuerySet.as_manager()

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name

    def clean(self):
        if self.owner_id and self.is_published:
            raise ValidationError({"is_published": "Private drills cannot be published."})
        if self.youtube_url and not extract_youtube_id(self.youtube_url):
            raise ValidationError({"youtube_url": "Enter a valid YouTube video link."})

    def save(self, *args, **kwargs):
        if not self.slug:
            base = slugify(self.name) or "drill"
            slug, n = base, 2
            while Drill.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base}-{n}"
                n += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("drills:detail", args=[self.slug])

    # ---- display helpers -------------------------------------------------
    @property
    def thumb_url(self):
        return self.image.url if self.image else static("images/placeholders/drill-placeholder.svg")

    @property
    def youtube_id(self):
        return extract_youtube_id(self.youtube_url)

    @property
    def equipment_list(self):
        return [item.strip() for item in self.equipment.split(",") if item.strip()]

    @property
    def instruction_steps(self):
        return [line.strip() for line in self.instructions.splitlines() if line.strip()]

    @property
    def difficulty_dots(self):
        return [i < self.difficulty for i in range(3)]

    @property
    def volume_text(self):
        parts = []
        if self.sets:
            parts.append(f"{self.sets} set{'s' if self.sets != 1 else ''}")
        if self.reps:
            parts.append(self.reps)
        return " · ".join(parts)


class Favourite(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favourite_drills")
    drill = models.ForeignKey(Drill, on_delete=models.CASCADE, related_name="favourited_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "drill"], name="unique_favourite_per_user_drill"),
        ]

    def __str__(self):
        return f"{self.user} ♥ {self.drill}"
