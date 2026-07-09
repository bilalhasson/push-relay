from django.core.management.base import BaseCommand

from core.services import send_to_label


class Command(BaseCommand):
    help = "Send a test Web Push notification to all subscriptions for a label (dev trigger)."

    def add_arguments(self, parser):
        parser.add_argument("--label", default="bilal")
        parser.add_argument("--title", default="Push Relay")
        parser.add_argument("--body", default="It works — your first notification, delivered.")

    def handle(self, *args, **options):
        result = send_to_label(
            options["label"],
            {"title": options["title"], "body": options["body"]},
        )
        self.stdout.write(self.style.SUCCESS(f"Sent to '{options['label']}': {result}"))
