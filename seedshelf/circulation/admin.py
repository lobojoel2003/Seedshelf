from django.contrib import admin

from .models import Borrower, Checkout, Loan, SeedReturn


@admin.register(Borrower)
class BorrowerAdmin(admin.ModelAdmin):
    list_display = ["display_name", "masked_card", "neighborhood", "created_at"]
    search_fields = ["card_number", "first_name", "last_name", "email"]


class LoanInline(admin.TabularInline):
    model = Loan
    extra = 0
    raw_id_fields = ["lot"]


@admin.register(Checkout)
class CheckoutAdmin(admin.ModelAdmin):
    list_display = ["code", "borrower_display", "channel", "season", "created_at"]
    list_filter = ["channel", "season"]
    search_fields = ["code", "borrower__card_number", "borrower__first_name"]
    readonly_fields = ["code", "season", "client_ref"]
    raw_id_fields = ["borrower"]
    inlines = [LoanInline]


@admin.register(SeedReturn)
class SeedReturnAdmin(admin.ModelAdmin):
    list_display = ["code", "variety", "outcome", "grade", "status", "season", "submitted_at"]
    list_filter = ["status", "outcome", "grade", "season", "channel"]
    search_fields = ["code", "variety__name", "grower_notes"]
    readonly_fields = ["code", "season", "client_ref"]
    raw_id_fields = ["loan", "borrower", "resulting_lot"]
