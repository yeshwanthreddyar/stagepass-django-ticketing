from django.contrib import admin
from project_audit.dashboard import dashboard as audit_dashboard
from django.urls import include, path

urlpatterns = [
    path("admin/logs/", audit_dashboard, name="project-audit-dashboard"),
    path("admin/", admin.site.urls),
    path("accounts/", include("django.contrib.auth.urls")),
    path("", include("tickets.urls")),
]
