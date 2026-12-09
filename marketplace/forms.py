from django import forms
from .models import ProviderProfile, Listing, Review
from django.core.files.uploadedfile import UploadedFile

class ProviderProfileForm(forms.ModelForm):
    """Lets a provider edit their own profile - bio, rate, photo, service
    details, and their DBS check submission. dbs_status and approval_status
    are deliberately NOT included here: those are staff-only fields,
    edited from the admin panel once staff have actually verified the
    submitted certificate, never set by the provider themselves."""

    class Meta:
        model = ProviderProfile
        fields = [
            "bio", "photo", "care_type", "cleaning_type",
            "hourly_rate_pence", "postcode", "service_radius_km",
            "date_of_birth", "dbs_certificate_number",
            "dbs_on_update_service", "dbs_certificate_photo",
            "dbs_consent_given",
        ]
        widgets = {
          "bio": forms.Textarea(attrs={"rows": 4}),
            "date_of_birth": forms.DateInput(attrs={"type": "date"}),
            "photo": forms.FileInput(attrs={"accept": "image/*"}),
            "dbs_certificate_photo": forms.FileInput(attrs={"accept": "image/*"}),
        }

        help_texts = {
            "hourly_rate_pence": "Enter your rate in pence, e.g. 1800 for £18.00/hour.",
        }

    def clean_dbs_consent_given(self):
        # Consent has to be an active, informed choice - a provider can't
        # complete their profile without explicitly agreeing to this.
        consent = self.cleaned_data.get("dbs_consent_given")
        if not consent:
            raise forms.ValidationError(
                "We need your consent to process your DBS information "
                "before you can complete your profile."
            )
        return consent
    @staticmethod
    def _check_size(upload, max_mb):
        if isinstance(upload, UploadedFile) and upload.size > max_mb * 1024 * 1024:
            raise forms.ValidationError(f"That image is too large (maximum {max_mb} MB).")
        return upload

    def clean_photo(self):
        return self._check_size(self.cleaned_data.get("photo"), 5)

    def clean_dbs_certificate_photo(self):
        return self._check_size(self.cleaned_data.get("dbs_certificate_photo"), 8)

    def clean_postcode(self):
        return (self.cleaned_data.get("postcode") or "").strip().upper()

    

class ListingForm(forms.ModelForm):
    class Meta:
        model = Listing
        fields = ["title", "description", "category", "active"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
        }


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ["rating", "comment"]
        widgets = {
            "rating": forms.Select(choices=[(i, f"{i} star{'s' if i != 1 else ''}") for i in range(1, 6)]),
            "comment": forms.Textarea(attrs={"rows": 4}),
        }