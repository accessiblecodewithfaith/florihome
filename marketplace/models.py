from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from .storage import private_storage


class ClientProfile(models.Model):
    """One-to-one extension of a CLIENT user with client-specific fields."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="client_profile"
    )
    address = models.CharField(max_length=255, blank=True)
    postcode = models.CharField(max_length=10, blank=True)

    def __str__(self):
        return f"Client: {self.user}"


class ProviderProfile(models.Model):
    """One-to-one extension of a PROVIDER user — this is the model the
    admin panel revolves around: approval status, DBS status, and Stripe
    Connect status all live here so staff can manage a provider's whole
    lifecycle from one screen."""

    class Category(models.TextChoices):
        CARE = "CARE", "Care"
        CLEANING = "CLEANING", "Cleaning"

    class CareType(models.TextChoices):
        HOURLY = "HOURLY", "Hourly"
        OVERNIGHT = "OVERNIGHT", "Overnight"
        LIVE_IN = "LIVE_IN", "Live-in"

    class CleaningType(models.TextChoices):
        GENERAL = "GENERAL", "General"
        DEEP = "DEEP", "Deep clean"
        END_OF_TENANCY = "END_OF_TENANCY", "End of tenancy"
        VISITING_HOUSEKEEPER = "VISITING_HOUSEKEEPER", "Visiting housekeeper"
        LIVE_IN_HOUSEKEEPER = "LIVE_IN_HOUSEKEEPER", "Live-in housekeeper"

    class DbsStatus(models.TextChoices):
        NOT_STARTED = "NOT_STARTED", "Not started"
        PENDING = "PENDING", "Pending"
        VERIFIED = "VERIFIED", "Verified"
        EXPIRED = "EXPIRED", "Expired"

    class ApprovalStatus(models.TextChoices):
        PENDING = "PENDING", "Pending review"
        APPROVED = "APPROVED", "Approved"
        SUSPENDED = "SUSPENDED", "Suspended"
        REJECTED = "REJECTED", "Rejected"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="provider_profile"
    )
    bio = models.TextField(blank=True)
    photo = models.ImageField(upload_to="provider_photos/", blank=True, null=True)
    category = models.CharField(max_length=20, choices=Category.choices)
    care_type = models.CharField(max_length=20, choices=CareType.choices, blank=True)
    cleaning_type = models.CharField(max_length=30, choices=CleaningType.choices, blank=True)

    hourly_rate_pence = models.PositiveIntegerField(
        null=True, blank=True, help_text="Rate in pence, e.g. 1800 = £18.00/hr"
    )
    service_radius_km = models.PositiveIntegerField(default=15)
    latitude = models.FloatField(null=True, blank=True, editable=False)
    longitude = models.FloatField(null=True, blank=True, editable=False)

    postcode = models.CharField(max_length=10, blank=True)

    dbs_status = models.CharField(
        max_length=20, choices=DbsStatus.choices, default=DbsStatus.NOT_STARTED
    )
    dbs_verified_at = models.DateField(null=True, blank=True)
    dbs_expires_at = models.DateField(null=True, blank=True)
    
    # Fields the provider submits themselves for us to check their DBS
    # certificate against. Note: date of birth, a DBS certificate number,
    # and a photo of the certificate are all "special category" data
    # under UK GDPR (criminal-record-related). Before this goes live with
    # real users, get this reviewed by whoever handles Flori Home Circle's
    # legal/compliance - you'll likely need a documented lawful basis
    # (UK GDPR Art. 9 / DPA 2018 Schedule 1, e.g. "safeguarding of
    # children and individuals at risk"), a retention policy for how long
    # these are kept, and to make sure the upload is stored securely
    # (not in a public-facing media folder as currently configured for
    # local development).
    date_of_birth = models.DateField(null=True, blank=True)

    class DbsUpdateServiceStatus(models.TextChoices):
        NOT_ANSWERED = "NOT_ANSWERED", "Not answered yet"
        YES = "YES", "Yes"
        NO = "NO", "No"

    dbs_certificate_number = models.CharField(max_length=20, blank=True)
    dbs_on_update_service = models.CharField(
        max_length=20,
        choices=DbsUpdateServiceStatus.choices,
        default=DbsUpdateServiceStatus.NOT_ANSWERED,
        verbose_name="Is your DBS certificate registered on the Update Service?",
    )
    dbs_certificate_photo = models.ImageField(
        upload_to="dbs_certificates/", storage=private_storage,
        null=True, blank=True,
        help_text="A clear photo of your DBS certificate (all four corners visible).",
    )
    dbs_consent_given = models.BooleanField(
        default=False,
        verbose_name="I consent to Flori Home Circle processing my DBS "
        "and identity information for the purpose of safety vetting.",
    )
    dbs_consent_given_at = models.DateTimeField(null=True, blank=True)
    references_count = models.PositiveIntegerField(default=0)
    references_verified = models.BooleanField(default=False)

    approval_status = models.CharField(
        max_length=20, choices=ApprovalStatus.choices, default=ApprovalStatus.PENDING
    )

    stripe_account_id = models.CharField(max_length=255, blank=True)
    stripe_onboarded = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.user} — {self.get_category_display()} ({self.get_approval_status_display()})"

    @property
    def dbs_is_current(self):
        if self.dbs_status != self.DbsStatus.VERIFIED:
            return False
        return self.dbs_expires_at is None or self.dbs_expires_at >= timezone.localdate()

    @property
    def is_publicly_visible(self):
        return self.approval_status == self.ApprovalStatus.APPROVED and self.dbs_is_current

    @property
    def is_bookable(self):
        return self.is_publicly_visible and self.stripe_onboarded

    def save(self, *args, **kwargs):
        # Look up coordinates whenever the postcode changes (for distance search).
        update_fields = kwargs.get("update_fields")
        if update_fields is None or "postcode" in update_fields:
            previous = None
            if self.pk:
                previous = (
                    ProviderProfile.objects.filter(pk=self.pk)
                    .values_list("postcode", flat=True).first()
                )
            if self.postcode != previous or (self.postcode and self.latitude is None):
                from .geo import geocode_postcode
                coords = geocode_postcode(self.postcode)
                self.latitude, self.longitude = coords if coords else (None, None)
                if update_fields is not None:
                    kwargs["update_fields"] = list(update_fields) + ["latitude", "longitude"]
        super().save(*args, **kwargs)

class Listing(models.Model):
    provider = models.ForeignKey(
        ProviderProfile, on_delete=models.CASCADE, related_name="listings"
    )
    title = models.CharField(max_length=200)
    description = models.TextField()
    category = models.CharField(max_length=20, choices=ProviderProfile.Category.choices)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title


class Booking(models.Model):
    """The core transaction record. Pricing fields are stored (not just
    computed on the fly) so a historical booking's price never changes if
    the commission rate or a provider's rate changes later."""

    class Status(models.TextChoices):
        REQUESTED = "REQUESTED", "Requested"
        ACCEPTED = "ACCEPTED", "Accepted"
        DECLINED = "DECLINED", "Declined"
        CONFIRMED = "CONFIRMED", "Confirmed"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    class PaymentStatus(models.TextChoices):
        PENDING = "PENDING", "Pending"
        AUTHORIZED = "AUTHORIZED", "Authorized"
        PAID = "PAID", "Paid"
        FAILED = "FAILED", "Failed"
        REFUNDED = "REFUNDED", "Refunded"

    client = models.ForeignKey(ClientProfile, on_delete=models.CASCADE, related_name="bookings")
    provider = models.ForeignKey(
        ProviderProfile, on_delete=models.CASCADE, related_name="bookings"
    )
    listing = models.ForeignKey(Listing, on_delete=models.CASCADE, related_name="bookings")

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.REQUESTED)

    start_date = models.DateTimeField()
    end_date = models.DateTimeField(null=True, blank=True)
    hours = models.DecimalField(max_digits=6, decimal_places=2)

    # Commission split, snapshotted at booking time — see payments/pricing.py
    total_amount_pence = models.PositiveIntegerField()
    platform_fee_pence = models.PositiveIntegerField()
    provider_payout_pence = models.PositiveIntegerField()

    payment_status = models.CharField(
        max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.PENDING
    )
    stripe_payment_intent_id = models.CharField(max_length=255, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Booking #{self.pk}: {self.client} -> {self.provider}"


class Review(models.Model):
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="review")
    rating = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(5)]
    )
    comment = models.TextField(blank=True)
    provider_reply = models.TextField(blank=True)

    # Moderation gate: a review is created but stays invisible to the public
    # until a staff member (or automated check) publishes it.
    published = models.BooleanField(default=False)
    moderated_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.rating}★ review for booking #{self.booking_id}"


class Concern(models.Model):
    """Private client <-> operator (or provider <-> operator) channel for
    flagging a problem, kept separate from public reviews. This is the
    piece off-the-shelf marketplace platforms don't give you — here it's
    just another model, visible and actionable from the admin panel."""

    booking = models.ForeignKey(
        Booking, on_delete=models.CASCADE, related_name="concerns", null=True, blank=True
    )
    raised_by_client = models.ForeignKey(
        ClientProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="concerns"
    )
    raised_by_provider = models.ForeignKey(
        ProviderProfile, on_delete=models.SET_NULL, null=True, blank=True, related_name="concerns"
    )
    details = models.TextField()
    resolved = models.BooleanField(default=False)
    resolution_notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Concern #{self.pk} ({'resolved' if self.resolved else 'open'})"
