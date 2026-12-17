from django.apps import AppConfig
from django.db.models.signals import post_migrate


def _create_default_categories(sender, **kwargs):
    from django.db.utils import OperationalError, ProgrammingError

    from .categories import ensure_default_categories

    try:
        ensure_default_categories()
    except (OperationalError, ProgrammingError):
        # The drills tables don't exist yet (migrations not created/applied). Nothing to do.
        pass


class DrillsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "drills"

    def ready(self):
        # After `migrate`, make sure the nine skill categories exist.
        post_migrate.connect(_create_default_categories, sender=self)
