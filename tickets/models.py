from uuid import uuid4

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.utils import timezone


class Event(models.Model):
    class Category(models.TextChoices):
        TECH = "tech", "Technology"
        MUSIC = "music", "Music"
        CREATIVE = "creative", "Creative"
        COMMUNITY = "community", "Community"

    organizer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="events")
    title = models.CharField(max_length=140)
    category = models.CharField(max_length=20, choices=Category, default=Category.TECH)
    description = models.TextField(max_length=2000)
    venue = models.CharField(max_length=160)
    starts_at = models.DateTimeField()
    capacity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    remaining = models.PositiveIntegerField(default=0)
    price = models.DecimalField(max_digits=9, decimal_places=2, validators=[MinValueValidator(0)])
    is_public = models.BooleanField(default=True)

    class Meta:
        ordering = ["starts_at", "pk"]
        constraints = [
            models.CheckConstraint(condition=models.Q(capacity__gte=1), name="event_positive_capacity"),
            models.CheckConstraint(condition=models.Q(remaining__lte=models.F("capacity")), name="event_remaining_bounds"),
            models.CheckConstraint(condition=models.Q(price__gte=0), name="event_price_nonnegative"),
        ]

    def __str__(self):
        return self.title

    @property
    def bookable(self):
        return self.is_public and self.remaining > 0 and self.starts_at > timezone.now()


class Booking(models.Model):
    event = models.ForeignKey(Event, on_delete=models.PROTECT, related_name="bookings")
    attendee = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="bookings")
    quantity = models.PositiveIntegerField()
    total = models.DecimalField(max_digits=11, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        constraints = [
            models.CheckConstraint(condition=models.Q(quantity__gte=1, quantity__lte=8), name="booking_quantity_bounds"),
            models.CheckConstraint(condition=models.Q(total__gte=0), name="booking_total_nonnegative"),
        ]


class DemoPayment(models.Model):
    booking = models.OneToOneField(Booking, on_delete=models.PROTECT, related_name="payment")
    reference = models.UUIDField(default=uuid4, unique=True, editable=False)
    amount = models.DecimalField(max_digits=11, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    @property
    def status(self):
        return "Simulated • approved"


class Ticket(models.Model):
    booking = models.ForeignKey(Booking, on_delete=models.PROTECT, related_name="tickets")
    code = models.UUIDField(default=uuid4, unique=True, editable=False)
    checked_at = models.DateTimeField(blank=True, null=True)
    checked_by = models.ForeignKey(settings.AUTH_USER_MODEL, blank=True, null=True, on_delete=models.PROTECT)

    class Meta:
        ordering = ["pk"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(checked_at__isnull=True, checked_by__isnull=True) |
                    models.Q(checked_at__isnull=False, checked_by__isnull=False)
                ),
                name="ticket_checkin_audit_pair",
            ),
        ]
