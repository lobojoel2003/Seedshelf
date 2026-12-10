from django.contrib import admin

from .models import GerminationCount, GerminationTest


class GerminationCountInline(admin.TabularInline):
    model = GerminationCount
    extra = 0


@admin.register(GerminationTest)
class GerminationTestAdmin(admin.ModelAdmin):
    list_display = ["lot", "started_on", "seeds_sown", "germinated", "status"]
    list_filter = ["status", "method"]
    search_fields = ["lot__code", "lot__variety__name"]
    raw_id_fields = ["lot"]
    inlines = [GerminationCountInline]
