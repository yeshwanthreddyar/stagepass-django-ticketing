from django.urls import path
from . import views

urlpatterns = [
    path("", views.event_list, name="event-list"),
    path("events/<int:pk>/", views.event_detail, name="event-detail"),
    path("register/", views.register, name="register"),
    path("tickets/", views.bookings, name="bookings"),
    path("orders/<int:pk>/", views.booking_detail, name="booking-detail"),
    path("qr/<uuid:code>.png", views.qr_image, name="qr-image"),
    path("organizer/", views.organizer, name="organizer"),
    path("organizer/events/new/", views.event_create, name="event-create"),
    path("organizer/verify/<uuid:code>/", views.ticket_scan, name="ticket-scan"),
]
