# StagePass | Event Management & Ticket Booking

StagePass is a standalone Django portfolio project with a warm, animated ticket-stage illustration and a responsive event catalog, ticket wallet, and organizer desk. The illustration is included as a local SVG; it uses no external assets and respects reduced-motion preferences.

## What you can do

- Browse and filter upcoming events by category. Dedicated sign-in and registration pages let users create attendee accounts.
- Reserve up to eight tickets in one order. A clearly labeled **demo payment** creates a receipt but never asks for a card, calls a payment processor, or moves money.
- Open a private, unique QR pass for each seat. Confirmation email is rendered to the server terminal instead of being sent to a real inbox.
- Sign in as an organizer to publish events and see reservations, simulated booking totals, and check-in counts for events you own.
- Open a pass's QR link or paste the printed code at the organizer desk. Opening the link only shows its status; a separate confirmation records attendance once.

## Run on Windows

Install **Python 3.10 or newer**. Extract the ZIP and open PowerShell in the folder containing `manage.py`.

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py seed_demo
.\.venv\Scripts\python.exe manage.py runserver
```

Open <http://127.0.0.1:8000/>. These commands call Python directly, so you do not need to change PowerShell execution policy. On macOS or Linux, use `python3 -m venv .venv` and replace `.\.venv\Scripts\python.exe` with `.venv/bin/python`.

### Try the full flow

| Local demo role | Username | Password |
| --- | --- | --- |
| Attendee | `demo_attendee` | `StagePass-Demo2026!` |
| Organizer | `demo_organizer` | `StagePass-Demo2026!` |

1. Sign in as the attendee, open an event, confirm the simulated-payment notice, and reserve tickets.
2. Open **My tickets**, then an order and its QR passes. Copy one pass UUID and check the server terminal for the confirmation message.
3. Sign out and sign in as the organizer. Open **Organizer**, paste the UUID in **Verify a ticket**, and confirm check-in. The same QR cannot be used twice.
4. Use **Create event** for a future date, set capacity and price, and check **Publish to Discover**. The new event appears in the catalog.

These are dummy credentials for a local development database only. Registration never grants organizer permissions. To grant an organizer role for a separate local demo account, create a superuser with `manage.py createsuperuser`, sign in to `/admin/`, and add the account to the **StagePass organizers** group created by `seed_demo`.

A QR stores a link to the server that generated it. If the app is running on `127.0.0.1`, a different phone cannot follow that local address; use the printed UUID on the organizer desk on the same machine. Use fictional input only. This demo is not a production ticketing or payment deployment.

## How the app works

- **Capacity:** A single conditional database update reserves seats only if enough remain, the listing is public, and the start time is still in the future. This update, the order, simulated receipt, and QR ticket records share one database transaction; any failure rolls them all back.
- **Check-in:** A conditional update sets the check-in time and staff account only for an unused pass owned by that organizer. GET never changes attendance.
- **Access:** Ordinary attendees can access only their own order and QR images. Event and gate tools require organizer permission; verification is further scoped to the organizer's own events.
- **Data:** SQLite and the console email backend require no extra service. The app uses Indian rupees and IST in the UI. Local development uses a random Django secret at startup unless `DJANGO_SECRET_KEY` is set; a server restart may require signing in again. Debug-off mode requires an environment secret and secure-cookie HTTPS.

| Location | Purpose |
| --- | --- |
| `tickets/models.py` | Event, booking, simulated receipt and QR pass records |
| `tickets/services.py` | Atomic reservations, confirmation message, and one-time attendance |
| `tickets/views.py` | Discover, attendee wallet, and organizer entry points |
| `templates/` | Standalone catalog, account pages, checkout, and organizer UI |
| `static/tickets/` | Stage illustration and responsive styling |

## Verify locally

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe manage.py test
```

Tests cover registration permissions, checkout and notification, sold-out protection, rollback, QR privacy, ownership, CSRF, and duplicate check-in.

## Admin and audit logs

Run `python manage.py migrate`, then open `/admin/` on this project's address.
For a fresh database, use `python manage.py createsuperuser` and enter a unique
password at the hidden prompt.

- **Audit logs > Request and sign-in events** shows route patterns, response
  statuses, sign-ins, sign-outs, and failed sign-ins. Actor IDs match user IDs.
- **Administration > Log entries** shows changes made through Django Admin.
- Both views are read-only and restricted to superusers. The audit table does
  not store passwords, raw URLs, query parameters, form data, or uploads.
  Static files, routine admin reads, historical logs, and external service logs
  are not collected. Manage the audit table's retention with your database.

Open `/admin/logs/` for the separate, searchable audit dashboard. It combines
app requests, authentication events, and Django Admin changes in a single
timeline. Sign in with the same active Django superuser account.
