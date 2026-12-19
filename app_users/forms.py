import re

import phonenumbers
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import UserCreationForm
from django.utils.translation import gettext_lazy as _

from . import models

User = get_user_model()

PHONE_CHARS = re.compile(r"\+[0-9][0-9 ().\-]{4,30}")


class ReviewForm(forms.ModelForm):
    """Public review form: name and phone are required, the phone must be a real number."""

    class Meta:
        model = models.Review
        fields = ["full_name", "phone", "rate", "body"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["phone"].required = True

    def clean_full_name(self):
        name = " ".join(self.cleaned_data["full_name"].split())
        if len(name) < 2 or not any(ch.isalpha() for ch in name):
            raise forms.ValidationError(_("Enter your full name."))
        return name

    def clean_phone(self):
        raw = self.cleaned_data["phone"].strip()
        # Only "+", digits and common separators: phonenumbers would otherwise
        # happily turn vanity letters into digits.
        if not PHONE_CHARS.fullmatch(raw):
            raise forms.ValidationError(
                _("Enter the phone number in international format, starting with the country code, e.g. +998 90 123 45 67.")
            )
        try:
            number = phonenumbers.parse(raw, None)
        except phonenumbers.NumberParseException:
            raise forms.ValidationError(
                _("Enter the phone number in international format, starting with the country code, e.g. +998 90 123 45 67.")
            )
        if not phonenumbers.is_valid_number(number):
            raise forms.ValidationError(_("This phone number does not look valid for its country."))
        return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.E164)

    def clean_body(self):
        body = self.cleaned_data["body"].strip()
        if not body:
            raise forms.ValidationError(_("Write a few words about your experience."))
        return body


class RegistrationForm(UserCreationForm):
    """Manual sign-up: username, email, optional names and a password pair."""

    email = forms.EmailField(
        label=_("Email"),
        required=True,
        widget=forms.EmailInput(attrs={"class": "field", "placeholder": _("you@example.com")}),
    )
    first_name = forms.CharField(
        label=_("First name"),
        required=False,
        widget=forms.TextInput(attrs={"class": "field", "placeholder": _("Optional")}),
    )
    last_name = forms.CharField(
        label=_("Last name"),
        required=False,
        widget=forms.TextInput(attrs={"class": "field", "placeholder": _("Optional")}),
    )

    class Meta:
        model = User
        fields = ("username", "email", "first_name", "last_name", "password1", "password2")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update(
            {"class": "field", "placeholder": _("Username")}
        )
        self.fields["password1"].widget.attrs.update(
            {"class": "field", "placeholder": _("Password")}
        )
        self.fields["password2"].widget.attrs.update(
            {"class": "field", "placeholder": _("Confirm password")}
        )

    def clean_email(self):
        email = self.cleaned_data["email"]
        if email and User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(_("An account with this email already exists."))
        return email

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data["email"]
        user.first_name = self.cleaned_data.get("first_name", "")
        user.last_name = self.cleaned_data.get("last_name", "")
        if commit:
            user.save()
        return user


class ProfileForm(forms.ModelForm):
    """Edit personal information, avatar and newsletter preference."""

    class Meta:
        model = User
        fields = ("first_name", "last_name", "email", "headline", "location", "avatar", "newsletter")
        widgets = {
            "first_name": forms.TextInput(attrs={"class": "field"}),
            "last_name": forms.TextInput(attrs={"class": "field"}),
            "email": forms.EmailInput(attrs={"class": "field"}),
            "headline": forms.TextInput(attrs={"class": "field"}),
            "location": forms.TextInput(attrs={"class": "field"}),
        }

    def clean_email(self):
        email = self.cleaned_data["email"]
        qs = User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk)
        if email and qs.exists():
            raise forms.ValidationError(_("An account with this email already exists."))
        return email
