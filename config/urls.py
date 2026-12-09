from django.contrib import admin
from django.urls import path, re_path
from django.conf import settings
from django.views.static import serve
from django.contrib.auth import views as auth_views

import marketplace.views as marketplace_views
import accounts.views as accounts_views
import payments.views as payments_views

urlpatterns = [
    path("admin/", admin.site.urls),

    # Marketplace
    path("", marketplace_views.home, name="home"),
    path("privacy-policy/", marketplace_views.privacy_policy, name="privacy_policy"),
    path("browse/", marketplace_views.browse, name="browse"),
    path("listings/<int:listing_id>/", marketplace_views.listing_detail, name="listing_detail"),
    path("listings/<int:listing_id>/book/", marketplace_views.request_booking, name="request_booking"),
    path("bookings/<int:booking_id>/accept/", marketplace_views.accept_booking, name="accept_booking"),
    path("bookings/<int:booking_id>/decline/", marketplace_views.decline_booking, name="decline_booking"),
    path("my-bookings/", marketplace_views.my_bookings, name="my_bookings"),
    path("dashboard/", marketplace_views.provider_dashboard, name="provider_dashboard"),
    path("dashboard/profile/", marketplace_views.edit_provider_profile, name="edit_provider_profile"),
    path("dashboard/listings/", marketplace_views.manage_listings, name="manage_listings"),
    path("dashboard/listings/new/", marketplace_views.create_listing, name="create_listing"),
    path("dashboard/listings/<int:listing_id>/edit/", marketplace_views.edit_listing, name="edit_listing"),
    path("bookings/<int:booking_id>/review/", marketplace_views.leave_review, name="leave_review"),

    # Staff-only DBS certificate viewer (private storage)
    path("secure/dbs/<int:profile_id>/", marketplace_views.dbs_certificate_download, name="dbs_certificate_download"),

    # Accounts
    path("signup/", accounts_views.signup, name="signup"),
    path("login/", auth_views.LoginView.as_view(template_name="accounts/login.html"), name="login"),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),

    # Payments
    path("dashboard/payouts/", payments_views.stripe_onboarding, name="stripe_onboarding"),

    # Public provider photos ONLY. Nothing else in media/ is served.
    re_path(r"^media/(?P<path>provider_photos/.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
]