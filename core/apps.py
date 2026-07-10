from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "core"

    def ready(self):
        # Register Procrastinate tasks so the worker (and defer calls) can find them.
        from . import tasks  # noqa: F401
