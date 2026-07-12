from django.core.management.base import BaseCommand, CommandError
from django.utils.text import slugify

from core.models import App


class Command(BaseCommand):
    help = "Provision a registered app and mint its publishable + secret key pair (Phase 10)."

    def add_arguments(self, parser):
        parser.add_argument("name", help="Human name, e.g. 'Acme Web'")
        parser.add_argument("--slug", default=None, help="URL-safe namespace (default: from name)")
        parser.add_argument(
            "--origin",
            action="append",
            default=[],
            dest="origins",
            help="Allowed browser origin for the publishable key (repeatable), "
            "e.g. --origin https://app.example.com",
        )

    def handle(self, *args, **options):
        name = options["name"]
        slug = options["slug"] or slugify(name)
        if App.objects.filter(name=name).exists() or App.objects.filter(slug=slug).exists():
            raise CommandError(f"An app named '{name}' (slug '{slug}') already exists.")

        app, secret = App.generate(name=name, slug=slug, allowed_origins=options["origins"])

        self.stdout.write(self.style.SUCCESS(f"Created app '{app.name}' (slug '{app.slug}')."))
        self.stdout.write("")
        self.stdout.write("  Publishable key (safe in the browser):")
        self.stdout.write(f"    {app.publishable_key}")
        self.stdout.write("  Secret key (backend only — shown once, store it now):")
        self.stdout.write(f"    {secret}")
        self.stdout.write("")
        self.stdout.write(
            f"  Allowed origins: {app.allowed_origins or '(none set — add for browser-direct)'}"
        )
