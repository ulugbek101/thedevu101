import uuid

import phonenumbers
from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _


class Review(models.Model):
    """A testimonial left by a signed-in visitor.

    Hidden from the public site until the owner sets `approved = True`.
    The phone number is for the owner only and is never rendered publicly.
    """

    RATE_CHOICES = [(i, str(i)) for i in range(1, 6)]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="reviews",
    )
    full_name = models.CharField(_("full name"), max_length=120)
    phone = models.CharField(
        _("phone number"), max_length=32, blank=True,
        help_text=_("International format, e.g. +998 90 123 45 67. Never shown publicly."),
    )
    rate = models.IntegerField(_("rating"), choices=RATE_CHOICES, default=5)
    body = models.TextField(_("review"))
    approved = models.BooleanField(_("approved"), default=False)
    order = models.PositiveIntegerField(
        _("order"),
        default=0,
        help_text=_("Lower numbers appear first. Ties fall back to newest."),
    )

    id = models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True)
    created = models.DateTimeField(auto_now_add=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["order", "-created"]
        verbose_name = _("review")
        verbose_name_plural = _("reviews")

    @property
    def author_name(self):
        return self.full_name or self.user.display_name

    @property
    def phone_display(self):
        """Phone in international format with spaces; falls back to the raw value."""
        if not self.phone:
            return ""
        try:
            number = phonenumbers.parse(self.phone, None)
        except phonenumbers.NumberParseException:
            return self.phone
        return phonenumbers.format_number(number, phonenumbers.PhoneNumberFormat.INTERNATIONAL)

    def __str__(self):
        return f"{self.author_name} - {self.body[:30]}"
