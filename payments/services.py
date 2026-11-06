"""
Stripe Connect integration. Two responsibilities:

1. Onboard a provider onto a Stripe Express account, so they can receive
   payouts directly (Stripe handles KYC/compliance for us — this is the
   main reason to use Connect rather than moving money ourselves).
2. Create a PaymentIntent for a booking that auto-splits funds: the
   platform's 11.5% commission stays with us, the rest transfers straight
   to the provider's connected account.
"""

import stripe
from django.conf import settings

stripe.api_key = settings.STRIPE_SECRET_KEY


def ensure_stripe_account(provider_profile):
    """Create a Stripe Express account for this provider if they don't
    have one yet. Returns the Stripe account id."""
    if provider_profile.stripe_account_id:
        return provider_profile.stripe_account_id

    account = stripe.Account.create(
        type="express",
        country="GB",
        email=provider_profile.user.email,
        capabilities={
            "transfers": {"requested": True},
            "card_payments": {"requested": True},
        },
        business_type="individual",
    )
    provider_profile.stripe_account_id = account.id
    provider_profile.save(update_fields=["stripe_account_id"])
    return account.id


def create_onboarding_link(provider_profile, request):
    """Returns a one-time-use URL that sends the provider to Stripe to
    finish onboarding (bank details, ID verification, etc.)."""
    account_id = ensure_stripe_account(provider_profile)

    base_url = request.build_absolute_uri("/")[:-1]  # strip trailing slash

    account_link = stripe.AccountLink.create(
        account=account_id,
        refresh_url=f"{base_url}/dashboard/payouts/?refresh=true",
        return_url=f"{base_url}/dashboard/payouts/?onboarded=true",
        type="account_onboarding",
    )
    return account_link.url


def create_booking_payment_intent(booking):
    """
    Creates a PaymentIntent with manual capture — the client's card is
    authorized now but not charged until the provider accepts the booking
    (see marketplace/views.py: accept_booking). This avoids charging
    someone for a booking a provider might decline.
    """
    intent = stripe.PaymentIntent.create(
        amount=booking.total_amount_pence,
        currency="gbp",
        capture_method="manual",
        application_fee_amount=booking.platform_fee_pence,
        transfer_data={"destination": booking.provider.stripe_account_id},
        metadata={"booking_id": booking.id},
    )
    booking.stripe_payment_intent_id = intent.id
    booking.save(update_fields=["stripe_payment_intent_id"])
    return intent


def capture_booking_payment(booking):
    """Called when a provider accepts a booking — actually takes the
    client's payment and triggers the transfer split."""
    return stripe.PaymentIntent.capture(booking.stripe_payment_intent_id)


def cancel_booking_payment(booking):
    """Called when a provider declines, or a client cancels before
    acceptance — releases the authorization hold, client is never charged."""
    return stripe.PaymentIntent.cancel(booking.stripe_payment_intent_id)
