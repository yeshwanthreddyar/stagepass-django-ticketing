from datetime import timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.core import mail
from django.db import IntegrityError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Booking, DemoPayment, Event, Ticket


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class StagePassTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model()
        cls.owner = users.objects.create_user("owner", password="unique-owner-Pass123")
        cls.other_owner = users.objects.create_user("otherowner", password="other-owner-Pass123")
        permission = Permission.objects.get(content_type__app_label="tickets", codename="add_event")
        cls.owner.user_permissions.add(permission)
        cls.other_owner.user_permissions.add(permission)
        cls.buyer = users.objects.create_user("buyer", email="buyer@example.test", password="buyer-test-Pass123")
        cls.nonbuyer = users.objects.create_user("nonbuyer", password="different-test-Pass123")
        cls.event = Event.objects.create(
            organizer=cls.owner, title="Night Gig", venue="Live Room", description="Live music",
            category="music", capacity=2, remaining=2, price=Decimal("149.00"),
            starts_at=timezone.now() + timedelta(days=3),
        )

    def setUp(self):
        self.event_url = reverse("event-detail", args=[self.event.pk])

    def reserve(self, quantity=1):
        self.client.force_login(self.buyer)
        return self.client.post(self.event_url, {"quantity": quantity, "confirm": "on"})

    def test_public_event_and_category_filters(self):
        self.assertContains(self.client.get(reverse("event-list")), "Night Gig")
        self.assertNotContains(self.client.get(reverse("event-list"), {"category": "tech"}), "Night Gig")
        self.assertContains(self.client.get(self.event_url), "Sign in to reserve")

    def test_registration_and_dedicated_login(self):
        self.assertContains(self.client.get(reverse("login")), "Sign in")
        response = self.client.post(reverse("register"), {
            "username": "freshattendee", "email": "fresh@example.test",
            "password1": "Sufficient-Sample-43", "password2": "Sufficient-Sample-43",
        })
        self.assertRedirects(response, reverse("event-list"))
        user = get_user_model().objects.get(username="freshattendee")
        self.assertFalse(user.has_perm("tickets.add_event"))
        self.assertEqual(self.client.get(reverse("organizer")).status_code, 403)

    def test_booking_issues_tickets_receipt_and_console_email_payload(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.reserve(2)
        b = Booking.objects.get()
        self.assertRedirects(response, reverse("booking-detail", args=[b.pk]))
        self.assertEqual(DemoPayment.objects.get().amount, Decimal("298.00"))
        self.event.refresh_from_db()
        self.assertEqual(self.event.remaining, 0)
        self.assertEqual(Ticket.objects.count(), 2)
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("No money was collected", mail.outbox[0].body)
        self.assertContains(self.client.get(reverse("booking-detail", args=[b.pk])), "Simulated receipt")
        code = Ticket.objects.first().code
        picture = self.client.get(reverse("qr-image", args=[code]))
        self.assertEqual(picture["Content-Type"], "image/png")
        self.assertTrue(picture.content.startswith(b"\x89PNG\r\n\x1a\n"))
        self.assertIn("no-store", picture["Cache-Control"])

    def test_cannot_book_past_capacity_or_without_payment_notice_consent(self):
        self.assertContains(self.reserve(3), "Not enough tickets")
        self.assertContains(self.client.post(self.event_url, {"quantity": 1}), "This field is required.")
        self.reserve(2)
        self.assertContains(self.reserve(1), "Not enough tickets")
        self.assertEqual(Booking.objects.count(), 1)
        self.event.refresh_from_db()
        self.assertEqual(self.event.remaining, 0)

    def test_persist_failure_rolls_back_capacity(self):
        from .services import book

        with patch("tickets.services.Ticket.objects.bulk_create", side_effect=IntegrityError("fixture")):
            with self.assertRaises(IntegrityError):
                book(self.event.pk, self.buyer, 1, "http://testserver")
        self.event.refresh_from_db()
        self.assertEqual(self.event.remaining, 2)
        self.assertEqual(Booking.objects.count(), 0)
        self.assertEqual(DemoPayment.objects.count(), 0)

    def test_buyers_cannot_open_another_account_order_or_qr(self):
        self.reserve(1)
        b = Booking.objects.get()
        self.client.force_login(self.nonbuyer)
        self.assertEqual(self.client.get(reverse("booking-detail", args=[b.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("qr-image", args=[b.tickets.get().code])).status_code, 404)

    def test_only_own_organizer_can_check_in_once_and_get_is_read_only(self):
        self.reserve(1)
        t = Ticket.objects.get()
        scan = reverse("ticket-scan", args=[t.code])
        self.assertEqual(self.client.get(scan).status_code, 403)
        self.client.force_login(self.other_owner)
        self.assertEqual(self.client.post(scan).status_code, 404)
        self.client.force_login(self.owner)
        self.assertContains(self.client.get(scan), "has not been used")
        t.refresh_from_db()
        self.assertIsNone(t.checked_at)
        first = self.client.post(scan, follow=True)
        self.assertContains(first, "Ticket verified and attendance recorded")
        t.refresh_from_db()
        moment = t.checked_at
        again = self.client.post(scan, follow=True)
        self.assertContains(again, "This ticket was already used")
        t.refresh_from_db()
        self.assertEqual(t.checked_at, moment)
        self.assertEqual(t.checked_by, self.owner)

    def test_create_event_requires_organizer_and_rejects_past_start(self):
        path = reverse("event-create")
        self.client.force_login(self.buyer)
        self.assertEqual(self.client.get(path).status_code, 403)
        self.client.force_login(self.owner)
        data = {
            "title": "Creative meetup", "venue": "Studio", "description": "Demo",
            "starts_at": (timezone.localtime() - timedelta(days=1)).strftime("%Y-%m-%dT%H:%M"),
            "category": "creative", "capacity": 15, "price": "199.00", "is_public": "on",
        }
        self.assertContains(self.client.post(path, data), "Choose a future date and time")
        data["starts_at"] = (timezone.localtime() + timedelta(days=2)).strftime("%Y-%m-%dT%H:%M")
        self.assertRedirects(self.client.post(path, data), reverse("organizer"))
        e = Event.objects.get(title="Creative meetup")
        self.assertEqual(e.remaining, 15)
        self.assertEqual(e.organizer, self.owner)

    def test_csrf_required_for_mutations(self):
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.buyer)
        self.assertEqual(c.post(self.event_url, {"quantity": 1, "confirm": "on"}).status_code, 403)
        self.assertEqual(Booking.objects.count(), 0)
