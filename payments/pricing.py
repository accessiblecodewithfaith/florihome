"""
Central commission calculation. The business plan sets a flat 11.5%
platform commission taken from the client's payment before the provider
is paid. This lives in exactly one function so it's never recalculated
inconsistently anywhere else in the codebase.

All amounts are in pence (integers) to avoid floating-point rounding bugs
with money.
"""

from decimal import Decimal, ROUND_HALF_UP

PLATFORM_COMMISSION_RATE = Decimal("0.115")


def calculate_booking_pricing(hourly_rate_pence: int, hours: Decimal) -> dict:
    """
    Given a provider's hourly rate (pence) and number of hours booked,
    return the full commission split for a booking.
    """
    total = (Decimal(hourly_rate_pence) * Decimal(hours)).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    platform_fee = (total * PLATFORM_COMMISSION_RATE).quantize(
        Decimal("1"), rounding=ROUND_HALF_UP
    )
    provider_payout = total - platform_fee

    return {
        "total_amount_pence": int(total),
        "platform_fee_pence": int(platform_fee),
        "provider_payout_pence": int(provider_payout),
    }


def format_pence(pence: int) -> str:
    return f"£{pence / 100:.2f}"
