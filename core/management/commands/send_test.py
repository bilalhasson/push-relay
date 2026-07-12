import json

from django.core.management.base import BaseCommand

from core.services import send_to_label


class Command(BaseCommand):
    help = "Send a test Web Push notification to all subscriptions for a label (dev trigger)."

    def add_arguments(self, parser):
        parser.add_argument("--label", default="bilal")
        parser.add_argument("--title", default="Push Relay")
        parser.add_argument("--body", default="It works — your first notification, delivered.")
        parser.add_argument("--url", default=None, help="click-to-open URL")
        parser.add_argument("--icon", default=None, help="large icon URL (192×192)")
        parser.add_argument("--badge", default=None, help="monochrome badge URL (raster PNG)")
        parser.add_argument("--image", default=None, help="hero image URL (Chrome/Android)")
        parser.add_argument("--tag", default=None, help="collapse key")
        parser.add_argument(
            "--actions",
            default=None,
            help='JSON array, e.g. \'[{"action":"open","title":"Open"}]\'',
        )
        parser.add_argument(
            "--action-urls",
            default=None,
            help='JSON object of per-action URLs, e.g. \'{"open":"https://…"}\'',
        )
        parser.add_argument(
            "--badge-count", type=int, default=None, help="app-icon badge number (0 clears)"
        )
        parser.add_argument("--ttl", type=int, default=None)
        parser.add_argument(
            "--urgency", default=None, choices=["very-low", "low", "normal", "high"]
        )

    def handle(self, *args, **options):
        notification = {"title": options["title"], "body": options["body"]}
        for key in ("url", "icon", "badge", "image", "tag"):
            if options[key]:
                notification[key] = options[key]
        if options["actions"]:
            notification["actions"] = json.loads(options["actions"])
        if options["action_urls"]:
            notification["actionUrls"] = json.loads(options["action_urls"])
        if options["badge_count"] is not None:
            notification["badgeCount"] = options["badge_count"]

        result = send_to_label(
            options["label"], notification, ttl=options["ttl"], urgency=options["urgency"]
        )
        self.stdout.write(self.style.SUCCESS(f"Sent to '{options['label']}': {result}"))
