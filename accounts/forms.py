from django import forms
from django.contrib.auth.forms import UserCreationForm
from .models import User


class SignupForm(UserCreationForm):
    role = forms.ChoiceField(choices=User.Role.choices, widget=forms.RadioSelect)
    email = forms.EmailField(required=True)
    category = forms.ChoiceField(
        choices=[("CARE", "Care"), ("CLEANING", "Cleaning")],
        required=False,
        help_text="Only needed if you're signing up as a provider.",
    )

    class Meta:
        model = User
        fields = ("username", "email", "first_name", "last_name", "role", "password1", "password2")

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("role") == User.Role.PROVIDER and not cleaned.get("category"):
            self.add_error("category", "Please choose a service category.")
        return cleaned
