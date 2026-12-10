from django.contrib import admin

from .models import Crop, SeedLot, Variety


@admin.register(Crop)
class CropAdmin(admin.ModelAdmin):
    list_display = [
        "name",
        "botanical_name",
        "code",
        "pollination",
        "difficulty",
        "isolation_distance_m",
        "min_plants",
        "viability_years",
    ]
    list_filter = ["pollination", "difficulty", "life_cycle", "family"]
    search_fields = ["name", "botanical_name", "code"]


class SeedLotInline(admin.TabularInline):
    model = SeedLot
    extra = 0
    fields = ["code", "source", "harvest_year", "packets_on_hand", "status", "germination_rate"]
    readonly_fields = ["code"]
    show_change_link = True


@admin.register(Variety)
class VarietyAdmin(admin.ModelAdmin):
    list_display = ["name", "crop", "is_heirloom", "is_local", "is_hybrid", "days_to_maturity"]
    list_filter = ["crop", "is_heirloom", "is_local", "is_hybrid"]
    search_fields = ["name", "crop__name", "description"]
    prepopulated_fields = {"slug": ["name"]}
    inlines = [SeedLotInline]


@admin.register(SeedLot)
class SeedLotAdmin(admin.ModelAdmin):
    list_display = [
        "code",
        "variety",
        "source",
        "harvest_year",
        "packets_on_hand",
        "status",
        "grade",
        "germination_rate",
        "labels_need_reprint",
    ]
    list_filter = ["status", "source", "grade", "harvest_year", "variety__crop"]
    search_fields = ["code", "variety__name", "source_name"]
    readonly_fields = ["code", "created_at", "updated_at"]
    raw_id_fields = ["parent"]
    autocomplete_fields = ["variety"]
