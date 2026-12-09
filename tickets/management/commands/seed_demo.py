from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from tickets.models import Event


class Command(BaseCommand):
    help = "Create local demo accounts and a fictional event lineup."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Demo seeding is only available with DJANGO_DEBUG=1.")
        users = get_user_model()
        crew, _ = Group.objects.get_or_create(name="StagePass organizers")
        crew.permissions.add(Permission.objects.get(content_type__app_label="tickets", codename="add_event"))
        organizer, organizer_new = users.objects.get_or_create(
            username="demo_organizer", defaults={"email": "organizer@example.test"},
        )
        attendee, attendee_new = users.objects.get_or_create(
            username="demo_attendee", defaults={"email": "attendee@example.test"},
        )
        for user, new in [(organizer, organizer_new), (attendee, attendee_new)]:
            if new:
                user.set_password("StagePass-Demo2026!")
                user.save(update_fields=["password"])
        organizer.groups.add(crew)
        lineup = [
            ("Indie After Dark", "music", "The Listening Room", 3, "499", 48,
             "An intimate evening with home-grown bands, late-night riffs, and a warm little crowd. Doors open 30 minutes before the music starts."),
            ("Build Something Weekend", "tech", "The Workshop Hall", 7, "299", 34,
             "Grab a seat for an afternoon of lightning talks, practical demos, and conversations about the things we build together."),
            ("Print & Play Studio", "creative", "Paperplane Arts", 11, "749", 24,
             "Make a mini poster from scratch in a guided printmaking session. Bring an idea; materials are included."),
            ("The Sunday Courtyard", "community", "Garden District", 14, "0", 60,
             "An easy afternoon of community stalls, independent makers, and good conversations. Entry is free with a pass."),
        ]
        now = timezone.localtime()
        for title, category, venue, days, price, capacity, desc in lineup:
            start = (now + timedelta(days=days)).replace(hour=18, minute=30, second=0, microsecond=0)
            Event.objects.get_or_create(organizer=organizer, title=title, defaults={
                "category": category, "venue": venue, "starts_at": start, "price": Decimal(price),
                "capacity": capacity, "remaining": capacity, "description": desc,
            })
        self.stdout.write(self.style.SUCCESS("Demo accounts and fictional lineup are ready."))
