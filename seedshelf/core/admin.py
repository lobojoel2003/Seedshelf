from django.contrib import admin
from django.db import models

from .models import LibraryProfile


@admin.register(LibraryProfile)
class LibraryProfileAdmin(admin.ModelAdmin):
    formfield_overrides = {models.URLField: {"assume_scheme": "https"}}
    fieldsets = [
        (None, {"fields": ["name", "host_library", "tagline", "about", "contact_email"]}),
        ("Labels & QR codes", {"fields": ["public_url", "label_footer"]}),
        (
            "Lending rules",
            {"fields": ["max_packets_per_visit", "return_due_month", "low_stock_threshold"]},
        ),
        ("Germination", {"fields": ["min_germination_rate", "retest_after_months"]}),
        (
            "Kiosk",
            {"fields": ["kiosk_allow_anonymous", "kiosk_auto_register_cards", "kiosk_idle_seconds"]},
        ),
    ]

    def has_add_permission(self, request) -> bool:
        return not LibraryProfile.objects.exists()

    def has_delete_permission(self, request, obj=None) -> bool:
        return False


admin.site.site_header = "Seedshelf administration"
admin.site.site_title = "Seedshelf"
admin.site.index_title = "Seed library data"
