import io

import qrcode
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required, permission_required
from django.db import OperationalError
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_http_methods, require_safe

from .forms import BookForm, CheckCodeForm, EventForm, RegisterForm
from .models import Booking, Event, Ticket
from .services import BookingClosed, book, check_in


@require_safe
def event_list(request):
    active = Event.objects.filter(is_public=True, starts_at__gt=timezone.now()).select_related("organizer")
    category = request.GET.get("category", "")
    if category in Event.Category.values:
        active = active.filter(category=category)
    else:
        category = ""
    return render(request, "tickets/discover.html", {
        "events": active, "category": category, "categories": Event.Category.choices,
    })


@require_http_methods(["GET", "POST"])
def event_detail(request, pk):
    event = get_object_or_404(Event, pk=pk, is_public=True)
    form = BookForm(request.POST or None)
    if request.method == "POST":
        if not request.user.is_authenticated:
            return redirect(f"{reverse('login')}?next={reverse('event-detail', args=[event.pk])}")
        if form.is_valid():
            try:
                booking = book(event.pk, request.user, form.cleaned_data["quantity"], request.build_absolute_uri("/")[:-1])
            except BookingClosed as exc:
                form.add_error(None, str(exc))
            except OperationalError as exc:
                if "locked" not in str(exc).lower():
                    raise
                form.add_error(None, "Booking is busy. No order was created; try again in a moment.")
            else:
                messages.success(request, "Tickets reserved. This was a simulated payment.")
                return redirect("booking-detail", pk=booking.pk)
            event.refresh_from_db()
    return render(request, "tickets/event_detail.html", {"event": event, "form": form})


@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return redirect("event-list")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        login(request, form.save())
        messages.success(request, "Your attendee account is ready.")
        return redirect("event-list")
    return render(request, "registration/register.html", {"form": form})


@login_required
@require_safe
def bookings(request):
    orders = Booking.objects.filter(attendee=request.user).select_related("event")
    return render(request, "tickets/bookings.html", {"orders": orders})


@login_required
@require_safe
def booking_detail(request, pk):
    order = get_object_or_404(Booking.objects.select_related("event", "payment").prefetch_related("tickets"), pk=pk, attendee=request.user)
    return render(request, "tickets/booking_detail.html", {"order": order})


@login_required
@require_safe
def qr_image(request, code):
    ticket = get_object_or_404(Ticket, code=code, booking__attendee=request.user)
    scan_url = request.build_absolute_uri(reverse("ticket-scan", args=[ticket.code]))
    src = qrcode.make(scan_url)
    target = io.BytesIO()
    src.save(target, format="PNG")
    response = HttpResponse(target.getvalue(), content_type="image/png")
    response["Cache-Control"] = "private, no-store"
    return response


@login_required
@permission_required("tickets.add_event", raise_exception=True)
@require_http_methods(["GET", "POST"])
def organizer(request):
    form = CheckCodeForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        return redirect("ticket-scan", code=form.cleaned_data["code"])
    events = (Event.objects.filter(organizer=request.user)
        .annotate(checked=Count("bookings__tickets", filter=Q(bookings__tickets__checked_at__isnull=False))))
    stats = Booking.objects.filter(event__organizer=request.user).aggregate(tickets=Sum("quantity"), total=Sum("total"))
    return render(request, "tickets/organizer.html", {"events": events, "stats": stats, "code_form": form})



@login_required
@permission_required("tickets.add_event", raise_exception=True)
@require_http_methods(["GET", "POST"])
def event_create(request):
    form = EventForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        event = form.save(commit=False)
        event.organizer = request.user
        event.remaining = event.capacity
        event.save()
        messages.success(request, "Event created.")
        return redirect("organizer")
    return render(request, "tickets/event_create.html", {"form": form})


@login_required
@permission_required("tickets.add_event", raise_exception=True)
@require_http_methods(["GET", "POST"])
def ticket_scan(request, code):
    ticket = get_object_or_404(Ticket.objects.select_related("booking__event", "booking__attendee"), code=code, booking__event__organizer=request.user)
    if request.method == "POST":
        if check_in(code, request.user):
            messages.success(request, "Ticket verified and attendance recorded.")
        else:
            messages.warning(request, "This ticket was already used.")
        return redirect("ticket-scan", code=code)
    return render(request, "tickets/scan.html", {"ticket": ticket})
