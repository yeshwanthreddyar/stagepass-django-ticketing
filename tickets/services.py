from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models import F
from django.urls import reverse
from django.utils import timezone

from .models import Booking, DemoPayment, Event, Ticket


class BookingClosed(ValueError):
    pass


@transaction.atomic
def book(event_id, attendee, count, origin):
    if type(count) is not int or not 1 <= count <= 8:
        raise ValueError("Book between 1 and 8 tickets per order.")
    # One conditional write performs reservation; never perform read/check/decrement as separate writes.
    changed = Event.objects.filter(
        pk=event_id, is_public=True, starts_at__gt=timezone.now(), remaining__gte=count,
    ).update(remaining=F("remaining") - count)
    if not changed:
        raise BookingClosed("Not enough tickets, or booking is closed. Please refresh and try again.")
    event = Event.objects.get(pk=event_id)
    booking = Booking.objects.create(event=event, attendee=attendee, quantity=count, total=event.price * count)
    payment = DemoPayment.objects.create(booking=booking, amount=booking.total)
    Ticket.objects.bulk_create(Ticket(booking=booking) for _ in range(count))
    if attendee.email:
        booking_url = origin + reverse("booking-detail", args=[booking.pk])
        transaction.on_commit(lambda: send_mail(
            f"Your StagePass tickets: {event.title}",
            f"Reserved: {count} ticket(s) for {event.title}.\nSimulated payment: ₹{payment.amount}. No money was collected.\nSign in to view your QR tickets: {booking_url}",
            settings.DEFAULT_FROM_EMAIL, [attendee.email], fail_silently=True,
        ))
    return booking


def check_in(code, organizer):
    moment = timezone.now()
    return Ticket.objects.filter(
        code=code, booking__event__organizer=organizer, checked_at__isnull=True,
    ).update(checked_at=moment, checked_by=organizer) == 1
