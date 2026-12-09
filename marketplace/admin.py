from django.contrib import admin
from .models import ClientProfile, ProviderProfile, Listing, Booking, Review, Concern

from django.urls import reverse
from django.utils.html import format_html


@admin.register(ProviderProfile)
class ProviderProfileAdmin(admin.ModelAdmin):
    list_display = (
        "user", "category", "approval_status", "dbs_status",
        "dbs_on_update_service", "dbs_expires_at", "stripe_onboarded",
    )
    list_filter = ("approval_status", "dbs_status", "category", "stripe_onboarded", "dbs_on_update_service")
    search_fields = ("user__username", "user__email", "postcode", "dbs_certificate_number")
    readonly_fields = ("dbs_consent_given_at", "dbs_certificate_link")
    fieldsets = (
        (None, {"fields": ("user", "category", "bio", "photo")}),
        ("Service details", {"fields": (
            "care_type", "cleaning_type", "hourly_rate_pence",
            "postcode", "service_radius_km",
        )}),
        ("DBS submission (provider-supplied - verify before approving)", {"fields": (
            "date_of_birth", "dbs_certificate_number", "dbs_on_update_service",
            "dbs_certificate_link", "dbs_consent_given", "dbs_consent_given_at",
        )}),
        ("Staff-verified status", {"fields": (
            "dbs_status", "dbs_verified_at", "dbs_expires_at",
            "references_count", "references_verified", "approval_status",
        )}),
        ("Payments", {"fields": ("stripe_account_id", "stripe_onboarded")}),
    )
    actions = ["approve_providers", "suspend_providers"]

    @admin.display(description="DBS certificate photo")
    def dbs_certificate_link(self, obj):
        if obj and obj.pk and obj.dbs_certificate_photo:
            url = reverse("dbs_certificate_download", args=[obj.pk])
            return format_html('<a href="{}" target="_blank" rel="noopener">View certificate (staff only)</a>', url)
        return "Not uploaded"

    @admin.action(description="Approve selected providers (DBS must be verified)")
    def approve_providers(self, request, queryset):
        eligible = queryset.filter(dbs_status=ProviderProfile.DbsStatus.VERIFIED)
        skipped = queryset.count() - eligible.count()
        updated = eligible.update(approval_status=ProviderProfile.ApprovalStatus.APPROVED)
        self.message_user(request, f"{updated} provider(s) approved.")
        if skipped:
            self.message_user(
                request,
                f"{skipped} skipped: set DBS status to Verified first.",
                level="warning",
            )

    @admin.action(description="Suspend selected providers")
    def suspend_providers(self, request, queryset):
        updated = queryset.update(approval_status=ProviderProfile.ApprovalStatus.SUSPENDED)
        self.message_user(request, f"{updated} provider(s) suspended.")


@admin.register(Listing)
class ListingAdmin(admin.ModelAdmin):
    list_display = ("title", "provider", "category", "active", "created_at")
    list_filter = ("category", "active")


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = (
        "id", "client", "provider", "status", "payment_status",
        "total_amount_pence", "platform_fee_pence", "start_date",
    )
    list_filter = ("status", "payment_status")
    readonly_fields = ("total_amount_pence", "platform_fee_pence", "provider_payout_pence")


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    # This IS the review moderation queue: filter by "published = No" to
    # see what's waiting, then bulk-publish.
    list_display = ("booking", "rating", "published", "created_at")
    list_filter = ("published", "rating")
    actions = ["publish_reviews"]

    @admin.action(description="Publish selected reviews")
    def publish_reviews(self, request, queryset):
        from django.utils import timezone
        updated = queryset.update(published=True, moderated_at=timezone.now())
        self.message_user(request, f"{updated} review(s) published.")


@admin.register(Concern)
class ConcernAdmin(admin.ModelAdmin):
    list_display = ("id", "booking", "raised_by_client", "raised_by_provider", "resolved", "created_at")
    list_filter = ("resolved",)