from decimal import Decimal

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from .models import Listing, ProviderProfile, Booking, Review
from .forms import ProviderProfileForm, ListingForm, ReviewForm
from payments.pricing import calculate_booking_pricing
from payments.services import create_booking_payment_intent, capture_booking_payment, cancel_booking_payment


def home(request):
    """Landing page - the two-sided entry point from the business plan:
    'I need care/help' vs 'I'm a carer/cleaner'."""
    return render(request, "marketplace/home.html")


def privacy_policy(request):
    return render(request, "marketplace/privacy_policy.html")

def browse(request):
    """Public browse/search. Only ever shows listings from approved,
    active providers - an unapproved provider must never be bookable."""
    category = request.GET.get("category", "")
    postcode = request.GET.get("postcode", "").strip()

    listings = Listing.objects.filter(
        active=True, provider__approval_status=ProviderProfile.ApprovalStatus.APPROVED
    ).select_related("provider", "provider__user")

    if category:
        listings = listings.filter(category=category)

    if postcode:
        # Simple partial match (e.g. "SW1A" matches "SW1A 1AA"). Not real
        # distance-based search, but genuinely functional for a small
        # early set of providers - proper radius search is a later step.
        listings = listings.filter(provider__postcode__icontains=postcode)

    return render(request, "marketplace/browse.html", {
        "listings": listings,
        "selected_category": category,
        "postcode": postcode,
    })


def listing_detail(request, listing_id):
    listing = get_object_or_404(
        Listing.objects.select_related("provider", "provider__user"), id=listing_id
    )
    return render(request, "marketplace/listing_detail.html", {"listing": listing})


@login_required
def request_booking(request, listing_id):
    """A client requests a booking. This is called twice from the front
    end (see request_booking.html):
      1. An AJAX POST with the booking details - we calculate the
         commission split, create the Booking row, and create a Stripe
         PaymentIntent, returning its client_secret as JSON.
      2. The browser then uses that client_secret with Stripe.js directly
         to collect and confirm the card - the card details never pass
         through this view or our server at all.
    """
    if request.user.role != "CLIENT":
        messages.error(request, "Only client accounts can request bookings.")
        return redirect("listing_detail", listing_id=listing_id)

    listing = get_object_or_404(Listing, id=listing_id, active=True)
    provider = listing.provider

    if not provider.is_bookable:
        messages.error(request, "This provider isn't currently bookable.")
        return redirect("listing_detail", listing_id=listing_id)

    is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"

    if request.method == "POST" and is_ajax:
        hours = Decimal(request.POST.get("hours", "1"))
        start_date = parse_datetime(request.POST.get("start_date"))
        if start_date and timezone.is_naive(start_date):
            start_date = timezone.make_aware(start_date)

        pricing = calculate_booking_pricing(provider.hourly_rate_pence, hours)

        booking = Booking.objects.create(
            client=request.user.client_profile,
            provider=provider,
            listing=listing,
            start_date=start_date,
            hours=hours,
            total_amount_pence=pricing["total_amount_pence"],
            platform_fee_pence=pricing["platform_fee_pence"],
            provider_payout_pence=pricing["provider_payout_pence"],
        )

        try:
            intent = create_booking_payment_intent(booking)
        except Exception as exc:
            # Don't leave a booking row behind with no payment attached -
            # if Stripe fails, the booking never really happened.
            booking.delete()
            return JsonResponse({"error": str(exc)}, status=400)

        booking.payment_status = Booking.PaymentStatus.AUTHORIZED
        booking.save(update_fields=["payment_status"])

        return JsonResponse({
            "booking_id": booking.id,
            "client_secret": intent.client_secret,
        })

    return render(request, "marketplace/request_booking.html", {
        "listing": listing,
        "stripe_publishable_key": settings.STRIPE_PUBLISHABLE_KEY,
    })


@login_required
def accept_booking(request, booking_id):
    """Provider accepts a booking request: captures the already-authorized
    payment, which is what actually moves the money and splits the
    commission."""
    booking = get_object_or_404(Booking, id=booking_id, provider__user=request.user)

    capture_booking_payment(booking)
    booking.status = Booking.Status.CONFIRMED
    booking.payment_status = Booking.PaymentStatus.PAID
    booking.save(update_fields=["status", "payment_status"])

    messages.success(request, "Booking accepted and payment confirmed.")
    return redirect("provider_dashboard")


@login_required
def decline_booking(request, booking_id):
    """Provider declines: releases the payment hold, client is never charged."""
    booking = get_object_or_404(Booking, id=booking_id, provider__user=request.user)

    cancel_booking_payment(booking)
    booking.status = Booking.Status.DECLINED
    booking.payment_status = Booking.PaymentStatus.REFUNDED
    booking.save(update_fields=["status", "payment_status"])

    messages.info(request, "Booking declined.")
    return redirect("provider_dashboard")


@login_required
def my_bookings(request):
    bookings = Booking.objects.filter(client__user=request.user).select_related("provider__user", "listing")
    return render(request, "marketplace/my_bookings.html", {"bookings": bookings})


@login_required
def provider_dashboard(request):
    if request.user.role != "PROVIDER":
        messages.error(request, "This page is for provider accounts.")
        return redirect("home")

    profile = request.user.provider_profile
    bookings = Booking.objects.filter(provider=profile).select_related("client__user", "listing")
    return render(request, "marketplace/provider_dashboard.html", {
        "profile": profile,
        "bookings": bookings,
    })


@login_required
def edit_provider_profile(request):
    """A provider editing their own bio, rate, and service details.
    DBS/approval status stay staff-only, edited only via /admin/."""
    if request.user.role != "PROVIDER":
        messages.error(request, "This page is for provider accounts.")
        return redirect("home")

    profile = request.user.provider_profile
    # Must be captured here, before the form validates - Django's
    # ModelForm actually writes cleaned data onto this same instance
    # during is_valid() (not just at .save()), so reading this after
    # validation would already show the new value, not the original one.
    consent_was_already_given = profile.dbs_consent_given

    if request.method == "POST":
        form = ProviderProfileForm(request.POST, request.FILES, instance=profile)
        if form.is_valid():
            provider_profile = form.save(commit=False)
            if provider_profile.dbs_consent_given and not consent_was_already_given:
                from django.utils import timezone
                provider_profile.dbs_consent_given_at = timezone.now()
            provider_profile.save()
            messages.success(request, "Profile updated.")
            return redirect("provider_dashboard")
    else:
        form = ProviderProfileForm(instance=profile)

    return render(request, "marketplace/edit_provider_profile.html", {"form": form, "profile": profile})


@login_required
def manage_listings(request):
    if request.user.role != "PROVIDER":
        messages.error(request, "This page is for provider accounts.")
        return redirect("home")

    listings = Listing.objects.filter(provider=request.user.provider_profile)
    return render(request, "marketplace/manage_listings.html", {"listings": listings})


@login_required
def create_listing(request):
    if request.user.role != "PROVIDER":
        messages.error(request, "This page is for provider accounts.")
        return redirect("home")

    if request.method == "POST":
        form = ListingForm(request.POST)
        if form.is_valid():
            listing = form.save(commit=False)
            listing.provider = request.user.provider_profile
            listing.save()
            messages.success(request, "Listing created.")
            return redirect("manage_listings")
    else:
        form = ListingForm(initial={"category": request.user.provider_profile.category})

    return render(request, "marketplace/listing_form.html", {"form": form, "is_new": True})


@login_required
def edit_listing(request, listing_id):
    listing = get_object_or_404(Listing, id=listing_id, provider__user=request.user)

    if request.method == "POST":
        form = ListingForm(request.POST, instance=listing)
        if form.is_valid():
            form.save()
            messages.success(request, "Listing updated.")
            return redirect("manage_listings")
    else:
        form = ListingForm(instance=listing)

    return render(request, "marketplace/listing_form.html", {"form": form, "is_new": False, "listing": listing})


@login_required
def leave_review(request, booking_id):
    """A client reviews a completed booking. The review is created
    unpublished - it only becomes publicly visible once a staff member
    publishes it from the admin panel (see marketplace/admin.py)."""
    booking = get_object_or_404(
        Booking, id=booking_id, client__user=request.user, status=Booking.Status.COMPLETED
    )
    if hasattr(booking, "review"):
        messages.info(request, "You've already reviewed this booking.")
        return redirect("my_bookings")

    if request.method == "POST":
        form = ReviewForm(request.POST)
        if form.is_valid():
            review = form.save(commit=False)
            review.booking = booking
            review.client = booking.client
            review.provider = booking.provider
            review.save()
            messages.success(request, "Thanks - your review has been submitted for moderation.")
            return redirect("my_bookings")
    else:
        form = ReviewForm()

    return render(request, "marketplace/leave_review.html", {"form": form, "booking": booking})