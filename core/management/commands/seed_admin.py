import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = (
        "Idempotently ensure the 'admin' superuser exists, with the password from the "
        "ADMIN_PASSWORD env var. No-op if ADMIN_PASSWORD is unset, so it's safe to run on "
        "every build and locally."
    )

    def handle(self, *args, **options):
        password = os.environ.get("ADMIN_PASSWORD")
        if not password:
            self.stdout.write("ADMIN_PASSWORD not set — skipping admin seed.")
            return

        user_model = get_user_model()
        user, created = user_model.objects.get_or_create(
            username="admin",
            defaults={"is_staff": True, "is_superuser": True},
        )
        user.is_staff = True
        user.is_superuser = True
        user.set_password(password)
        user.save()
        self.stdout.write(self.style.SUCCESS(f"admin {'created' if created else 'updated'}."))
