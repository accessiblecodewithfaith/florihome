from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.contrib import messages

from .services import create_onboarding_link


@login_required
def stripe_onboarding(request):
    """Sends a provider to Stripe to set up their payout account. This has
    to happen before any of their listings become bookable."""
    if request.user.role != "PROVIDER":
        messages.error(request, "Only provider accounts need payment setup.")
        return redirect("home")

    url = create_onboarding_link(request.user.provider_profile, request)
    return redirect(url)
