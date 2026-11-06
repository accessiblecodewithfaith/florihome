from django.contrib import messages
from django.contrib.auth import login
from django.shortcuts import render, redirect

from marketplace.models import ClientProfile, ProviderProfile
from .forms import SignupForm


def signup(request):
    initial_role = request.GET.get("role", "CLIENT")

    if request.method == "POST":
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            user.role = form.cleaned_data["role"]
            user.save(update_fields=["role"])

            # Create the matching profile straight away, so every user
            # always has exactly one profile matching their role -
            # nothing downstream has to handle a "profile missing" case.
            if user.role == "CLIENT":
                ClientProfile.objects.create(user=user)
                login(request, user)
                messages.success(request, "Welcome to Flori Home Circle!")
                return redirect("home")
            else:
                ProviderProfile.objects.create(
                    user=user, category=form.cleaned_data["category"]
                )
                login(request, user)
                messages.success(
                    request,
                    "Welcome! Fill in your profile below so clients can find "
                    "you - your account is reviewed (DBS check and "
                    "references) before it goes live, which usually takes "
                    "a day or two.",
                )
                # Straight to completing their profile, not a generic
                # homepage - this is the actual next step for a provider.
                return redirect("edit_provider_profile")
    else:
        form = SignupForm(initial={"role": initial_role})

    return render(request, "accounts/signup.html", {"form": form})