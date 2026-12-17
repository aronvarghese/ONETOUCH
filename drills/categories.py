"""The nine ONETOUCH skill categories (fixed list from the product brief)."""

DEFAULT_CATEGORIES = [
    ("Technical Skills", "technical-skills"),
    ("Passing", "passing"),
    ("Dribbling", "dribbling"),
    ("Shooting", "shooting"),
    ("Fitness & Stamina", "fitness-stamina"),
    ("Defending", "defending"),
    ("First Touch", "first-touch"),
    ("Tactical Awareness", "tactical-awareness"),
    ("Speed & Agility", "speed-agility"),
]


def ensure_default_categories():
    """Create any missing categories. Safe to run repeatedly; never edits existing ones."""
    from .models import Category

    for order, (name, slug) in enumerate(DEFAULT_CATEGORIES, start=1):
        Category.objects.get_or_create(slug=slug, defaults={"name": name, "order": order})
