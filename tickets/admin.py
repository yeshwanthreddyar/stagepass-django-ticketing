from django.contrib import admin
from .models import Event, Booking, Ticket, DemoPayment


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title", "organizer", "venue", "starts_at", "capacity", "remaining", "is_public")
    list_filter = ("is_public", "category")
    search_fields = ("title", "venue")
    readonly_fields = ("remaining",)

    def get_readonly_fields(self, request, obj=None):
        return self.readonly_fields + (("capacity",) if obj else ())

    def save_model(self, request, obj, form, change):
        if not change:
            obj.remaining = obj.capacity
        super().save_model(request, obj, form, change)


class ReadOnlyAuditAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(Booking, ReadOnlyAuditAdmin)
admin.site.register(Ticket, ReadOnlyAuditAdmin)
admin.site.register(DemoPayment, ReadOnlyAuditAdmin)
